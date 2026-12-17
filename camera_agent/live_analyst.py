"""Meerada Live Analyst: watch one public live stream nonstop and keep street-business numbers.

    .venv\\Scripts\\python live_analyst.py --cam <id from site/live/cameras.json> --out ..\\site\\live\\feeds\\<slug>
    .venv\\Scripts\\python live_analyst.py --source <m3u8> --lat .. --lon .. --name ".." --out ...

Writes into --out:
  minutes.jsonl   one line per minute (kept across restarts: the history behind hourly/daily averages)
  state.json      every 20 s: live counts, rates, hour-of-day profile, signal timing, safety, insights
  frame.jpg       every 20 s: anonymized frame (faces/plates/people blurred, downscaled)
  context.json    address, businesses around, highlights, local time, weather

Only numbers and anonymized frames are kept. No identities, no plates, no raw video.
"""
from __future__ import annotations

import argparse
import json
import math
import threading
import time
from collections import Counter, defaultdict, deque
from pathlib import Path

import cv2
import numpy as np

import analytics as an
import context as ctxmod
from anonymize import Anonymizer

VEH = ("car", "bus", "truck")
TWO = ("motorcyclist", "cyclist", "fast_rider", "motorcycle", "bicycle")
ALL = ("person",) + VEH + ("motorcyclist", "cyclist", "fast_rider")

# Typical urban weekday share of daily traffic by local hour (sum = 1). Used only to project a
# daily total from the hours actually measured; labelled as a projection in the dashboard.
VEH_PROFILE = [.011, .007, .005, .005, .008, .019, .043, .066, .067, .055, .052, .055,
               .058, .058, .062, .068, .074, .074, .058, .045, .038, .033, .025, .017]
PED_PROFILE = [.008, .005, .003, .002, .002, .005, .015, .035, .055, .055, .058, .068,
               .080, .078, .072, .070, .072, .075, .068, .058, .045, .035, .025, .015]


# --- stream reader ---------------------------------------------------------------------
class Reader(threading.Thread):
    """Decodes the stream and queues frames sampled at `fps` in VIDEO time. Live HLS arrives in
    bursts (one segment every few seconds), so wall-clock time would break tracking."""

    def __init__(self, url, fps):
        super().__init__(daemon=True)
        self.url, self.fps, self.ok, self.reconnects = url, fps, False, 0
        self.q = deque(maxlen=int(fps * 90))
        self.base = 0.0  # keeps video time increasing across reconnects
        self.last_frame_wall = 0.0

    def run(self):
        while True:
            cap = cv2.VideoCapture(self.url)
            if not cap.isOpened():
                self.ok = False
                time.sleep(10)
                continue
            fails, kept, first = 0, None, None
            while fails < 50:
                ok, fr = cap.read()
                if not ok:
                    fails += 1
                    time.sleep(0.1)
                    continue
                fails = 0
                vt = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
                if first is None:
                    first = vt
                t = self.base + (vt - first)
                self.ok, self.last_frame_wall = True, time.time()
                if kept is None or t - kept >= 1.0 / self.fps - 1e-3:
                    kept = t
                    self.q.append((fr, t))
            cap.release()
            self.ok = False
            self.reconnects += 1
            self.base = (kept or self.base) + 30  # a gap so tracks never join across reconnects
            time.sleep(5)

    def pop(self):
        try:
            return self.q.popleft()
        except IndexError:
            return None, None


# --- small geometry helpers -----------------------------------------------------------
def vel(tr, span=1.0):
    """Velocity of the foot point in px/s over the last ~span seconds."""
    if len(tr.times) < 2:
        return 0.0, 0.0
    k = len(tr.times) - 2
    while k > 0 and tr.times[-1] - tr.times[k] < span:
        k -= 1
    dt = tr.times[-1] - tr.times[k]
    if dt <= 0:
        return 0.0, 0.0
    (x0, y0), (x1, y1) = tr.foot(k), tr.foot(-1)
    return (x1 - x0) / dt, (y1 - y0) / dt


