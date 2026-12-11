"""4-player authoritative server. Selectors keep slow peers from blocking simulation."""
import argparse,copy,json,selectors,socket,threading,time,uuid,logging
from config import PORT,TICK_RATE,MAX_PLAYERS,VERSION,ROOT
from multiplayer.networking import room_code,local_ip,packet,MAX_PACKET
from world.simulation import Simulation
from world.moonwake import remember_solo_flight
from world import beacon, crossing, lanterns, tidesong
from config import HAIRCUTS
from player.progression import save_json
log=logging.getLogger(__name__)

class RoomServer:
    def __init__(self,host='0.0.0.0',port=PORT,advertise=None,persist=True):
        self.sim=Simulation();self.persist=persist;self.profiles={};self.saved_path=ROOT/'saves'/'multiplayer_world.json'
        if persist and self.saved_path.exists():
            try:
                data=json.loads(self.saved_path.read_text());self.sim=Simulation(data);self.profiles=data.get('profiles',{})
            except (OSError,ValueError,KeyError):log.exception('Cannot load multiplayer world; starting fresh')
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
            if p:self.profiles[p['character']['uid']]=copy.deepcopy(p['character'])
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
            self.sim.add_player(pid,profile);peer['pid']=pid
            self.send(sock,{'type':'welcome','pid':pid,'code':self.code})
            self.send(sock,{'type':'snapshot','data':self.sim.snapshot()});return
        if obj.get('type')=='switch_character':
            try:
                incoming=obj.get('profile',{})
                if not isinstance(incoming,dict):raise ValueError('Invalid character')
                incoming=self.room_profile(incoming)
                previous=self.sim.switch_player(peer['pid'],incoming)
                self.profiles[previous['uid']]=copy.deepcopy(previous)
                self.send(sock,{'type':'character_switched','previous':previous})
                self.send(sock,{'type':'snapshot','data':self.sim.snapshot()})
            except (ValueError,KeyError,TypeError) as e:
                self.send(sock,{'type':'switch_denied','message':str(e)})
            return
        if obj.get('type') in ('input','moon_controls'):peer['input_at']=now
        self.sim.command(peer['pid'],obj)
    def room_profile(self,incoming):
        if not isinstance(incoming,dict):raise ValueError('Choose a character before joining the room.')
        known=self.profiles.get(incoming.get('uid'))
        if known is None:return incoming
        profile=copy.deepcopy(known)
        remember_solo_flight(profile,incoming)
        tidesong.merge(profile,incoming)
        crossing.merge_checkpoint(profile,incoming)
        lanterns.merge_checkpoint(profile,incoming)
        beacon_stage = beacon.stage(incoming)
        if beacon.valid(beacon_stage) and beacon_stage > beacon.stage(profile):
            profile['mistbaken'] = beacon_stage
        if incoming.get('haircut') in tuple(HAIRCUTS):
            profile['haircut']=incoming['haircut']
        return profile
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
            for p in self.sim.players.values():self.profiles[p['character']['uid']]=copy.deepcopy(p['character'])
            save_json(self.saved_path,{**self.sim.persistent(),'profiles':self.profiles})
        except OSError:log.exception('Could not save hosted world')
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
