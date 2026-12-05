"""Render launcher for the tested V0.2 server source distribution.
Unpack and verify the original server.py before running it.
Without a configured data source, use a fresh empty database, never old records.
"""
import os, gzip, hashlib, tempfile, runpy, re, py_compile
from urllib.parse import urlsplit
from pathlib import Path
ROOT=Path(__file__).resolve().parent
source=gzip.decompress((ROOT/"server-v02.py.gz").read_bytes())
if hashlib.sha256(source).hexdigest()!="18364745e093a5aa290b72d5db71ad6b8a11e3ee33d1de7c9232cb4fd7dec661":
    raise SystemExit("Server source integrity check failed")
(ROOT/"server.py").write_bytes(source)
py_compile.compile(str(ROOT/"server.py"),doraise=True)
py_compile.compile(str(ROOT/"bridge_adapter.py"),doraise=True)
room=os.environ.get("ROOM_ID","")
upstream=os.environ.get("DYHUB_URL","")
password=os.environ.get("DASHBOARD_PASSWORD","")
os.environ["HOST"]="0.0.0.0"
bridge=os.environ.get("DYHUB_BRIDGE_URL","").rstrip("/")
token=os.environ.get("DYHUB_TOKEN","")
if bridge and token:
    if not (re.fullmatch(r"\d{1,32}",room) and urlsplit(bridge).scheme=="https" and urlsplit(bridge).hostname and len(token)>=32 and len(password)>=16):
        raise SystemExit("Authorized bridge mode requires HTTPS, room ID, collector token and dashboard password.")
    import server, bridge_adapter, threading
    server.init()
    server.mark_gap("服务重启，数据完整性待核实")
    threading.Thread(target=bridge_adapter.worker,daemon=True).start()
    print("Live Ledger V0.2: authorized bridge adapter enabled",flush=True)
    server.ThreadingHTTPServer(("0.0.0.0",server.PORT),server.Handler).serve_forever()
elif upstream:
    if not (re.fullmatch(r"\d{1,32}",room) and urlsplit(upstream).scheme in ("http","https") and urlsplit(upstream).hostname and len(password)>=16):
        raise SystemExit("Live mode requires an authorized upstream, numeric ROOM_ID, and DASHBOARD_PASSWORD of at least 16 characters.")
    runpy.run_path(str(ROOT/"server.py"),run_name="__main__")
else:
    if room and not re.fullmatch(r"\d{1,32}",room):
        raise SystemExit("Invalid ROOM_ID")
    os.environ["DB_PATH"]=str(Path(tempfile.mkdtemp(prefix="ledger-preview-"))/"preview.db")
    import server
    server.init()
    if bridge:
        server.health.update(state="等待采集授权",roomConnection="未连接",transport="待授权",error="尚未配置采集密钥与网页密码")
    print("Live Ledger V0.2 ready; source authorization pending",flush=True)
    class PreviewHandler(server.Handler):
        def do_GET(self):
            if self.path=="/healthz":
                body=b'{"ok":true,"backend":"v0.2","source":"unconfigured"}'
                self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body);return
            super().do_GET()
    server.ThreadingHTTPServer(("0.0.0.0",server.PORT),PreviewHandler).serve_forever()
