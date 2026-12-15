"""Measure multiplayer traffic per client over loopback: one host and two clients.

Usage: python tests/net_traffic.py [seconds]
Works against any version that speaks the newline-JSON hello protocol, so the
same script measures before/after. Prints bytes per second per client and
whether every 'cast' event from the host reached both clients.
"""
import json,math,os,socket,sys,threading,time
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import VERSION
from multiplayer.server import RoomServer
from player.progression import new_character


class RawClient(threading.Thread):
    def __init__(self,port,nonce,name,element):
        super().__init__(daemon=True)
        self.sock=socket.create_connection(('127.0.0.1',port),timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.received=0;self.messages=0;self.casts=set();self.running=True;self.pid=None;self.last_event=0
        self.send({'type':'hello','nonce':nonce,'version':VERSION,'profile':new_character(name,element)})
        self.start()

    def send(self,obj):
        self.sock.sendall(json.dumps(obj,separators=(',',':')).encode()+b'\n')

    def run(self):
        buffer=b''
        while self.running:
            try:data=self.sock.recv(65536)
            except OSError:break
            if not data:break
            self.received+=len(data);buffer+=data
            while b'\n' in buffer:
                line,buffer=buffer.split(b'\n',1);obj=json.loads(line);self.messages+=1
                if obj['type']=='welcome':self.pid=obj['pid']
                elif obj['type']=='snapshot':
                    for event in obj['data'].get('events',[]):
                        if event['kind']=='cast':self.casts.add(event['id'])


def main():
    seconds=float(sys.argv[1]) if len(sys.argv)>1 else 10.
    server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start()
    try:
        host=RawClient(server.port,server.nonce,'Host','fire')
        a=RawClient(server.port,server.nonce,'Ally','water')
        b=RawClient(server.port,server.nonce,'Friend','earth')
        clients=(host,a,b)
        deadline=time.monotonic()+3
        while not all(c.pid for c in clients) and time.monotonic()<deadline:time.sleep(.01)
        time.sleep(.3)
        for c in clients:c.received=0;c.messages=0
        start=time.monotonic();tick=0
        while time.monotonic()-start<seconds:
            for i,c in enumerate(clients):
                angle=tick*.04+i
                c.send({'type':'input','mx':math.sin(angle),'mz':math.cos(angle),'yaw':angle%6.28,'seq':tick})
            if tick%15==0:host.send({'type':'light'})
            if tick%45==7:a.send({'type':'heavy'})
            tick+=1;time.sleep(1/30)
        elapsed=time.monotonic()-start
        time.sleep(.3)
        casts={e['id'] for e in server.sim.events if e['kind']=='cast'}
        sent=[e['id'] for e in server.sim.events if e['kind']=='cast']
        result={'version':VERSION,'seconds':round(elapsed,1),
                'bytes_per_second_per_client':[round(c.received/elapsed) for c in clients],
                'snapshots_per_second':round(sum(c.messages for c in clients)/len(clients)/elapsed,1),
                'casts_seen_by_ally_and_friend':all(set(sent)<=c.casts for c in (a,b))}
        print(json.dumps(result))
        for c in clients:c.running=False;c.sock.close()
    finally:
        server.stop()


if __name__=='__main__':main()
