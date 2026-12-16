import socket,threading,json,time,queue
from collections import deque
from config import VERSION
from multiplayer.networking import decode_code,decode,packet,MAX_PACKET,ProtocolError

SLOW_KEYS=('quest','archive','opened','items')
EVENT_HISTORY=160

# Server refusal codes, explained in the player's language.
REFUSALS={
    'version':'Andere spelversie. De host speelt {host}, jij speelt {mine}. Gebruik op alle apparaten dezelfde versie.',
    'code':'Deze roomcode is verlopen of klopt niet. Vraag de host om de code die nu in P → Room staat.',
    'full':'De room is vol (room full, maximaal 4 spelers).',
    'profile':'De host weigerde dit personage: {message}',
    'rate':'De verbinding stuurde te veel berichten en is gesloten.',
    'protocol':'De verbinding stuurde een ongeldig bericht en is gesloten.',
    'stopped':'De host heeft de room gesloten na een fout. Je voortgang is opgeslagen.',
}


def explain_connect_error(error,ip,port):
    where=f'{ip}:{port}'
    if isinstance(error,ConnectionRefusedError):
        return (f'Room niet bereikbaar op {where}: daar luistert geen room. Staat de room van de host nog open '
                f'en is de code van deze sessie?')
    if isinstance(error,(socket.timeout,TimeoutError)):
        return (f'Geen antwoord van {where}. Zitten jullie op hetzelfde netwerk? Sta Python toe in de firewall '
                f'van de host, of gebruik een VPN voor spelen via internet.')
    return f'Room niet bereikbaar op {where}: {error}'


