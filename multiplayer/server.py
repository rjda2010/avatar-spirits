"""4-player authoritative server. Selectors keep slow peers from blocking simulation.

Every connection is isolated: a malformed message, an oversized buffer or an
unexpected error while handling one peer's command drops only that peer and
never stops the room for everyone else.

Snapshots are encoded per peer (see SnapshotEncoder): only new events, only
changed characters and only changed slow-moving world state are sent, and
floats are rounded to millimetres. The simulation stays authoritative.
"""
import argparse,copy,json,selectors,socket,threading,time,uuid,logging
from config import PORT,TICK_RATE,MAX_PLAYERS,VERSION,DATA_ROOT
from multiplayer.networking import room_code,local_ip,packet,decode,MAX_PACKET,ProtocolError
from world.campaign import Campaign
from player.continuity import reconcile, record_change
from player import storage
from player.progression import validate_profile, validate_world
log=logging.getLogger(__name__)

def validate_room(data):
    validate_world(data)
    profiles = data.get('profiles',{})
    if not isinstance(profiles,dict):
        raise ValueError('Ongeldige kamergegevens.')
    for uid,profile in profiles.items():
        validate_profile(profile)
        if profile['uid'] != uid:
            raise ValueError('Ongeldig personage in de kamer.')


SNAPSHOT_INTERVAL=.05
# World state that rarely changes is only sent when it differs from the last copy a peer received.
SLOW_KEYS=('quest','archive','opened','items')


class RoomError(ValueError):
    """A refused request with a stable code the client can explain in its own words."""
    def __init__(self,code,message):
        super().__init__(message);self.code=code


def compact(value):
    """Round floats to 3 decimals (millimetres, milliseconds) for the wire."""
    if isinstance(value,float):return round(value,3)
    if isinstance(value,dict):return {k:compact(v) for k,v in value.items()}
    if isinstance(value,list):return [compact(v) for v in value]
    return value


def entity_diff(store,entities):
    """Per-peer field diff for a list of entity dicts keyed by 'id'.

    Returns (order, changes): the id order, and for each entity whose fields
    changed since this peer last heard about it, only those fields (plus
    '_del' for removed keys). Unchanged entities are omitted entirely.
    """
    order=[];changes=[]
    for entity in entities:
        eid=entity['id'];order.append(eid)
        last=store.get(eid)
        if last is None:
            changes.append(entity);store[eid]=entity;continue
        diff={k:v for k,v in entity.items() if k not in last or last[k]!=v}
        gone=[k for k in last if k not in entity]
        if gone:diff['_del']=gone
        if diff:
            diff['id']=eid;changes.append(diff);store[eid]=entity
    for eid in [eid for eid in store if eid not in set(order)]:del store[eid]
    return order,changes


class SnapshotEncoder:
    """Builds the shared part of a snapshot once per send tick, then a small per-peer delta."""
    def __init__(self,sim):
        self.sim=sim

    def shared(self):
        sim=self.sim
        players=[];characters={}
        for p in sim.players.values():
            players.append(compact({k:v for k,v in p.items() if k!='character'}))
            characters[p['id']]=(p['character'],json.dumps(p['character'],sort_keys=True,separators=(',',':')))
        snapshot=sim.snapshot()
        slow={key:(value,json.dumps(value,sort_keys=True,separators=(',',':')))
              for key,value in snapshot.items()
              if key not in ('time','players','enemies','projectiles','events')}
        return {'time':round(sim.time,3),'players':players,'enemies':compact(list(sim.enemies.values())),
                'projectiles':compact(sim.projectiles),'characters':characters,'slow':slow}

    def for_peer(self,peer,shared,full=False):
        sent=peer.setdefault('sent',{})
        if full:sent.clear();peer['event_id']=0
        player_ids,players=entity_diff(sent.setdefault('players',{}),shared['players'])
        enemy_ids,enemies=entity_diff(sent.setdefault('enemies',{}),shared['enemies'])
        data={'time':shared['time'],'player_ids':player_ids,'players':players,'enemies':enemies,
              'projectiles':shared['projectiles']}
        if sent.get('enemy_ids')!=enemy_ids:
            data['enemy_ids']=enemy_ids;sent['enemy_ids']=enemy_ids
        changed={}
        for pid,(character,text) in shared['characters'].items():
            if sent.get('c:'+pid)!=text:
                changed[pid]=character;sent['c:'+pid]=text
        for key in [k for k in sent if k.startswith('c:') and k[2:] not in shared['characters']]:
            del sent[key]
        if changed:data['characters']=changed
        for key,(value,text) in shared['slow'].items():
            if sent.get(key)!=text:
                data[key]=value;sent[key]=text
        last=peer.get('event_id',0)
        events=[e for e in self.sim.events if e['id']>last]
        if events:peer['event_id']=events[-1]['id']
        data['events']=compact(events)
        if full:data['full']=True
        pid=peer.get('pid')
        if pid in self.sim.moon_runs:data['moon_view']=self.sim.moon_runs[pid].view()
        return data


