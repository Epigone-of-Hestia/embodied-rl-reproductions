"""One MiB in RAM per route; signed URLs and credentials never logged."""
import subprocess,urllib.request,urllib.error,json,time
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
secret=subprocess.check_output(['gh','auth','token'],stderr=subprocess.DEVNULL,timeout=15).decode().strip()
req=urllib.request.Request('https://api.github.com/repos/Epigone-of-Hestia/embodied-rl-reproductions/releases/assets/678879352?nonce='+str(time.time_ns()),headers={'Authorization':'Bearer '+secret,'Accept':'application/octet-stream','User-Agent':'P2G-route-test'})
try:
    r=urllib.request.build_opener(NoRedirect).open(req,timeout=15);r.close();raise RuntimeError('expected asset redirect')
except urllib.error.HTTPError as e:
    if e.code!=302:raise RuntimeError('metadata redirect unavailable') from None
    url=e.headers['Location'];e.close()
del secret,req
for name,opener in [('direct',urllib.request.build_opener(urllib.request.ProxyHandler({}))),('configured_route',urllib.request.build_opener())]:
    t=time.monotonic()
    try:
        with opener.open(url,timeout=12) as response:data=response.read(16*1024*1024)
        print(json.dumps({'route':name,'bytes':len(data),'seconds':time.monotonic()-t}),flush=True)
    except Exception as e:print(json.dumps({'route':name,'error_type':type(e).__name__,'seconds':time.monotonic()-t}),flush=True)
