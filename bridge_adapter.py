"""Authorized DyHub bridge adapter. Standard library only; no login bypass."""
import base64, hashlib, json, os, socket, ssl, struct, time, urllib.error, urllib.parse, urllib.request
import server

URL=os.environ.get("DYHUB_BRIDGE_URL","").rstrip("/")
TOKEN=os.environ.get("DYHUB_TOKEN","")
ACCOUNT=os.environ.get("DYHUB_ACCOUNT_ID","")
GUID="258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
LIMIT=2*1024*1024
class Denied(Exception): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect)
def request(path,body=None,authenticated=True):
    headers={"Accept":"application/json"}
    if authenticated: headers["X-Collector-Token"]=TOKEN
    raw=None if body is None else json.dumps(body).encode()
    if raw is not None: headers["Content-Type"]="application/json"
    req=urllib.request.Request(URL+path,data=raw,headers=headers)
    try:
        with opener.open(req,timeout=15) as r:
            return json.loads(r.read(LIMIT+1))
    except urllib.error.HTTPError as e:
        if e.code in (401,403): raise Denied("采集服务鉴权未通过") from None
        raise
class Socket:
    def __init__(self):
        u=urllib.parse.urlsplit(URL)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.path or u.query or u.fragment:
            raise ValueError("Bridge URL must be an HTTPS origin")
        self.sock=ssl.create_default_context().wrap_socket(socket.create_connection((u.hostname,u.port or 443),timeout=15),server_hostname=u.hostname)
        self.sock.settimeout(90)
        self.buf=b""
        try:
            key=base64.b64encode(os.urandom(16)).decode()
            path="/ws?"+urllib.parse.urlencode({"roomId":server.ROOM,"types":"gift,room,like,roomStatus"})
            host=u.netloc
            if "\r" in TOKEN or "\n" in TOKEN: raise ValueError("Invalid token")
            req=(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nX-Collector-Token: {TOKEN}\r\n\r\n")
            self.sock.sendall(req.encode("ascii"))
            while b"\r\n\r\n" not in self.buf:
                chunk=self.sock.recv(4096)
                if not chunk: raise OSError("handshake closed")
                self.buf+=chunk
                if len(self.buf)>65536: raise ValueError("oversized handshake")
            header,self.buf=self.buf.split(b"\r\n\r\n",1)
            rows=header.decode("iso-8859-1").split("\r\n")
            status=int(rows[0].split()[1])
            if status in (401,403): raise Denied("实时接口鉴权未通过")
            fields={k.lower():v.strip() for k,v in (x.split(":",1) for x in rows[1:] if ":" in x)}
            expect=base64.b64encode(hashlib.sha1((key+GUID).encode()).digest()).decode()
            if status!=101 or fields.get("sec-websocket-accept")!=expect or fields.get("upgrade","").lower()!="websocket" or fields.get("sec-websocket-extensions"):
                raise OSError("invalid WebSocket handshake")
        except Exception:
            self.close()
            raise
    def close(self):
        try:self.sock.close()
        except OSError:pass
    def read(self,n):
        while len(self.buf)<n:
            chunk=self.sock.recv(min(65536,n-len(self.buf)))
            if not chunk:raise OSError("stream closed")
            self.buf+=chunk
        x,self.buf=self.buf[:n],self.buf[n:];return x
    def send(self,op,payload=b""):
        if len(payload)>125:raise ValueError("oversized control frame")
        mask=os.urandom(4)
        self.sock.sendall(bytes([128|op,128|len(payload)])+mask+bytes(v^mask[i%4] for i,v in enumerate(payload)))
    def messages(self):
        parts=[]; total=0; fragmented=False
        while True:
            a,b=self.read(2); fin=bool(a&128); op=a&15
            if a&112 or b&128:raise ValueError("invalid server frame")
            n=b&127
            if n==126:n=struct.unpack("!H",self.read(2))[0]
            elif n==127:n=struct.unpack("!Q",self.read(8))[0]
            if n>LIMIT or (op>=8 and (not fin or n>125)):raise ValueError("invalid frame size")
            p=self.read(n)
            if op==8:
                self.send(8,p);return
            if op==9:self.send(10,p);continue
            if op==10:continue
            if op==1 and not fragmented:parts=[p];total=n
            elif op==0 and fragmented:parts.append(p);total+=n
            else:raise ValueError("unexpected frame type")
            if total>LIMIT:raise ValueError("message too large")
            fragmented=not fin
            if fin:
                yield b"".join(parts).decode("utf-8")
                parts=[];total=0
def integer(v):
    if type(v) is int:return v if 0<=v<=10**12 else None
    if isinstance(v,str) and v.isascii() and v.isdigit() and len(v)<=13:
        n=int(v);return n if n<=10**12 else None
    return None
def normalize(e):
    if not isinstance(e,dict) or str(e.get("roomId",""))!=server.ROOM:return None
    typ=e.get("type")
    if typ not in ("gift","room","like","roomStatus"):return None
    d=e.get("data");d=dict(d) if isinstance(d,dict) else {}
    e=dict(e,data=d)
    if type(e.get("id")) is int:e["id"]=str(e["id"])
    if typ=="gift":
        group=str(d.get("groupId") or d.get("traceId") or "")
        if group=="0":group=""
        pack=integer(d.get("groupCount"))
        if pack is None and "groupCount" not in d:pack=1
        repeat=integer(d.get("repeatCount"))
        if repeat is None:repeat=integer(d.get("comboCount"))
        if repeat is None and "repeatCount" not in d and "comboCount" not in d:repeat=1
        if not pack or not repeat:return e
        d["diamondCount"]=integer(d.get("diamondCount"))
        if group:
            d["groupId"]=group;d["repeatCount"]=pack*repeat
        elif repeat>1 or d.get("combo"):
            d["repeatCount"]=pack*repeat;d["combo"]=True
        else:
            # A non-combo multi-item pack with a unique event ID is one purchase.
            d["repeatCount"]=pack
            d["repeatEnd"]=False
            if pack>1 and e.get("id") and isinstance(e.get("user"),dict) and e["user"].get("id"):
                d["groupId"]="single:"+str(e["id"])
    if typ=="room":
        d["total"]=integer(d.get("total"))
        d["totalUser"]=integer(d.get("totalUser"))
    if typ=="like":d["total"]=integer(d.get("total"))
    return e
def connect_target():
    accounts=request("/api/accounts").get("accounts",[])
    print("Collector HTTP authorization succeeded; account login present:", any(isinstance(a,dict) and a.get("hasLogin") for a in accounts),flush=True)
    if not any(isinstance(a,dict) and a.get("hasLogin") for a in accounts):
        server.health.update(state="等待授权登录",transport="采集服务已认证",roomConnection="未订阅",error="采集器尚未配置有效抖音登录态")
        return False
    rooms=request("/api/rooms").get("rooms",[])
    info=next((r for r in rooms if isinstance(r,dict) and str(r.get("roomId"))==server.ROOM),{})
    status=info.get("status")
    if status not in ("live","connecting"):
        body={"roomId":server.ROOM}
        if ACCOUNT:body["accountId"]=ACCOUNT
        result=request("/api/rooms/connect",body)
        info=result.get("room") or {}
        status=info.get("status") or "not reported"
    print("Target room subscription status:",str(status)[:40],flush=True)
    server.health.update(roomConnection=str(status))
    return True
def worker():
    # Allow the separately deployed collector to finish its initial startup.
    time.sleep(8)
    delay=60
    while True:
        ws=None
        try:
            server.health.update(state="连接采集服务",transport="连接中",error="")
            ready=request("/healthz",authenticated=False)
            if not ready.get("alive"):
                raise OSError("collector not ready")
            # Authenticate HTTP first, then open the room-scoped event stream.
            request("/api/accounts")
            ws=Socket()
            print("Room-scoped WebSocket handshake succeeded",flush=True)
            if not connect_target():
                print("Collector login state not available; no room subscription",flush=True)
                return
            server.health.update(state="等待真实事件",transport="已连接",error="")
            count=0
            for raw in ws.messages():
                try:
                    e=normalize(json.loads(raw))
                    if e:
                        server.event(e)
                        count+=1
                        if e.get("type") in ("gift","room"):delay=60
                        if count==1 or count%100==0:
                            print("Accepted target-room events:",count,"last type:",e.get("type"),flush=True)
                except (ValueError,TypeError,OverflowError):
                    server.mark_gap("上游事件格式错误，可能漏记")
            raise OSError("stream closed")
        except Denied:
            print("Collector authorization rejected; stopped",flush=True)
            server.health.update(state="等待采集授权",transport="鉴权失败",roomConnection="未订阅",error="采集密钥未获服务器认可")
            return
        except urllib.error.HTTPError as exc:
            print("Collector HTTP status:",exc.code,flush=True)
            if exc.code==429:
                server.health.update(state="采集受限，已停止请求",transport="断开",roomConnection="未确认",error="HTTP 429，请确认服务限制解除后再恢复采集")
                server.mark_gap("请求受限，停止采集，记录不完整")
                return
            server.health.update(state="采集服务暂不可用",transport="断开",error="HTTP "+str(exc.code))
            server.mark_gap("采集服务不可用，可能漏记")
        except Exception as exc:
            print("Collector connection error:",type(exc).__name__,flush=True)
            server.health.update(state="断线重连",transport="断开",error=type(exc).__name__)
            server.mark_gap("采集连接中断，可能漏记")
        finally:
            if ws:ws.close()
        time.sleep(delay)
        delay=min(delay*2,900)