class RoomServer:
    def __init__(self,host='0.0.0.0',port=PORT,advertise=None,persist=True):
        self.sim=Campaign();self.persist=persist;self.profiles={};self.saved_path=DATA_ROOT/'saves'/'multiplayer_world.json'
        self.recovery_notice = ''
        if persist:
            def recovered(message):
                self.recovery_notice = message
                log.warning(message)
            data = storage.load(self.saved_path,validate_room,'Kamer',recovered)
            if data is not None:
                self.sim = Campaign(data)
                self.profiles = data.get('profiles',{})
        self.encoder=SnapshotEncoder(self.sim)
        self.listener=socket.socket();self.listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);self.listener.bind((host,port));self.listener.listen(8);self.listener.setblocking(False)
        self.port=self.listener.getsockname()[1];self.code,self.nonce=room_code(advertise or local_ip(),self.port)
        self.selector=selectors.DefaultSelector();self.selector.register(self.listener,selectors.EVENT_READ,None);self.peers={};self.running=False;self.thread=None;self.error=''
        self.bytes_sent=0
    def start(self):
        self.running=True;self.thread=threading.Thread(target=self.run,daemon=True,name='SpiritWorldServer');self.thread.start();return self
    def drop(self,sock):
        peer=self.peers.pop(sock,None)
        if peer and peer.get('pid'):
            pid=peer['pid'];p=self.sim.players.pop(pid,None);self.sim.inputs.pop(pid,None)
            self.sim.moon_runs.pop(pid,None)
            self.sim.fields.pop(pid,None)
            self.sim.pending = [art for art in self.sim.pending if art['player']!=pid]
            self.sim.projectiles = [shot for shot in self.sim.projectiles if shot['owner']!=pid]
            if p:self.remember_profile(p['character'])
        try:self.selector.unregister(sock)
        except (KeyError,ValueError):pass
        try:sock.close()
        except OSError:pass
    def refuse(self,sock,code,message):
        """Tell a peer why it is being disconnected, best effort, then drop only that peer."""
        try:sock.send(packet({'type':'error','code':code,'message':message,'version':VERSION}))
        except OSError:pass
        self.drop(sock)
    def send(self,sock,obj):
        peer=self.peers.get(sock)
        if not peer:return
        data=packet(obj);peer['out']+=data;peer['bytes']=peer.get('bytes',0)+len(data);self.bytes_sent+=len(data)
        if len(peer['out'])>2*1024*1024:self.drop(sock);return
        self.selector.modify(sock,selectors.EVENT_READ|selectors.EVENT_WRITE,peer)
    def send_snapshot(self,sock,full=False,shared=None):
        peer=self.peers.get(sock)
        if not peer or not peer.get('pid'):return
        shared=shared or self.encoder.shared()
        self.send(sock,{'type':'snapshot','data':self.encoder.for_peer(peer,shared,full)})
    def receive(self,sock,peer,obj):
        now=time.monotonic()
        if now-peer['rate_at']>1:peer['rate_at']=now;peer['count']=0
        peer['count']+=1
        if peer['count']>150:raise RoomError('rate','Command limit exceeded')
        if peer.get('pid') is None:
            if obj.get('type')!='hello':raise RoomError('protocol','Expected a hello message')
            if obj.get('version')!=VERSION:
                raise RoomError('version',f'Game versions do not match (host {VERSION}, you {str(obj.get("version"))[:12]}).')
            if obj.get('nonce')!=self.nonce:raise RoomError('code','Room code expired or incorrect')
            if len(self.sim.players)>=MAX_PLAYERS:raise RoomError('full',f'Room is full ({MAX_PLAYERS} players)')
            profile=obj.get('profile',{});pid=uuid.uuid4().hex[:8]
            try:
                profile=self.room_profile(profile)
                player = self.sim.add_player(pid,profile)
            except (ValueError,KeyError,TypeError) as error:
                raise RoomError('profile',str(error) or 'Ongeldig personage') from error
            self.remember_profile(player['character'])
            peer['pid']=pid
            self.send(sock,{'type':'welcome','pid':pid,'code':self.code,'version':VERSION})
            self.send_snapshot(sock,full=True);return
        if obj.get('type')=='switch_character':
            try:
                incoming=obj.get('profile',{})
                if not isinstance(incoming,dict):raise ValueError('Invalid character')
                incoming=self.room_profile(incoming)
                previous=self.sim.switch_player(peer['pid'],incoming)
                self.remember_profile(previous)
                self.remember_profile(self.sim.players[peer['pid']]['character'])
                self.send(sock,{'type':'character_switched','previous':previous})
                self.send_snapshot(sock)
            except (ValueError,KeyError,TypeError) as e:
                self.send(sock,{'type':'switch_denied','message':str(e)})
            return
        if obj.get('type')=='bye':
            self.drop(sock);return
        if obj.get('type') in ('input','moon_controls'):peer['input_at']=now
        self.sim.command(peer['pid'],obj)
    def room_profile(self,incoming):
        if not isinstance(incoming,dict):raise ValueError('Choose a character before joining the room.')
        uid = incoming.get('uid')
        if not isinstance(uid,str):
            raise ValueError('Kies een geldig personage.')
        return reconcile(self.profiles.get(uid),incoming)

    def remember_profile(self, character):
        previous = self.profiles.get(character['uid'])
        if previous != character:
            record_change(character,previous)
            self.profiles[character['uid']] = copy.deepcopy(character)

    def service(self,sock,peer,mask):
        """Handle one ready socket. Any failure here is confined to this peer."""
        try:
            if mask & selectors.EVENT_READ:
                data=sock.recv(65536)
                if not data:self.drop(sock);return
                peer['in']+=data
                while b'\n' in peer['in'] and sock in self.peers:
                    line,peer['in']=peer['in'].split(b'\n',1)
                    if line.strip():self.receive(sock,peer,decode(line))
                if len(peer['in'])>MAX_PACKET:raise ProtocolError('Packet too large')
            if sock in self.peers and mask & selectors.EVENT_WRITE and peer['out']:
                n=sock.send(peer['out']);peer['out']=peer['out'][n:]
                if not peer['out']:self.selector.modify(sock,selectors.EVENT_READ,peer)
        except (BlockingIOError,InterruptedError):
            return
        except RoomError as e:
            self.refuse(sock,e.code,str(e))
        except ProtocolError as e:
            log.warning('Dropped a peer that sent an invalid message: %s',e)
            self.refuse(sock,'protocol','Invalid network message: '+str(e))
        except (OSError,ValueError,KeyError,TypeError,OverflowError) as e:
            self.refuse(sock,'error',str(e) or type(e).__name__)
        except Exception:
            # A bug while handling one peer's command must not freeze the room for the others.
            log.exception('Dropped a peer after an unexpected error')
            self.refuse(sock,'error','The host could not process your last action.')
    def run(self):
        previous=time.monotonic();accum=0.;next_send=previous;next_save=previous+8
        try:
            while self.running:
                for key,mask in self.selector.select(.005):
                    sock=key.fileobj
                    if sock is self.listener:
                        try:conn,addr=sock.accept()
                        except (BlockingIOError,InterruptedError):continue
                        except OSError:log.exception('Could not accept a connection');continue
                        if len(self.peers)>=12:conn.close();continue
                        conn.setblocking(False)
                        try:conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                        except OSError:pass
                        peer={'pid':None,'in':b'','out':b'','input_at':time.monotonic(),'created':time.monotonic(),'rate_at':0.,'count':0};self.peers[conn]=peer;self.selector.register(conn,selectors.EVENT_READ,peer);continue
                    peer=self.peers.get(sock)
                    if peer:self.service(sock,peer,mask)
                now=time.monotonic();accum+=min(now-previous,.25);previous=now
                for sock,peer in list(self.peers.items()):
                    if not peer['pid'] and now-peer['created']>5:self.drop(sock)
                    elif peer['pid'] and now-peer['input_at']>.6:self.sim.inputs[peer['pid']]={}
                while accum>=1/TICK_RATE:self.sim.step(1/TICK_RATE);accum-=1/TICK_RATE
                if now>=next_send:
                    for player in self.sim.players.values():
                        self.remember_profile(player['character'])
                    shared=self.encoder.shared()
                    for sock in list(self.peers):
                        self.send_snapshot(sock,shared=shared)
                    next_send=now+SNAPSHOT_INTERVAL
                if now>=next_save:self.save();next_save=now+8
        except Exception as e:self.error=str(e);log.exception('Server stopped')
        finally:
            self.save()
            for sock in list(self.peers):
                if self.error:self.refuse(sock,'stopped','The host stopped the room after an error.')
                else:self.drop(sock)
            self.selector.close();self.listener.close();self.running=False
    def save(self):
        if not self.persist:return
        try:
            for p in self.sim.players.values():self.remember_profile(p['character'])
            storage.write(self.saved_path,{**self.sim.persistent(),'profiles':self.profiles},validate_room)
        except (OSError,ValueError):
            log.exception('Could not save hosted world')
    def stop(self):
        self.running=False
        if self.thread:self.thread.join(timeout=3)

def main():
    parser=argparse.ArgumentParser(description='Spirits dedicated server');parser.add_argument('--port',type=int,default=PORT);parser.add_argument('--advertise',help='IPv4 address to encode in the room code, e.g. a VPN address');args=parser.parse_args()
    server=RoomServer(port=args.port,advertise=args.advertise).start();print('Room:',server.code,flush=True)
    try:
        while server.running:time.sleep(.5)
    except KeyboardInterrupt:pass
    finally:server.stop()
if __name__=='__main__':main()
