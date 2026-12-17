"""Meerada Camera Agent — prototype.

Installed on the partner's machine (the PC or NVR that already sees the cameras).

  camera (RTSP / HLS / file, on the local network)
     -> anonymize.py on this machine (masks, motion veil, faces, plates, fail closed)
     -> numbers + anonymized JPEG
     -> OUTBOUND https to the Meerada relay, signed per device (HMAC-SHA256)

The agent opens no port to the internet. Its status page listens on 127.0.0.1
only, and shows the partner the same anonymized frames the public sees, with a
local pause switch per camera. Video leaves only while someone is watching;
otherwise one anonymized frame and the numbers every idle_interval seconds.
No audio is read, nothing is recorded.

Run:
    .venv\\Scripts\\python agent.py config.json
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
import threading
import time
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2

from anonymize import Anonymizer, blocked_card

STATUS_HOST = "127.0.0.1"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


class Camera:
    def __init__(self, cfg: dict, agent: "Agent"):
        self.cfg, self.agent = cfg, agent
        self.id = cfg["id"]
        self.fps = float(cfg.get("fps", 4))
        self.anon = Anonymizer(masks=cfg.get("masks", []))
        self.raw = None              # latest raw frame — lives only in this process' memory
        self.raw_lock = threading.Lock()
        self.jpeg = self._encode(blocked_card("starting"))
        self.stats = {}
        self.window = deque(maxlen=int(60 * self.fps))  # one minute of per-frame numbers
        self.paused = bool(cfg.get("paused", False))
        self.viewers = 0
        self.sent = 0
        self.source_ok = False

    # capture: keep only the newest raw frame
    def reader(self):
        src, loop = self.cfg["source"], bool(self.cfg.get("loop"))
        backoff = 2
        while True:
            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                self.source_ok = False
                log(self.id, "source not answering, retry in", backoff, "s")
                time.sleep(backoff)
                backoff = min(60, backoff * 2)
                continue
            backoff, self.source_ok = 2, True
            src_fps = cap.get(cv2.CAP_PROP_FPS) or 25
            is_file = loop  # clips play at their own pace instead of as fast as we can decode
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                with self.raw_lock:
                    self.raw = frame
                if is_file:
                    time.sleep(1 / max(1, src_fps))
            cap.release()
            self.source_ok = False
            if loop:
                time.sleep(0.5)  # a short clip ended; reopen for the newest one
            else:
                log(self.id, "stream ended, reconnecting")
                time.sleep(backoff)

    # privacy pipeline at self.fps
    def processor(self):
        while True:
            t0 = time.time()
            with self.raw_lock:
                frame, self.raw = self.raw, None
            if frame is not None:
                out, st = self.anon.process(frame)
                del frame
                self.jpeg = self._encode(out)
                d = st.as_dict()
                if not st.blocked:
                    self.window.append(d)
                self.stats = self._aggregate(d)
            time.sleep(max(0.0, 1 / self.fps - (time.time() - t0)))

    @staticmethod
    def _encode(img) -> bytes:
        return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 72])[1].tobytes()

    def _aggregate(self, now: dict) -> dict:
        w = list(self.window)
        avg = lambda k: round(sum(x.get(k, 0) or 0 for x in w) / len(w), 3) if w else 0
        motion = avg("motion")
        level = "quiet" if motion < 0.02 else "moderate" if motion < 0.08 else "busy"
        agg = {"level": level, "avg60": {k: avg(k) for k in ("moving", "motion", "faces", "plates")},
               "now": now, "updated": int(time.time())}
        if any("people" in x for x in w):
            agg["avg60"].update(people=avg("people"), vehicles=avg("vehicles"))
        return agg

    # outbound uplink to the relay
    def uplink(self):
        idle = float(self.agent.cfg.get("idle_interval", 30))
        last_full = 0.0
        while True:
            if self.paused:
                time.sleep(1)
                continue
            # Watched: every frame. Not watched: one frame per idle interval and an
            # empty signed heartbeat every 2 s, so a new viewer is noticed at once.
            full = self.viewers > 0 or time.time() - last_full >= idle
            try:
                body = self.jpeg if full else b""
                res = self.agent.post(f"/ingest/{self.agent.device}/{self.id}", body, self.stats)
                self.viewers = int(res.get("viewers", 0))
                if res.get("register"):
                    self.agent.wake_register.set()
                if full:
                    self.sent += 1
                    last_full = time.time()
            except Exception as e:
                log(self.id, "relay unreachable:", type(e).__name__, str(e)[:80])
                self.viewers = 0
                time.sleep(5)
                continue
            time.sleep(1 / self.fps if self.viewers else 2)

    def public(self) -> dict:
        c = self.cfg
        return {"id": self.id, "name": c.get("name", self.id), "lat": c.get("lat"), "lon": c.get("lon")}


class Agent:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.device = cfg["device_id"]
        self.key = cfg["device_key"].encode()
        self.relay = cfg["relay_url"].rstrip("/")
        self.cams = {c["id"]: Camera(c, self) for c in cfg["cameras"]}
        self.wake_register = threading.Event()  # set when the relay does not know us (it restarted)

    def sign(self, path: str, body: bytes, ts: str) -> str:
        msg = f"{path}|{ts}|{hashlib.sha256(body).hexdigest()}".encode()
        return hmac.new(self.key, msg, hashlib.sha256).hexdigest()

    def post(self, path: str, body: bytes, stats: dict | None = None) -> dict:
        ts = str(int(time.time()))
        headers = {"Content-Type": "application/octet-stream", "X-Device": self.device, "X-Ts": ts,
                   "X-Sig": self.sign(path, body, ts)}
        if stats is not None:
            headers["X-Stats"] = json.dumps(stats, separators=(",", ":"))
        req = urllib.request.Request(self.relay + path, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def register(self):
        while True:
            try:
                body = json.dumps({"cameras": [c.public() for c in self.cams.values()]}).encode()
                self.post(f"/register/{self.device}", body)
                log("registered", len(self.cams), "cameras with", self.relay)
            except Exception as e:
                log("register failed:", type(e).__name__, str(e)[:80])
                time.sleep(10)
                continue
            self.wake_register.clear()
            self.wake_register.wait(600)

    def run(self):
        for cam in self.cams.values():
            for fn in (cam.reader, cam.processor, cam.uplink):
                threading.Thread(target=fn, daemon=True, name=f"{cam.id}-{fn.__name__}").start()
        threading.Thread(target=self.register, daemon=True).start()
        port = int(self.cfg.get("status_port", 8771))
        srv = ThreadingHTTPServer((STATUS_HOST, port), make_status_handler(self))
        log(f"status page http://{STATUS_HOST}:{port}/  (local only)")
        srv.serve_forever()


STATUS_HTML = """<!doctype html><meta charset=utf-8><title>Meerada Camera Agent</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<style>body{margin:0;background:#090D16;color:#EEF2F8;font:14px 'IBM Plex Sans',system-ui,sans-serif}
.w{max-width:1100px;margin:0 auto;padding:1.2rem}h1{font-size:1.3rem;margin:.2rem 0}.m{color:#8B96AB;font-size:.82rem}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:1rem;margin-top:1rem}
.c{background:#111827;border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:.7rem}
.c img{width:100%;aspect-ratio:16/9;object-fit:contain;background:#000;border-radius:8px}
.row{display:flex;justify-content:space-between;align-items:center;margin-top:.4rem;gap:.5rem}
button{font:inherit;border:0;border-radius:8px;padding:.35rem .8rem;cursor:pointer;background:#2DD4BF;color:#05201C;font-weight:600}
button.off{background:#FB7185;color:#2a0710}.k{font-family:monospace;font-size:.78rem;color:#8B96AB}
.lv{font-weight:600}.quiet{color:#34D399}.moderate{color:#F5B64B}.busy{color:#FB7185}</style>
<div class=w><div class=m>MEERADA CAMERA AGENT · this computer only</div><h1 id=dev></h1>
<div class=m>You see exactly what leaves this computer: the anonymized picture and the numbers. The original video never leaves.</div>
<div class=g id=g></div></div>
<script>
function tick(){fetch('status.json').then(r=>r.json()).then(s=>{document.getElementById('dev').textContent=s.device+' → '+s.relay;
var g=document.getElementById('g');s.cameras.forEach(c=>{var el=document.getElementById('c-'+c.id);
if(!el){el=document.createElement('div');el.className='c';el.id='c-'+c.id;el.innerHTML='<img><div class=row><b></b><button></button></div><div class=k></div>';g.appendChild(el);
el.querySelector('button').onclick=()=>fetch('pause/'+c.id,{method:'POST'}).then(tick)}
el.querySelector('img').src='cam/'+c.id+'.jpg?'+Date.now();el.querySelector('b').textContent=c.name;
var b=el.querySelector('button');b.textContent=c.paused?'Paused — resume':'Sharing — pause';b.className=c.paused?'off':'';
var st=c.stats||{},a=st.avg60||{};el.querySelector('.k').innerHTML=(c.source_ok?'source ok':'source down')+' · viewers '+c.viewers+' · sent '+c.sent+
'<br>activity <span class="lv '+(st.level||'')+'">'+(st.level||'—')+'</span> · moving '+(a.moving??'—')+' · faces blurred '+(st.now?st.now.faces:'—')+' · plates '+(st.now?st.now.plates:'—')+(st.now&&st.now.people!=null?' · people '+st.now.people+' · vehicles '+st.now.vehicles:'')+' · detector '+(st.now&&st.now.detector||'—')+' · '+(st.now?st.now.ms:'—')+'ms'+(st.now&&st.now.blocked?' · <b style=color:#FB7185>blocked: '+st.now.blocked+'</b>':'')})})}
tick();setInterval(tick,1500);
</script>"""


def make_status_handler(agent: Agent):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/":
                return self._send(200, STATUS_HTML.encode(), "text/html; charset=utf-8")
            if p == "/status.json":
                s = {"device": agent.device, "relay": agent.relay, "cameras": [
                    {**c.public(), "paused": c.paused, "viewers": c.viewers, "sent": c.sent,
                     "source_ok": c.source_ok, "stats": c.stats} for c in agent.cams.values()]}
                return self._send(200, json.dumps(s).encode(), "application/json")
            if p.startswith("/cam/") and p.endswith(".jpg"):
                cam = agent.cams.get(p[5:-4])
                if cam:
                    return self._send(200, cam.jpeg, "image/jpeg")
            self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path.startswith("/pause/"):
                cam = agent.cams.get(self.path[7:])
                if cam:
                    if not cam.paused:  # last thing out: a card, so viewers never see a stale frame
                        try:
                            agent.post(f"/ingest/{agent.device}/{cam.id}", Camera._encode(blocked_card("paused by the camera owner")), {"paused": True})
                        except Exception:
                            pass
                    cam.paused = not cam.paused
                    log(cam.id, "paused" if cam.paused else "resumed", "by the partner")
                    return self._send(200, b"{}", "application/json")
            self._send(404, b"not found", "text/plain")

    return H


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "config.json")
    Agent(json.loads(path.read_text(encoding="utf-8"))).run()
