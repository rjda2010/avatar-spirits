import socket,threading,json,time,queue
from config import VERSION
from multiplayer.networking import decode_code,packet,MAX_PACKET

class RoomClient:
    def __init__(self,code,profile):
        self.updates=queue.SimpleQueue();self.code=code;self.profile=profile;self.pid=None;self.snapshot=None;self.error='';self.status='Connecting…';self.running=True;self.sock=None;self.send_lock=threading.Lock();self.received_at=0.;self.generation=0
        self.thread=threading.Thread(target=self.connect,daemon=True,name='SpiritWorldClient');self.thread.start()
    def connect(self):
        try:
            ip,port,nonce=decode_code(self.code);self.sock=socket.create_connection((ip,port),timeout=5);self.sock.settimeout(6)
            if not self.running:self.sock.close();return
            self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            self.send({'type':'hello','nonce':nonce,'version':VERSION,'profile':self.profile});buffer=b''
            while self.running:
                data=self.sock.recv(65536)
                if not data:raise ConnectionError('The host closed the room. Your latest character progress is saved.')
                buffer+=data
                if len(buffer)>MAX_PACKET:raise ConnectionError('Server packet too large')
                while b'\n' in buffer:
                    line,buffer=buffer.split(b'\n',1);obj=json.loads(line)
                    if obj['type']=='welcome':self.pid=obj['pid'];self.status='Connected'
                    elif obj['type']=='snapshot':self.snapshot=obj['data'];self.received_at=time.monotonic();self.generation+=1
                    elif obj['type'] in ('character_switched','switch_denied'):self.updates.put(obj)
                    elif obj['type']=='error':raise ConnectionError(obj['message'])
        except (OSError,ValueError,KeyError,ConnectionError) as e:
            if self.running:self.error=str(e);self.status='Disconnected'
        finally:
            self.running=False
            if self.sock:self.sock.close()
    def send(self,obj):
        if not self.sock:return
        try:
            with self.send_lock:self.sock.sendall(packet(obj))
        except OSError as e:
            if self.running:self.error=str(e)
    def close(self):
        self.running=False
        if self.sock:
            try:self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            self.sock.close()
        self.thread.join(timeout=1)
