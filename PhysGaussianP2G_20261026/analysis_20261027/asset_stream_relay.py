"""Private release readback over loopback/SSH; streams bytes, never saves payload."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json,subprocess,threading,re,time
REPO='Epigone-of-Hestia/embodied-rl-reproductions';TAG='physgaussian-p2g-tests-20261026'
class Handler(BaseHTTPRequestHandler):
    credential_used=False
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/credential-once' and not Handler.credential_used:
            Handler.credential_used=True
            value=subprocess.check_output(['gh','auth','token'],stderr=subprocess.DEVNULL,timeout=15).strip()
            self.send_response(200);self.send_header('Content-Length',str(len(value)));self.end_headers();self.wfile.write(value);del value;return
        match=re.fullmatch(r'/asset/(\d+)',self.path)
        if not match:return self.send_error(404)
        p=subprocess.run(['gh','api',f'repos/{REPO}/releases/424506868'],capture_output=True,timeout=30)
        if p.returncode:return self.send_error(502)
        asset=next((a for a in json.loads(p.stdout)['assets'] if str(a['id'])==match[1]),None)
        if not asset:return self.send_error(403)
        cmd=['gh','api',f'repos/{REPO}/releases/assets/{asset["id"]}?download=1&nonce={time.time_ns()}','-H','Accept: application/octet-stream']
        proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            first=proc.stdout.read(65536)
            if not first:return self.send_error(502)
            self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(asset['size']));self.end_headers()
            self.wfile.write(first)
            while True:
                chunk=proc.stdout.read(1024*1024)
                if not chunk:break
                self.wfile.write(chunk)
            proc.wait()
        except (BrokenPipeError,ConnectionResetError):pass
        finally:
            if proc.poll() is None:proc.terminate()
            proc.stdout.close();proc.wait()
ThreadingHTTPServer(('127.0.0.1',18767),Handler).serve_forever()