class RoomClient:
    def __init__(self,code,profile):
        self.updates=queue.SimpleQueue();self.code=code;self.profile=profile;self.pid=None;self.snapshot=None;self.error='';self.error_code='';self.status='Verbinden…';self.running=True;self.sock=None;self.send_lock=threading.Lock();self.received_at=0.;self.generation=0
        self.cache={};self.characters={};self.events=deque(maxlen=EVENT_HISTORY);self.entities={'players':{},'enemies':{}}
        self.bytes_received=0;self.bytes_sent=0;self.snapshots=0;self.connected_at=0.
        self.thread=threading.Thread(target=self.connect,daemon=True,name='SpiritWorldClient');self.thread.start()
    def fail(self,code,message):
        self.error_code=code;self.error=message;self.status='Verbinding verbroken'
    def apply(self,kind,changes,order):
        """Merge per-field entity diffs into fresh dicts and return them in server order."""
        store=dict(self.entities[kind])
        for change in changes:
            base=store.get(change['id'],{})
            merged={**base,**{k:v for k,v in change.items() if k!='_del'}}
            for key in change.get('_del',()):merged.pop(key,None)
            store[change['id']]=merged
        if order is None:order=list(store)
        self.entities[kind]={eid:store[eid] for eid in order if eid in store}
        return list(self.entities[kind].values())
    def merge(self,data):
        """Rebuild a full snapshot from the server's per-peer delta.

        Cached values are replaced, never mutated, so the game thread can keep
        reading the previous snapshot while a new one is assembled here.
        """
        if data.get('full'):
            self.cache.clear();self.characters={};self.events.clear();self.entities={'players':{},'enemies':{}}
        for key in SLOW_KEYS+('day_time','fields','difficulty','enemy_ids'):
            if key in data:self.cache[key]=data[key]
        player_ids=data.get('player_ids')
        if player_ids is None:player_ids=[p['id'] for p in data.get('players',[])]
        players=self.apply('players',data.get('players',[]),player_ids)
        enemies=self.apply('enemies',data.get('enemies',[]),self.cache.get('enemy_ids'))
        characters=dict(self.characters)
        characters.update(data.get('characters',{}))
        present={p['id'] for p in players}
        self.characters={pid:c for pid,c in characters.items() if pid in present}
        last=self.events[-1]['id'] if self.events else 0
        for event in data.get('events',[]):
            if event.get('id',0)>last:self.events.append(event);last=event['id']
        snapshot={'time':data.get('time',0.),
                  'players':[{**p,'character':self.characters[p['id']]} for p in players if p['id'] in self.characters],
                  'enemies':enemies,'projectiles':data.get('projectiles',[]),
                  'quest':self.cache.get('quest',{'started':False,'seals':[],'finished':False}),
                  'archive':self.cache.get('archive',{'started':False,'bells':[],'completed':False}),
                  'opened':self.cache.get('opened',[]),'items':self.cache.get('items',[]),
                  'events':list(self.events)}
        for key in ('day_time','fields','difficulty'):
            snapshot[key]=self.cache[key]
        if 'moon_view' in data:snapshot['moon_view']=data['moon_view']
        return snapshot
    def connect(self):
        ip=port=None
        try:
            ip,port,nonce=decode_code(self.code)
        except ValueError as e:
            self.fail('code',str(e));self.running=False;return
        try:
            try:
                self.sock=socket.create_connection((ip,port),timeout=5);self.sock.settimeout(6)
            except OSError as e:
                self.fail('unreachable',explain_connect_error(e,ip,port));return
            if not self.running:self.sock.close();return
            self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            self.status='Verbonden, wachten op de host…';self.connected_at=time.monotonic()
            self.send({'type':'hello','nonce':nonce,'version':VERSION,'profile':self.profile});buffer=b''
            while self.running:
                try:data=self.sock.recv(65536)
                except (socket.timeout,TimeoutError):
                    raise ConnectionError('De host reageert niet meer. Je laatste voortgang is opgeslagen.')
                if not data:raise ConnectionError('De host heeft de room gesloten. Je laatste voortgang is opgeslagen.')
                self.bytes_received+=len(data)
                buffer+=data
                while b'\n' in buffer:
                    line,buffer=buffer.split(b'\n',1)
                    if not line.strip():continue
                    obj=decode(line,limit_depth=False)
                    kind=obj['type']
                    if kind=='welcome':self.pid=obj.get('pid');self.status='Verbonden'
                    elif kind=='snapshot' and isinstance(obj.get('data'),dict):
                        self.snapshot=self.merge(obj['data']);self.received_at=time.monotonic();self.generation+=1;self.snapshots+=1
                    elif kind in ('character_switched','switch_denied'):self.updates.put(obj)
                    elif kind=='error':
                        code=str(obj.get('code','error'))
                        template=REFUSALS.get(code)
                        message=str(obj.get('message',''))
                        text=template.format(host=obj.get('version','?'),mine=VERSION,message=message) if template else message
                        self.fail(code,text or 'De host weigerde de verbinding.');return
                if len(buffer)>MAX_PACKET:raise ProtocolError('Server packet too large')
        except ProtocolError as e:
            if self.running:self.fail('protocol','Ongeldig bericht van de host: '+str(e))
        except (OSError,ValueError,KeyError,TypeError,ConnectionError) as e:
            if self.running:self.fail('disconnected',str(e) or type(e).__name__)
        except Exception as e:
            if self.running:self.fail('disconnected','Verbinding verbroken door een onverwachte fout: '+type(e).__name__)
        finally:
            self.running=False
            if self.sock:
                try:self.sock.close()
                except OSError:pass
    def send(self,obj):
        if not self.sock:return
        try:
            data=packet(obj)
            with self.send_lock:self.sock.sendall(data)
            self.bytes_sent+=len(data)
        except (OSError,ValueError) as e:
            if self.running and not self.error:self.fail('disconnected',str(e))
    def close(self):
        if self.sock and self.running and self.pid:
            # Tell the host right away instead of waiting for a timeout.
            try:
                with self.send_lock:self.sock.sendall(packet({'type':'bye'}))
            except OSError:pass
        self.running=False
        if self.sock:
            try:self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            try:self.sock.close()
            except OSError:pass
        self.thread.join(timeout=1)
