import json,socket
def rpc(op,**kw):
 with socket.create_connection(('127.0.0.1',18801),timeout=10) as s:
  s.settimeout(190);s.sendall(json.dumps(dict(op=op,**kw)).encode()+b'\n');b=b''
  while not b.endswith(b'\n'):
   x=s.recv(65536)
   if not x:raise RuntimeError('Disconnected; reconcile intent, never blind retry')
   b+=x
 r=json.loads(b);assert 'error' not in r,r
 if 'exit' in r:assert r['exit']==0,r
 return r
if __name__=='__main__':print(rpc('status'))
