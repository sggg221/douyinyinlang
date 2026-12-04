"""Read-only public preview. Never accepts real data, credentials, or room IDs."""
import os,json
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
EMPTY={"mode":"live","name":"主播","room":"","health":{"state":"未配置数据源","last":None,"error":"","transport":"未连接","roomConnection":"未配置"},"history":[],"session":None,"total":None,"online":None,"peak":None,"viewers":None,"likes":None,"quantity":0,"unknown":0,"gifts":[],"recent":[],"series":[],"onlineSeries":[]}
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        p=urlsplit(self.path).path
        if p=="/":
            b=(ROOT/"index.html").read_bytes(); ct="text/html; charset=utf-8"
        elif p=="/api/data":
            b=json.dumps(EMPTY,ensure_ascii=False).encode(); ct="application/json; charset=utf-8"
        elif p=="/healthz":
            b=b'{"ok":true,"mode":"preview"}'; ct="application/json"
        else:
            self.send_error(404); return
        self.send_response(200)
        self.send_header("Content-Type",ct)
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        try: self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError): pass
    def log_message(self,*args): pass
if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","8000"))),Handler).serve_forever()
