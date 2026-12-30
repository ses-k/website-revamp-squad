"""Serves OUT_DIR under rules like those of an artifact page. Usage: python -I tools/artifact/serve.py OUT_DIR 4196"""
import sys,http.server,functools
CSP="default-src 'none'; script-src 'self' 'unsafe-inline' blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; form-action 'none'; sandbox allow-scripts allow-same-origin allow-forms allow-popups"
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self): self.send_header("Content-Security-Policy",CSP); super().end_headers()
    def log_message(self,*a): pass
class T(http.server.ThreadingHTTPServer): request_queue_size=256
T(("127.0.0.1",int(sys.argv[2])),functools.partial(H,directory=sys.argv[1])).serve_forever()
