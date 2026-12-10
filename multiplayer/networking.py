"""Compact room codes contain the advertised IPv4, TCP port, and room nonce."""
import base64,ipaddress,secrets,socket,struct,json
MAX_PACKET=262144

def local_ip():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:s.connect(('192.0.2.1',9));return s.getsockname()[0]
    except OSError:return '127.0.0.1'
    finally:s.close()

def room_code(ip,port,nonce=None):
    nonce=nonce or secrets.token_bytes(3)
    data=ipaddress.IPv4Address(ip).packed+struct.pack('!H',port)+nonce
    code=base64.b32encode(data).decode().rstrip('=')
    return '-'.join(code[i:i+5] for i in range(0,len(code),5)),nonce.hex()

def decode_code(code):
    try:
        raw=code.strip().upper().replace('-','').replace(' ','')
        data=base64.b32decode(raw+'='*((-len(raw))%8))
        if len(data)!=9:raise ValueError()
        ip=str(ipaddress.IPv4Address(data[:4]));port=struct.unpack('!H',data[4:6])[0]
        if not port:raise ValueError()
        return ip,port,data[6:].hex()
    except Exception as e:raise ValueError('Invalid room code. Paste the complete code from your friend.') from e

def packet(obj):return json.dumps(obj,separators=(',',':'),allow_nan=False).encode()+b'\n'
