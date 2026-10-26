"""One response on loopback through task-owned SSH forwarding; no logging/disk."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import subprocess,threading
class Handler(BaseHTTPRequestHandler):
    used=False
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path!='/credential-once' or Handler.used:return self.send_error(404)
        Handler.used=True
        try:secret=subprocess.check_output(['gh','auth','token'],stderr=subprocess.DEVNULL,timeout=15).strip()
        except Exception:return self.send_error(503)
        self.send_response(200);self.send_header('Content-Length',str(len(secret)));self.end_headers();self.wfile.write(secret)
        del secret;threading.Thread(target=self.server.shutdown,daemon=True).start()
ThreadingHTTPServer(('127.0.0.1',18767),Handler).serve_forever()
