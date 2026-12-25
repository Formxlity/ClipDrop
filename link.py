"""An ephemeral, single-browser text channel. No clipboard or file access here."""
from __future__ import annotations
from language import tr
import ipaddress
import json
import secrets
import socket
import threading
import time
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).parent / "web"
ASSETS = {"/": ("index.html", "text/html"), "/ui.css": ("ui.css", "text/css"),
          "/ui.js": ("ui.js", "text/javascript"),
          "/input.js": ("input.js", "text/javascript"),
          "/extra.css": ("extra.css", "text/css"),
          "/zxing.js": ("zxing.js", "text/javascript")}
SPEECH = WEB.parent / "SpeechBridge.exe"
MAX_PCM = 16000 * 2 * 20
HISTORY_LIMIT = 30


def transcribe(pcm, language):
    if language not in ("zh-CN", "en-US") or not 3200 <= len(pcm) <= MAX_PCM or len(pcm)%2:
        raise ValueError
    result = subprocess.run([str(SPEECH), language], input=pcm, capture_output=True,
                            timeout=28, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("speech unavailable")
    return result.stdout.decode("utf8").strip()
LAN = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
MAX = 16384
PAIR, SESSION, LIVE = 300, 1800, 600


def private(host):
    ip = ipaddress.IPv4Address(host)
    return any(ip in network for network in LAN)


def addresses():
    try:
        ips = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return []
    return list(dict.fromkeys(v[4][0] for v in ips if private(v[4][0])))


def validate(text):
    if not isinstance(text, str) or not text.strip() or "\x00" in text or len(text.encode()) > MAX:
        raise ValueError(tr("Enter nonempty text up to 16 KB", "仅支持非空文字，单条最多 16 KB"))
    return text


class Room:
    def __init__(self, clock=time.monotonic):
        self.lock = threading.RLock()
        self.clock = clock
        self.expires = clock() + PAIR
        self.secret = secrets.token_urlsafe(24)
        self.token = self.code = self.pc = self.phone = ""
        self.since = self.live_until = self.last_send = float("-inf")
        self.approved = self.closed = False
        self.receive_until = 0
        self.version = 0
        self.history = []
        self.revision = 0
        self.latest = {"phone": None, "pc": None}

    def _record(self, source, value, kind):
        self.revision += 1
        if len(self.history) >= HISTORY_LIMIT:
            victim = next(x for x in reversed(self.history) if not x["star"])
            self._remove(victim)
        self.history.insert(0, dict(id=self.revision, source=source, kind=kind, text=value,
                                    star=False, time=time.strftime("%H:%M")))
        self.latest[source] = self.revision
        setattr(self, source, value)

    def _remove(self, item):
        self.history.remove(item)
        source = item["source"]
        if self.latest[source] == item["id"]:
            self.latest[source] = None
            setattr(self, source, "")

    def edit(self, action, item_id=None, star=False):
        with self.lock:
            if not self.state()["approved"]:
                raise PermissionError
            if action == "/clear":
                self.history.clear()
                self.pc = self.phone = ""
                self.latest = {"phone": None, "pc": None}
            else:
                item = next((x for x in self.history if x["id"] == item_id), None)
                if type(item_id) is not int or not item:
                    raise ValueError
                if action == "/delete":
                    self._remove(item)
                elif action == "/star" and isinstance(star,bool):
                    if star and not item["star"] and sum(x["star"] for x in self.history)>=10:
                        raise ValueError(tr("You can star up to 10 items", "最多收藏 10 条"))
                    item["star"] = star
                else:
                    raise ValueError
            self.revision += 1

    def check(self, key):
        with self.lock:
            if (self.state()["closed"] or not self.token or not key or not key.isascii()
                    or not secrets.compare_digest(self.token, key)):
                raise PermissionError

    def stop(self):
        with self.lock:
            self.closed = True
            self.receive_until = 0
            self.approved = False
            self.secret = self.token = self.code = self.pc = self.phone = ""
            self.history.clear()
            self.latest = {"phone": None, "pc": None}
            self.live_until = float("-inf")

    def state(self):
        with self.lock:
            now = self.clock()
            if now >= self.expires:
                self.stop()
            online = self.approved and now - self.since < 5
            if not online:
                self.live_until = float("-inf")
            return dict(closed=self.closed, approved=self.approved, online=online,
                        receive=int(max(0,self.receive_until-now)),
                        code=self.code, left=max(0, int(self.expires - now)),
                        live=int(max(0, self.live_until - now)), pc=self.pc,
                        phone=self.phone, version=self.version, revision=self.revision,
                        history=[x.copy() for x in self.history])

    def join(self, key):
        with self.lock:
            if (self.state()["closed"] or self.token or not key or not key.isascii()
                    or not secrets.compare_digest(self.secret, key)):
                raise PermissionError
            self.token = secrets.token_urlsafe(32)
            self.secret = ""
            self.code = f"{secrets.randbelow(1000000):06d}"
            self.since = self.clock()
            return dict(code=self.code, token=self.token)

    def approve(self):
        with self.lock:
            if self.state()["closed"] or not self.token or self.approved or self.clock()-self.since >= 5:
                return False
            self.approved = True
            self.expires = self.clock() + SESSION
            return True

    def set_live(self, enabled, receive_only=False):
        with self.lock:
            if enabled and not self.state()["online"]:
                return False
            until=min(self.expires,self.clock()+LIVE) if enabled else 0
            self.live_until = 0 if receive_only else until
            self.receive_until = until if receive_only else 0
            return True

    def from_pc(self, text, automatic=False):
        with self.lock:
            s = self.state()
            if not s["online"] or (automatic and not s["live"]):
                return False
            self._record("pc", validate(text), "text")
            return True

    def request(self, action, key, body):
        with self.lock:
            if action == "/join":
                return self.join(key)
            self.check(key)
            if action == "/bye":
                self.stop()
                return {}
            if action == "/away":
                self.since = self.live_until = float("-inf")
                return {}
            if action == "/send":
                if not self.approved:
                    raise PermissionError
                if self.clock() - self.last_send < 0.4:
                    raise ValueError
                kind = body.get("kind","text")
                if kind not in ("text","scan","voice"):
                    raise ValueError
                self._record("phone",validate(body.get("text")),kind)
                self.version += 1
                self.last_send = self.clock()
            elif action in ("/delete","/star","/clear"):
                self.edit(action, body.get("id"), body.get("star"))
            elif action != "/poll":
                raise ValueError
            self.since = self.clock()
            s = self.state()
            out = {k: s[k] for k in ("approved", "live", "receive", "pc", "left","revision")}
            if self.approved and body.get("revision") != self.revision:
                out["history"] = s["history"]
            return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, code, data, kind="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                         "img-src 'self' blob:; media-src blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.host] or self.path not in ASSETS:
            return self.answer(404, {})
        name, kind = ASSETS[self.path]
        self.answer(200, (WEB/name).read_bytes(), kind)

    def do_POST(self):
        if (self.headers.get_all("Host") != [self.server.host]
                or self.headers.get_all("Origin") != ["http://"+self.server.host]
                or self.headers.get_content_type() != ("application/octet-stream" if self.path=="/voice" else "application/json")
                or "Transfer-Encoding" in self.headers):
            return self.answer(403, {})
        try:
            raw, = self.headers.get_all("Content-Length") or []
            length = int(raw)
            key = self.headers.get("X-Clip", "")
            if self.path == "/voice":
                room = self.server.room
                room.check(key)
                if not room.state()["approved"]:
                    raise PermissionError
                if not 3200 <= length <= MAX_PCM or length%2:
                    return self.answer(413,{})
                if not self.server.voice_slot.acquire(False):
                    return self.answer(429,{})
                try:
                    pcm = self.rfile.read(length)
                    if len(pcm)!=length:
                        raise ValueError
                    result = transcribe(pcm, self.headers.get("X-Language"))
                    room.check(key)
                    return self.answer(200, {"text":result})
                except (RuntimeError, OSError, subprocess.SubprocessError):
                    return self.answer(503,{})
                finally:
                    self.server.voice_slot.release()
            if length < 2 or length > MAX*6+128:
                return self.answer(413, {})
            body = json.loads(self.rfile.read(length).decode("utf8"))
            if not isinstance(body, dict):
                raise ValueError
            data = self.server.room.request(self.path, key, body)
        except PermissionError:
            return self.answer(403, {})
        except (TypeError, ValueError, RecursionError):
            return self.answer(400, {})
        self.answer(200, data)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, address):
        if address != "127.0.0.1" and not private(address):
            raise ValueError(tr("Select a local network address", "请选择局域网地址"))
        super().__init__((address, 0), Handler)
        self.slots = threading.BoundedSemaphore(12)
        self.voice_slot = threading.BoundedSemaphore(1)
        self.host = f"{address}:{self.server_port}"
        self.room = Room()
        self.url = "http://" + self.host + "/#" + self.room.secret
        self.thread = threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True)
        self.thread.start()

    def process_request(self, request, client_address):
        request.settimeout(5)
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        pass

    def close(self):
        self.room.stop()
        self.url = ""
        self.shutdown()
        self.server_close()
