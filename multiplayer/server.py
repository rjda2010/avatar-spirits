"""4-player authoritative server. Selectors keep slow peers from blocking simulation."""
import argparse,copy,json,selectors,socket,threading,time,uuid,logging
from config import PORT,TICK_RATE,MAX_PLAYERS,VERSION,ROOT
from multiplayer.networking import room_code,local_ip,packet,MAX_PACKET
from world.simulation import Simulation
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


class RoomServer:
    def __init__(self,host='0.0.0.0',port=PORT,advertise=None,persist=True):
        self.sim=Simulation();self.persist=persist;self.profiles={};self.saved_path=ROOT/'saves'/'multiplayer_world.json'
        self.recovery_notice = ''
        if persist:
            def recovered(message):
                self.recovery_notice = message
                log.warning(message)
            data = storage.load(self.saved_path,validate_room,'Kamer',recovered)
            if data is not None:
                self.sim = Simulation(data)
                self.profiles = data.get('profiles',{})
        self.listener=socket.socket();self.listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);self.listener.bind((host,port));self.listener.listen(8);self.listener.setblocking(False)
        self.port=self.listener.getsockname()[1];self.code,self.nonce=room_code(advertise or local_ip(),self.port)
        self.selector=selectors.DefaultSelector();self.selector.register(self.listener,selectors.EVENT_READ,None);self.peers={};self.running=False;self.thread=None;self.error=''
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
        sock.close()
    def send(self,sock,obj):
        peer=self.peers.get(sock)
        if not peer:return
        peer['out']+=packet(obj)
        if len(peer['out'])>2*1024*1024:self.drop(sock);return
        self.selector.modify(sock,selectors.EVENT_READ|selectors.EVENT_WRITE,peer)
    def receive(self,sock,peer,obj):
        if not isinstance(obj,dict):raise ValueError('Invalid command')
        now=time.monotonic()
        if now-peer['rate_at']>1:peer['rate_at']=now;peer['count']=0
        peer['count']+=1
        if peer['count']>150:raise ValueError('Command limit exceeded')
        if peer.get('pid') is None:
            if obj.get('type')!='hello' or obj.get('nonce')!=self.nonce:raise ValueError('Room code expired or incorrect')
            if obj.get('version')!=VERSION:raise ValueError('Game versions do not match')
            if len(self.sim.players)>=MAX_PLAYERS:raise ValueError('Room is full (4 players)')
            profile=obj.get('profile',{});pid=uuid.uuid4().hex[:8]
            profile=self.room_profile(profile)
            player = self.sim.add_player(pid,profile)
            self.remember_profile(player['character'])
            peer['pid']=pid
            self.send(sock,{'type':'welcome','pid':pid,'code':self.code})
            self.send(sock,{'type':'snapshot','data':self.sim.snapshot()});return
        if obj.get('type')=='switch_character':
            try:
                incoming=obj.get('profile',{})
                if not isinstance(incoming,dict):raise ValueError('Invalid character')
                incoming=self.room_profile(incoming)
                previous=self.sim.switch_player(peer['pid'],incoming)
                self.remember_profile(previous)
                self.remember_profile(self.sim.players[peer['pid']]['character'])
                self.send(sock,{'type':'character_switched','previous':previous})
                self.send(sock,{'type':'snapshot','data':self.sim.snapshot()})
            except (ValueError,KeyError,TypeError) as e:
                self.send(sock,{'type':'switch_denied','message':str(e)})
            return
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

    def run(self):
        previous=time.monotonic();accum=0.;next_send=previous;next_save=previous+8
        try:
            while self.running:
                for key,mask in self.selector.select(.005):
                    sock=key.fileobj
                    if sock is self.listener:
                        conn,addr=sock.accept();conn.setblocking(False);conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                        if len(self.peers)>=12:conn.close();continue
                        peer={'pid':None,'in':b'','out':b'','input_at':time.monotonic(),'created':time.monotonic(),'rate_at':0.,'count':0};self.peers[conn]=peer;self.selector.register(conn,selectors.EVENT_READ,peer);continue
                    peer=self.peers.get(sock)
                    if not peer:continue
                    try:
                        if mask & selectors.EVENT_READ:
                            data=sock.recv(65536)
                            if not data:self.drop(sock);continue
                            peer['in']+=data
                            if len(peer['in'])>MAX_PACKET:raise ValueError('Packet too large')
                            while b'\n' in peer['in']:
                                line,peer['in']=peer['in'].split(b'\n',1)
                                self.receive(sock,peer,json.loads(line))
                        if mask & selectors.EVENT_WRITE and peer['out']:
                            n=sock.send(peer['out']);peer['out']=peer['out'][n:]
                            if not peer['out']:self.selector.modify(sock,selectors.EVENT_READ,peer)
                    except (OSError,ValueError,KeyError,TypeError,OverflowError) as e:
                        try:sock.send(packet({'type':'error','message':str(e)}))
                        except OSError:pass
                        self.drop(sock)
                now=time.monotonic();accum+=min(now-previous,.25);previous=now
                for sock,peer in list(self.peers.items()):
                    if not peer['pid'] and now-peer['created']>5:self.drop(sock)
                    elif peer['pid'] and now-peer['input_at']>.6:self.sim.inputs[peer['pid']]={}
                while accum>=1/TICK_RATE:self.sim.step(1/TICK_RATE);accum-=1/TICK_RATE
                if now>=next_send:
                    for player in self.sim.players.values():
                        self.remember_profile(player['character'])
                    shared=self.sim.snapshot()
                    for sock,peer in list(self.peers.items()):
                        pid=peer['pid']
                        if pid:
                            snap={**shared,'moon_view':self.sim.moon_runs[pid].view()} if pid in self.sim.moon_runs else shared
                            self.send(sock,{'type':'snapshot','data':snap})
                    next_send=now+.05
                if now>=next_save:self.save();next_save=now+8
        except Exception as e:self.error=str(e);log.exception('Server stopped')
        finally:
            self.save()
            for sock in list(self.peers):self.drop(sock)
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