def net_cross(d, W, H):
    (x0, y0), (x1, y1) = d["foot0"], d["foot1"]
    return (y0 - H / 2) * (y1 - H / 2) < 0 or (x0 - W / 2) * (x1 - W / 2) < 0


def heading(d):
    (x0, y0), (x1, y1) = d["foot0"], d["foot1"]
    dx, dy = x1 - x0, y1 - y0
    if abs(dx) < 1 and abs(dy) < 1:
        return None
    if abs(dy) >= abs(dx):
        return "down" if dy > 0 else "up"
    return "right" if dx > 0 else "left"


def autocorr_cycle(sig, lo=30, hi=180):
    """Signal cycle length from the 1 Hz 'which axis moves' series; None if there is no clear cycle."""
    x = np.asarray(sig, np.float32)
    if len(x) < 3 * lo or x.std() < 1e-3:
        return None, 0.0
    x = x - x.mean()
    best, best_r = None, 0.0
    for lag in range(lo, min(hi, len(x) // 2) + 1):
        a, b = x[:-lag], x[lag:]
        r = float((a * b).sum() / math.sqrt((a * a).sum() * (b * b).sum() + 1e-9))
        if r > best_r:
            best, best_r = lag, r
    return (best, best_r) if best_r > 0.3 else (None, best_r)


# --- the analyst ------------------------------------------------------------------------
class Analyst:
    def __init__(self, a):
        self.a = a
        self.out = Path(a.out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.model = an.ClassObjects(score=0.3)
        self.anon = Anonymizer(warmup_frames=0)
        self.tracker = an.Tracker(max_gap_s=2.0)
        self.W = self.H = None
        self.started = time.time()
        self.minute = None
        self.reset_minute()
        self.sec = deque(maxlen=1800)        # per second: (t, moving vertical, moving horizontal, stopped veh, peds moving)
        self.sec_acc = None
        self.alerts = deque(maxlen=60)       # recent safety events
        self.pairs_seen = {}                 # (id_a, id_b) -> t, to count each near miss once
        self.heat = None
        self.fixtures = []
        self.frames = 0
        self.live = Counter()
        self.history = self.load_history()
        self.ctx = {}

    def reset_minute(self):
        self.m = {"cross": Counter(), "moving": Counter(), "dir": defaultdict(Counter), "occ": defaultdict(float),
                  "occ_n": 0, "near_ped": 0, "near_veh": 0, "parked": 0, "speeds": defaultdict(list), "dwell": [],
                  "obs": 0.0, "fast_veh": 0}

    def load_history(self):
        f = self.out / "minutes.jsonl"
        rows = []
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
        return rows[-60 * 24 * 14:]  # two weeks in memory

    # -- per frame ------------------------------------------------------------------
    def frame(self, img, t):
        H0, W0 = img.shape[:2]
        if self.W is None:
            self.W, self.H = an.DET_W, int(H0 * an.DET_W / W0)
            self.heat = np.zeros((self.H // 8 + 1, self.W // 8 + 1), np.float32)
        im = cv2.resize(img, (self.W, self.H))
        W, H = self.W, self.H
        dets = [d for d in an.detect(self.model, im) if d[0][2] * d[0][3] < 0.35 * W * H and d[0][2] < 0.7 * W]
        # fixtures (signals, signs, statues) that the model calls "person": learned, then ignored
        dets = [d for d in dets if not (d[1] == "person" and any(an.iou(d[0], f) > 0.35 for f in self.fixtures))]
        dets = an.fuse_riders(dets)
        self.tracker.update(dets, t)
        for tr in self.tracker.tracks:
            if tr.cls == "person" and tr.times[-1] - tr.times[0] > 45 and len(tr.boxes) > 20:
                (x0, y0), (x1, y1) = tr.foot(0), tr.foot(-1)
                if math.hypot(x1 - x0, y1 - y0) < 0.25 * max(tr.box[3], 1) and                         not any(an.iou(tr.box, f) > 0.35 for f in self.fixtures):
                    self.fixtures.append(tuple(tr.box))
        self.frames += 1
        per = Counter(c for _, c, _ in dets)
        self.live = per
        for c in ALL:
            self.m["occ"][c] += per.get(c, 0)
        self.m["occ_n"] += 1
        for (x, y, w, h), c, _ in dets:
            if c == "person":
                self.heat[min(H - 1, int(y + h)) // 8, min(W - 1, int(x + w / 2)) // 8] += 1
        self.per_second(t)
        self.safety(t)
        self.finish_tracks()

    def per_second(self, t):
        mv_v = mv_h = stopped = peds = 0
        for tr in self.tracker.tracks:
            if tr.times[-1] != t or len(tr.boxes) < 3:
                continue
            vx, vy = vel(tr)
            size = max(tr.box[3], 1)
            sp = math.hypot(vx, vy) / size
            if an.GROUP[tr.cls] == "v":
                if sp < 0.08:
                    stopped += 1
                elif abs(vy) >= abs(vx):
                    mv_v += 1
                else:
                    mv_h += 1
            elif tr.cls == "person" and sp > 0.25:
                peds += 1
        s = int(t)
        if self.sec_acc and self.sec_acc[0] == s:
            a = self.sec_acc
            self.sec_acc = (s, max(a[1], mv_v), max(a[2], mv_h), max(a[3], stopped), max(a[4], peds))
        else:
            if self.sec_acc:
                self.sec.append(self.sec_acc)
            self.sec_acc = (s, mv_v, mv_h, stopped, peds)

    def safety(self, t):
        live = [tr for tr in self.tracker.tracks if tr.times[-1] == t and len(tr.boxes) >= 3]
        def walking(tr):  # a real moving pedestrian/rider, not detector jitter on a fixture
            if len(tr.boxes) < 5 or tr.times[-1] - tr.times[0] < 2:
                return False
            vx, vy = vel(tr, 1.5)
            (x0, y0), (x1, y1) = tr.foot(0), tr.foot(-1)
            h = max(tr.box[3], 1)
            return math.hypot(vx, vy) / h > 0.3 and math.hypot(x1 - x0, y1 - y0) > 0.5 * h
        peds = [tr for tr in live if an.GROUP[tr.cls] in ("p", "r") and walking(tr)]
        def travelling(tr):  # really driving: several points and moved more than its own length
            if len(tr.boxes) < 5:
                return False
            (x0, y0), (x1, y1) = tr.foot(0), tr.foot(-1)
            return math.hypot(x1 - x0, y1 - y0) > 0.8 * max(tr.box[2], tr.box[3], 1)
        vehs = [tr for tr in live if an.GROUP[tr.cls] == "v" and travelling(tr)]
        for v in vehs:
            vvx, vvy = vel(v)
            if math.hypot(vvx, vvy) / max(v.box[3], 1) < 0.3:
                continue
            for p in peds:
                key = (p.id, v.id)
                if key in self.pairs_seen:
                    continue
                pvx, pvy = vel(p)
                ph = max(p.box[3], 1)
                px, py = p.foot()
                bx, by, bw, bh = v.box
                pad = 0.25 * ph
                if bx - pad < px < bx + bw + pad and by - pad < py < by + bh + pad:
                    continue  # already overlapping on screen: perspective, not a conflict
                for tau in (0.25, 0.5, 0.75, 1.0, 1.25, 1.5):
                    qx, qy = px + pvx * tau, py + pvy * tau
                    cx, cy = bx + vvx * tau, by + vvy * tau
                    if cx - pad < qx < cx + bw + pad and cy + 0.5 * bh < qy < cy + bh + pad:
                        self.pairs_seen[key] = t
                        self.m["near_ped"] += 1
                        self.alerts.append({"t": round(t), "kind": "ped", "who": p.cls, "vehicle": v.cls, "ttc": tau})
                        break
        for i, a in enumerate(vehs):
            ax, ay = vel(a)
            if math.hypot(ax, ay) / max(a.box[3], 1) < 0.3:
                continue
            for b in vehs[i + 1:]:
                bxv, byv = vel(b)
                if math.hypot(bxv, byv) / max(b.box[3], 1) < 0.3:
                    continue
                cos = (ax * bxv + ay * byv) / (math.hypot(ax, ay) * math.hypot(bxv, byv) + 1e-9)
                if cos > 0.2 or an.iou(a.box, b.box) > 0.02:
                    continue  # same direction (following) or already overlapping on screen
                key = (min(a.id, b.id), max(a.id, b.id))
                if key in self.pairs_seen:
                    continue
                for tau in (0.25, 0.5, 0.75, 1.0):
                    pa = (a.box[0] + ax * tau, a.box[1] + ay * tau, a.box[2], a.box[3])
                    pb = (b.box[0] + bxv * tau, b.box[1] + byv * tau, b.box[2], b.box[3])
                    if an.iou(pa, pb) > 0.15:
                        self.pairs_seen[key] = t
                        self.m["near_veh"] += 1
                        self.alerts.append({"t": round(t), "kind": "veh", "who": a.cls, "vehicle": b.cls, "ttc": tau})
                        break
        if len(self.pairs_seen) > 5000:
            self.pairs_seen = {k: v for k, v in self.pairs_seen.items() if t - v < 120}

    def finish_tracks(self):
        if not self.tracker.done:
            return
        W, H = self.W, self.H
        for tr in self.tracker.confirmed(self.tracker.done):
            d = an.describe(tr, W, H)
            c = d["cls"]
            if d["static"]:
                if an.GROUP.get(tr.cls) == "v" and d["dur"] > 20:
                    self.m["parked"] += 1
                continue
            self.m["moving"][c] += 1
            if c == "person":
                self.m["dwell"].append(d["dur"])
            self.m["speeds"][c].append(d["speed"])
            if net_cross(d, W, H):
                self.m["cross"][c] += 1
                hd = heading(d)
                if hd:
                    self.m["dir"]["veh" if c in VEH else "ped" if c == "person" else "two"][hd] += 1
        self.tracker.done = []

    # -- per minute -----------------------------------------------------------------
    def close_minute(self, t_minute, obs):
        m = self.m
        n = max(1, m["occ_n"])
        rec = {"t": t_minute, "obs": round(obs, 1), "cross": dict(m["cross"]), "moving": dict(m["moving"]),
               "dir": {k: dict(v) for k, v in m["dir"].items()},
               "occ": {c: round(v / n, 2) for c, v in m["occ"].items()},
               "near_ped": m["near_ped"], "near_veh": m["near_veh"], "parked": m["parked"],
               "speed_veh": [round(x, 2) for c in VEH for x in m["speeds"].get(c, [])][:200],
               "dwell": [round(x, 1) for x in m["dwell"]][:200], "frames": m["occ_n"]}
        with open(self.out / "minutes.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        self.history.append(rec)
        self.reset_minute()

    # -- outputs ----------------------------------------------------------------------
    def snapshot(self, img):
        try:
            snap = None
            for _ in range(4):
                snap, _ = self.anon.process(img)
            w = 960
            snap = cv2.resize(snap, (w, int(snap.shape[0] * w / snap.shape[1])))
            cv2.imwrite(str(self.out / "frame.tmp.jpg"), snap, [cv2.IMWRITE_JPEG_QUALITY, 78])
            Path(self.out / "frame.tmp.jpg").replace(self.out / "frame.jpg")
            if self.heat is not None and self.heat.max() > 0:
                base = cv2.resize(snap, (self.W, self.H))
                hm = cv2.GaussianBlur(cv2.resize(self.heat, (self.W, self.H)), (0, 0), self.W / 60)
                hm = (255 * hm / hm.max()).astype(np.uint8)
                col = cv2.applyColorMap(hm, cv2.COLORMAP_INFERNO)
                mask = (hm > 12)[..., None]
                out = np.where(mask, cv2.addWeighted(base, .45, col, .55, 0), base)
                cv2.imwrite(str(self.out / "heat.tmp.jpg"), cv2.resize(out, (w, int(out.shape[0] * w / out.shape[1]))),
                            [cv2.IMWRITE_JPEG_QUALITY, 75])
                Path(self.out / "heat.tmp.jpg").replace(self.out / "heatmap.jpg")
        except Exception as e:  # fail closed: no frame rather than an unblurred one
            print("snapshot skipped:", e, flush=True)

    def signal(self):
        sec = list(self.sec)[-900:]
        if len(sec) < 180:
            return {"status": "warming", "seconds": len(sec)}
        v = np.array([s[1] for s in sec], np.float32)
        h = np.array([s[2] for s in sec], np.float32)
        stopped = np.array([s[3] for s in sec], np.float32)
        peds = np.array([s[4] for s in sec], np.float32)
        diff = np.convolve(v - h, np.ones(3) / 3, mode="same")
        cycle, r = autocorr_cycle(diff)
        busy_v = float((v > 0).mean())
        busy_h = float((h > 0).mean())
        out = {"status": "ok", "seconds": len(sec), "cycle_s": cycle, "confidence": round(r, 2),
               "share_v": round(float(((v > h) & (v > 0)).mean()), 3), "share_h": round(float(((h > v) & (h > 0)).mean()), 3),
               "busy_v": round(busy_v, 3), "busy_h": round(busy_h, 3),
               "both_moving": round(float(((v >= 2) & (h >= 2)).mean()), 3),
               "stopped_avg": round(float(stopped.mean()), 2), "peds_moving_avg": round(float(peds.mean()), 2)}
        # flows per axis from the last 15 minutes of crossings
        recent = self.history[-15:]
        obs = sum(r_["obs"] for r_ in recent) or 1
        q = Counter()
        for r_ in recent:
            for hd, n in r_["dir"].get("veh", {}).items():
                q["v" if hd in ("up", "down") else "h"] += n
        qv, qh = q["v"] * 3600 / obs, q["h"] * 3600 / obs
        out["flow_v"], out["flow_h"] = round(qv), round(qh)
        if cycle and min(out["share_v"], out["share_h"]) > 0.05:
            # Webster: saturation flow proxy = what each axis discharges while it has the green
            sv = max(qv / max(out["share_v"], 0.05), 1)
            sh = max(qh / max(out["share_h"], 0.05), 1)
            yv, yh = qv / sv, qh / sh
            Y = min(yv + yh, 0.9)
            L = 8.0  # lost time: two phases x 4 s
            c0 = max(45.0, min(150.0, (1.5 * L + 5) / (1 - Y)))
            gv = (c0 - L) * (yv / max(yv + yh, 1e-6))
            gh = (c0 - L) - gv
            out["recommend"] = {"cycle_s": round(c0), "green_v": round(gv), "green_h": round(gh),
                                "now_green_v": round(cycle * out["share_v"]), "now_green_h": round(cycle * out["share_h"])}
        else:
            out["status"] = "no_cycle"
        return out

    def state(self):
        hist = self.history
        now = time.time()
        off = (self.ctx.get("weather") or {}).get("utc_offset_s", 0)

        def rates(rows):
            obs = sum(r["obs"] for r in rows)
            if obs < 30:
                return None
            c = Counter()
            for r in rows:
                c.update(r["cross"])
            per = {k: round(c.get(k, 0) * 3600 / obs) for k in ALL}
            per["veh"] = sum(per[k] for k in VEH)
            per["two"] = sum(round(c.get(k, 0) * 3600 / obs) for k in ("motorcyclist", "cyclist", "fast_rider"))
            per["near_ped"] = round(sum(r["near_ped"] for r in rows) * 3600 / obs, 1)
            per["near_veh"] = round(sum(r["near_veh"] for r in rows) * 3600 / obs, 1)
            per["obs_min"] = round(obs / 60, 1)
            return per

        # hour-of-day profile (local time at the camera)
        by_hour = defaultdict(list)
        for r in hist:
            by_hour[int(((r["t"] + off) // 3600) % 24)].append(r)
        hours = {h: rates(rs) for h, rs in by_hour.items()}
        hours = {h: v for h, v in hours.items() if v}
        daily = {}
        for key, prof in (("veh", VEH_PROFILE), ("person", PED_PROFILE), ("two", VEH_PROFILE), ("bus", VEH_PROFILE)):
            have = [h for h in hours if hours[h]["obs_min"] >= 5]
            if not have:
                continue
            share = sum(prof[h] for h in have)
            measured = sum(hours[h][key] for h in have)
            daily[key] = {"estimate": round(measured / share) if share else None,
                          "hours_measured": len(have), "projected": len(have) < 24}
        dir_tot = defaultdict(Counter)
        for r in hist[-180:]:
            for k, v in r["dir"].items():
                dir_tot[k].update(v)
        sp = [x for r in hist[-60:] for x in r.get("speed_veh", [])]
        dw = [x for r in hist[-60:] for x in r.get("dwell", [])]
        series = [{"t": r["t"], "ped": r["cross"].get("person", 0), "veh": sum(r["cross"].get(k, 0) for k in VEH),
                   "two": sum(r["cross"].get(k, 0) for k in ("motorcyclist", "cyclist", "fast_rider")),
                   "occ_ped": r["occ"].get("person", 0), "occ_veh": round(sum(r["occ"].get(k, 0) for k in VEH), 2),
                   "obs": r["obs"]} for r in hist[-180:]]
        sig = self.signal()
        st = {"v": 1, "updated": now, "started": self.started, "cam": self.a.meta, "frame_w": self.W, "frame_h": self.H,
              "stream_ok": self.reader.ok, "reconnects": self.reader.reconnects, "backlog": len(self.reader.q), "frames": self.frames,
              "fps": round(self.frames / max(1, now - self.started), 2),
              "now": {k: self.live.get(k, 0) for k in ALL},
              "rates": {"15m": rates(hist[-15:]), "60m": rates(hist[-60:]), "all": rates(hist)},
              "minutes_total": len(hist), "hours": {str(h): v for h, v in sorted(hours.items())}, "daily": daily,
              "directions": {k: dict(v) for k, v in dir_tot.items()},
              "speed_veh": {"p50": round(float(np.percentile(sp, 50)), 2), "p85": round(float(np.percentile(sp, 85)), 2)} if len(sp) > 10 else None,
              "dwell_ped": {"p50": round(float(np.median(dw)), 1), "linger15": round(sum(x >= 15 for x in dw) / len(dw), 3)} if len(dw) > 10 else None,
              "parked_last_hour": sum(r["parked"] for r in hist[-60:]),
              "signal": sig, "alerts": list(self.alerts)[-12:], "series": series}
        st["insights"] = insights(st)
        return st

    def write_state(self):
        st = self.state()
        tmp = self.out / "state.tmp.json"
        tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.out / "state.json")

    def context_loop(self):
        while True:
            try:
                self.ctx = ctxmod.build(self.a.meta["lat"], self.a.meta["lon"], self.out)
            except Exception as e:
                print("context:", e, flush=True)
            time.sleep(1800)  # weather every 30 min, places once a day

    # -- main loop --------------------------------------------------------------------
    def run(self):
        self.reader = Reader(self.a.meta["url"], self.a.fps)
        self.reader.start()
        threading.Thread(target=self.context_loop, daemon=True).start()
        minute_start, minute_obs = time.time(), 0.0
        last_state = last_snap = 0.0
        prev_t = None
        while True:
            img, t = self.reader.pop()
            if img is not None:
                self.frame(img, t)
                if prev_t is not None and 0 < t - prev_t < 3:
                    minute_obs += t - prev_t  # video seconds actually analysed
                prev_t = t
                if time.time() - last_snap > 20:
                    last_snap = time.time()
                    self.snapshot(img)
            else:
                time.sleep(0.05)
            if time.time() - minute_start >= 60:
                self.close_minute(int(minute_start // 60 * 60), minute_obs)
                minute_start, minute_obs = time.time(), 0.0
            if time.time() - last_state > 20:
                last_state = time.time()
                try:
                    self.write_state()
                except Exception as e:
                    print("state:", e, flush=True)
                print(f"{time.strftime('%H:%M:%S')} {self.a.meta['name'][:30]} fps {self.frames / max(1, time.time() - self.started):.2f} "
                      f"now {dict(self.live)} minutes {len(self.history)}", flush=True)


# --- plain-language insights (en + he) --------------------------------------------------
def insights(st):
    out = []
    r = st["rates"]["60m"] or st["rates"]["15m"]
    if not r:
        return [{"en": "Collecting the first minutes of data.", "he": "אוספים את דקות הנתונים הראשונות."}]
    ped, veh, two, bus = r["person"], r["veh"], r["two"], r["bus"]
    if ped >= 600:
        out.append({"en": f"Strong footfall: about {ped:,} people an hour walk past, a high-street level. Good for retail, food and street-facing ads.",
                    "he": f"תנועת הולכי רגל חזקה: כ-{ped:,} איש בשעה, רמה של רחוב מסחרי. טוב לקמעונאות, מזון ושילוט פונה לרחוב."})
    elif ped >= 120:
        out.append({"en": f"Moderate footfall (~{ped:,} people/hour): neighbourhood level; convenience and services fit better than destination retail.",
                    "he": f"תנועת הולכי רגל בינונית (כ-{ped:,} לשעה): רמה שכונתית; מתאים לנוחות ושירותים יותר מקמעונאות יעד."})
    else:
        out.append({"en": f"Low footfall (~{ped:,}/hour): this spot is seen mostly from vehicles, so roadside signage beats shopfront.",
                    "he": f"מעט הולכי רגל (כ-{ped:,} לשעה): המקום נצפה בעיקר מרכבים, ולכן שילוט לכביש עדיף על חזית חנות."})
    if veh:
        out.append({"en": f"Vehicle audience: ~{veh:,} vehicles/hour (~{round(veh * 1.3):,} people in them at 1.3 per car). For outdoor ads that is the impressions base.",
                    "he": f"קהל ברכב: כ-{veh:,} רכבים לשעה (כ-{round(veh * 1.3):,} נוסעים לפי 1.3 לרכב). זה בסיס החשיפות לשלט חוצות."})
    if bus:
        out.append({"en": f"{bus} buses/hour pass: public transport serves this spot; transit riders are a walk-in audience.",
                    "he": f"{bus} אוטובוסים בשעה: תחבורה ציבורית משרתת את המקום; נוסעי התחבורה הם קהל שנכנס ברגל."})
    if veh and two / max(1, veh + two) > 0.08:
        out.append({"en": f"Two-wheelers are {100 * two / (veh + two):.0f}% of road users: worth bike/scooter parking and a protected lane study.",
                    "he": f"דו-גלגלי הם {100 * two / (veh + two):.0f}% ממשתמשי הכביש: כדאי חניית אופניים/קורקינטים ובחינת נתיב מוגן."})
    d = st.get("dwell_ped")
    if d and d["linger15"] > 0.15:
        out.append({"en": f"{100 * d['linger15']:.0f}% of pedestrians stay 15 s+ in view (waiting, browsing): a dwell spot, valuable for ads and kiosks.",
                    "he": f"{100 * d['linger15']:.0f}% מהולכי הרגל נשארים 15 שניות ומעלה בפריים (ממתינים, מסתכלים): נקודת שהייה, בעלת ערך לשילוט ולדוכנים."})
    s = st["signal"]
    if s.get("status") == "ok" and s.get("recommend"):
        rc = s["recommend"]
        dv, dh = rc["green_v"] - rc["now_green_v"], rc["green_h"] - rc["now_green_h"]
        if abs(dv) >= 5 or abs(dh) >= 5:
            out.append({"en": f"Signal timing: the observed cycle is ~{s['cycle_s']} s. Demand suggests ~{rc['cycle_s']} s with {rc['green_v']} s green for the up/down approach and {rc['green_h']} s for left/right (now about {rc['now_green_v']}/{rc['now_green_h']}).",
                        "he": f"תזמון רמזור: המחזור הנצפה כ-{s['cycle_s']} שניות. לפי הביקוש מומלץ כ-{rc['cycle_s']} שניות, {rc['green_v']} שניות ירוק לציר מעלה/מטה ו-{rc['green_h']} לציר ימין/שמאל (כיום בערך {rc['now_green_v']}/{rc['now_green_h']})."})
    if s.get("both_moving", 0) > 0.15:
        out.append({"en": f"Both directions move at the same time {100 * s['both_moving']:.0f}% of the time: permissive turns or red-light running. A protected turn phase is a classic preventable-crash fix.",
                    "he": f"שני הצירים נעים בו-זמנית {100 * s['both_moving']:.0f}% מהזמן: פניות לא מוגנות או מעבר באדום. מופע פנייה מוגן הוא תיקון קלאסי למניעת תאונות."})
    if r["near_ped"] >= 2:
        out.append({"en": f"~{r['near_ped']} pedestrian/rider near misses per hour (a vehicle reaching their path within 1.5 s). Causes to check: turning vehicles vs the crossing, a short walk phase, crossings outside the zebra.",
                    "he": f"כ-{r['near_ped']} כמעט-תאונות הולכי רגל/רוכבים בשעה (רכב מגיע למסלולם תוך 1.5 שניות). סיבות לבדיקה: רכבים פונים מול המעבר, מופע הולכי רגל קצר, חציות מחוץ למעבר החצייה."})
    if r["near_veh"] >= 3:
        out.append({"en": f"~{r['near_veh']} vehicle conflicts per hour between crossing paths: check sight lines, turn phases and speed on approach.",
                    "he": f"כ-{r['near_veh']} התנגשויות פוטנציאליות בשעה בין רכבים בנתיבים חוצים: לבדוק שדה ראייה, מופעי פנייה ומהירות בגישה."})
    if st.get("parked_last_hour", 0) >= 3:
        out.append({"en": f"{st['parked_last_hour']} vehicles stood 20 s+ in view during the last hour: kerb demand (loading, pickups, parking).",
                    "he": f"{st['parked_last_hour']} רכבים עמדו 20 שניות ומעלה בפריים בשעה האחרונה: ביקוש לשפת המדרכה (פריקה, איסוף, חניה)."})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cam", default="")
    p.add_argument("--source", default="")
    p.add_argument("--lat", type=float)
    p.add_argument("--lon", type=float)
    p.add_argument("--name", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--fps", type=float, default=3.0)
    a = p.parse_args()
    if a.cam:
        cams = json.loads((Path(__file__).parent.parent / "site" / "live" / "cameras.json").read_text(encoding="utf-8"))
        c = next(c for c in cams["cams"] if c[0] == a.cam)
        a.meta = {"id": c[0], "name": a.name or c[1], "lat": c[2], "lon": c[3], "src": c[4], "url": a.source or c[6]}
    else:
        a.meta = {"id": Path(a.out).name, "name": a.name, "lat": a.lat, "lon": a.lon, "src": "", "url": a.source}
    print("watching", a.meta, flush=True)
    Analyst(a).run()


if __name__ == "__main__":
    main()
