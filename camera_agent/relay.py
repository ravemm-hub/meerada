"""Meerada relay — prototype.

The only thing partner agents talk to, and the only thing viewers read from.
Agents push anonymized frames and numbers OUT to it; it never connects into a
partner's network. It keeps only the latest frame per camera, in memory.

  POST /register/<device>          signed: camera list (name, lat, lon)
  POST /ingest/<device>/<cam>      signed: JPEG body + X-Stats; replies {"viewers": n}
  GET  /cams                       public: online partner cameras + numbers
  GET  /cam/<device>.<cam>.jpg     public: latest anonymized frame (counts as a viewer)
  GET  /cam/<device>.<cam>/mjpeg   public: anonymized stream while the connection is open

Run:
    .venv\\Scripts\\python relay.py add-device demo-tlv-01     -> prints the device key once
    .venv\\Scripts\\python relay.py serve [port]
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path(__file__).resolve().parent / "relay_data"
DEVICES = DATA / "devices.json"
MAX_SKEW = 30          # seconds a signed request stays valid
VIEWER_TTL = 8         # a viewer who has not pulled a frame for this long is gone
MAX_BODY = 2_000_000

lock = threading.Lock()
cams: dict[str, dict] = {}       # "device.cam" -> {meta, jpeg, stats, at, viewers{client: ts}}
last_ts: dict[str, int] = {}     # replay guard per signed path


def load_devices() -> dict:
    return json.loads(DEVICES.read_text()) if DEVICES.exists() else {}


def add_device(name: str):
    DATA.mkdir(exist_ok=True)
    devs = load_devices()
    key = secrets.token_hex(32)
    devs[name] = {"key": key, "added": int(time.time())}
    DEVICES.write_text(json.dumps(devs, indent=1))
    print(f"device {name}\nkey    {key}\n(put both in the agent's config.json)")


def viewers_of(c: dict) -> int:
    now = time.time()
    c["viewers"] = {k: t for k, t in c["viewers"].items() if now - t < VIEWER_TTL}
    return len(c["viewers"])


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _client(self) -> str:
        return f"{self.client_address[0]}|{self.headers.get('User-Agent', '')[:60]}"

    # --- agents -----------------------------------------------------------
    def _verify(self, path: str, body: bytes) -> str | None:
        dev = self.headers.get("X-Device", "")
        ts, sig = self.headers.get("X-Ts", "0"), self.headers.get("X-Sig", "")
        d = load_devices().get(dev)
        if not d or not path.split("/")[2] == dev:
            return None
        try:
            t = int(ts)
        except ValueError:
            return None
        if abs(time.time() - t) > MAX_SKEW:
            return None
        msg = f"{path}|{ts}|{hashlib.sha256(body).hexdigest()}".encode()
        if not hmac.compare_digest(hmac.new(d["key"].encode(), msg, hashlib.sha256).hexdigest(), sig):
            return None
        with lock:  # replay guard: timestamps per path never go backwards
            if t < last_ts.get(path, 0):
                return None
            last_ts[path] = t
        return dev

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > MAX_BODY:
            return self._send(413, b'{"error":"too large"}')
        body = self.rfile.read(n)
        path = self.path.split("?")[0]
        dev = self._verify(path, body)
        if not dev:
            return self._send(401, b'{"error":"bad signature"}')
        parts = path.strip("/").split("/")
        if parts[0] == "register":
            for c in json.loads(body).get("cameras", []):
                key = f"{dev}.{c['id']}"
                with lock:
                    cams.setdefault(key, {"jpeg": b"", "stats": {}, "at": 0, "viewers": {}})["meta"] = c
            return self._send(200, b"{}")
        if parts[0] == "ingest" and len(parts) == 3:
            key = f"{dev}.{parts[2]}"
            if not body:  # heartbeat: only asks whether anyone is watching
                with lock:
                    c = cams.get(key)
                    v = viewers_of(c) if c else 0
                    known = bool(c and c.get("meta", {}).get("name"))
                return self._send(200, json.dumps({"viewers": v, "register": not known}).encode())
            if not body.startswith(b"\xff\xd8"):
                return self._send(400, b'{"error":"jpeg only"}')
            try:
                stats = json.loads(self.headers.get("X-Stats") or "{}")
            except ValueError:
                stats = {}
            with lock:
                c = cams.setdefault(key, {"meta": {"id": parts[2]}, "viewers": {}})
                c.update(jpeg=body, stats=stats, at=time.time())
                v = viewers_of(c)
                known = bool(c.get("meta", {}).get("name"))
            return self._send(200, json.dumps({"viewers": v, "register": not known}).encode())
        self._send(404, b"{}")

    # --- viewers ----------------------------------------------------------
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/cams":
            now = time.time()
            with lock:
                out = [{"key": k, **c.get("meta", {}), "stats": c.get("stats", {}), "online": now - c.get("at", 0) < 90,
                        "age": round(now - c.get("at", 0), 1), "viewers": viewers_of(c)} for k, c in cams.items()]
            return self._send(200, json.dumps({"cams": out}).encode())
        if p.startswith("/cam/") and p.endswith(".jpg"):
            with lock:
                c = cams.get(p[5:-4])
                if c and c.get("jpeg"):
                    c["viewers"][self._client()] = time.time()
                    body = c["jpeg"]
                else:
                    body = None
            return self._send(200, body, "image/jpeg") if body else self._send(404, b"{}")
        if p.startswith("/cam/") and p.endswith("/mjpeg"):
            return self._mjpeg(p[5:-6])
        self._send(404, b"{}")

    def _mjpeg(self, key: str):
        if key not in cams:
            return self._send(404, b"{}")
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        client, last = self._client() + "|mjpeg", None
        try:
            while True:
                with lock:
                    c = cams.get(key)
                    c["viewers"][client] = time.time()
                    jpeg = c.get("jpeg")
                if jpeg and jpeg is not last:
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " +
                                     str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                    self.wfile.flush()
                    last = jpeg
                time.sleep(0.1)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with lock:
                cams.get(key, {}).get("viewers", {}).pop(client, None)
        self.close_connection = True


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "add-device":
        add_device(sys.argv[2])
    else:
        port = int(sys.argv[2]) if len(sys.argv) >= 3 else 8770
        print(f"relay on http://127.0.0.1:{port}", flush=True)
        ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
