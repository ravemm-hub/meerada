"""Street-activity analytics — runs where the agent runs, on frames held in memory.

Outputs numbers only (plus an anonymized snapshot and a heatmap drawn on it):
  * unique counts by class from a tracker: pedestrian, cyclist, motorcyclist,
    fast rider without a detected bike (most likely an e-scooter; COCO has no
    scooter class), car, bus, truck — each split moving / parked
  * occupancy (how many at once), per minute
  * pedestrian dwell time, speeds (in body-heights per second), flow directions
  * crossings of two counting lines (horizontal and vertical through the centre)
  * bus arrivals and the gaps between them (headways)
  * a pedestrian heatmap

Usage:
  .venv\\Scripts\\python analytics.py --source URL --minutes 30 --name piccadilly --out runs\\piccadilly
  --clips: the source is a short clip that is replaced every few minutes (TfL JamCams);
           each new clip is analysed once, and rates use the seconds actually observed.
"""
from __future__ import annotations

import argparse
import json
import math
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

import detectors
from anonymize import Anonymizer

COCO = {0: "person", 1: "bicycle", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
DET_W = 1280


# --- detection with the class kept ----------------------------------------------
class ClassObjects(detectors.Objects):
    """Same NanoDet as the agent, returning (box, class, score) for our classes."""

    def __call__(self, img):
        h, w = img.shape[:2]
        r = self.SIZE / max(h, w)
        nw, nh = int(round(w * r)), int(round(h * r))
        canvas = np.zeros((self.SIZE, self.SIZE, 3), np.uint8)
        top, left = (self.SIZE - nh) // 2, (self.SIZE - nw) // 2
        canvas[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh))
        self.net.setInput(cv2.dnn.blobFromImage((canvas.astype(np.float32) - self.mean) / self.std))
        outs = self.net.forward(self.net.getUnconnectedOutLayersNames())
        boxes, scores = [], []
        for stride, cls, reg, anc in zip(self.STRIDES, outs[::2], outs[1::2], self.anchors):
            cls = cls.squeeze(0) if cls.ndim == 3 else cls
            reg = reg.squeeze(0) if reg.ndim == 3 else reg
            e = np.exp(reg.reshape(-1, self.REG_MAX + 1))
            d = (e / e.sum(1, keepdims=True)).dot(self.project).reshape(-1, 4) * stride
            boxes.append(np.column_stack([anc[:, 0] - d[:, 0], anc[:, 1] - d[:, 1], anc[:, 0] + d[:, 2], anc[:, 1] + d[:, 3]]))
            scores.append(cls)
        boxes, scores = np.concatenate(boxes), np.concatenate(scores)
        cid, conf = scores.argmax(1), scores.max(1)
        keep = (conf >= self.score) & np.isin(cid, list(COCO))
        boxes, cid, conf = boxes[keep], cid[keep], conf[keep]
        out = []
        if len(boxes):
            wh = boxes.copy()
            wh[:, 2:] -= wh[:, :2]
            for i in np.array(cv2.dnn.NMSBoxes(wh.tolist(), conf.tolist(), self.score, self.iou)).flatten():
                x1, y1, x2, y2 = boxes[i]
                out.append(((int((x1 - left) / r), int((y1 - top) / r), int((x2 - x1) / r), int((y2 - y1) / r)), COCO[int(cid[i])], float(conf[i])))
        return out


def iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    return inter / max(1e-6, a[2] * a[3] + b[2] * b[3] - inter)


def detect(model, img):
    """Full frame + 2x2 overlapping tiles, merged per class."""
    H, W = img.shape[:2]
    found = list(model(img))
    th, tw = int(H / 2 * 1.25), int(W / 2 * 1.25)
    for ty in (0, H - th):
        for tx in (0, W - tw):
            for (x, y, w, h), c, s in model(img[ty:ty + th, tx:tx + tw]):
                found.append(((x + tx, y + ty, w, h), c, s))
    out = []
    for c in set(f[1] for f in found):
        group = [f for f in found if f[1] == c]
        idx = np.array(cv2.dnn.NMSBoxes([list(f[0]) for f in group], [f[2] for f in group], 0.0, 0.45)).flatten()
        out += [group[i] for i in idx]
    # one object, two labels (car/truck/bus, or a bus split into "cars"): keep the larger box
    veh = [d for d in out if d[1] in ("car", "truck", "bus")]
    rest = [d for d in out if d[1] not in ("car", "truck", "bus")]
    veh.sort(key=lambda d: -d[0][2] * d[0][3])
    kept = []
    for d in veh:
        contained = any(iou(d[0], k[0]) > 0.4 or _inside(d[0], k[0]) > 0.7 for k in kept)
        if not contained:
            kept.append(d)
    return rest + kept


def _inside(a, b):
    """Share of box a that lies inside box b."""
    iw = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    ih = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    return iw * ih / max(1e-6, a[2] * a[3])


def fuse_riders(dets):
    """A person on a bicycle/motorcycle becomes one 'cyclist'/'motorcyclist' object."""
    people = [d for d in dets if d[1] == "person"]
    bikes = [d for d in dets if d[1] in ("bicycle", "motorcycle")]
    used, out = set(), [d for d in dets if d[1] not in ("person", "bicycle", "motorcycle")]
    for b in bikes:
        bx, by, bw, bh = b[0]
        rider = None
        for i, p in enumerate(people):
            if i in used:
                continue
            px, py, pw, ph = p[0]
            foot_x, foot_y = px + pw / 2, py + ph
            if bx - bw * .2 <= foot_x <= bx + bw * 1.2 and by - bh * .3 <= foot_y <= by + bh * 1.1:
                rider = i
                break
        if rider is not None:
            used.add(rider)
            px, py, pw, ph = people[rider][0]
            x1, y1 = min(bx, px), min(by, py)
            x2, y2 = max(bx + bw, px + pw), max(by + bh, py + ph)
            out.append(((x1, y1, x2 - x1, y2 - y1), "cyclist" if b[1] == "bicycle" else "motorcyclist", b[2]))
        else:
            out.append((b[0], "bicycle" if b[1] == "bicycle" else "motorcycle", b[2]))  # no rider seen
    out += [p for i, p in enumerate(people) if i not in used]
    return out


# --- tracking --------------------------------------------------------------------
GROUP = {"person": "p", "cyclist": "r", "motorcyclist": "r", "bicycle": "r", "motorcycle": "r",
         "car": "v", "truck": "v", "bus": "v"}


class Track:
    _next = 1

    def __init__(self, box, cls, t):
        self.id = Track._next
        Track._next += 1
        self.boxes, self.times, self.votes = [box], [t], Counter([cls])
        self.miss = 0

    @property
    def box(self):
        return self.boxes[-1]

    @property
    def cls(self):
        return self.votes.most_common(1)[0][0]

    def foot(self, i=-1):
        x, y, w, h = self.boxes[i]
        return x + w / 2, y + h

    def predict(self, t):
        """Box moved along its recent velocity to time t (constant-velocity guess)."""
        x, y, w, h = self.box
        if len(self.boxes) < 2 or t <= self.times[-1]:
            return self.box
        dt = self.times[-1] - self.times[-2]
        if dt <= 0:
            return self.box
        (ax, ay), (bx, by) = self.foot(-2), self.foot(-1)
        g = min(t - self.times[-1], 1.0) / dt
        return (x + (bx - ax) * g, y + (by - ay) * g, w, h)


class Tracker:
    def __init__(self, max_gap_s=2.0, min_hits=3):
        self.tracks, self.done, self.max_gap_s, self.min_hits = [], [], max_gap_s, min_hits

    def update(self, dets, t):
        unmatched = list(range(len(dets)))
        pairs = []
        for ti, tr in enumerate(self.tracks):
            for di, (box, cls, _) in enumerate(dets):
                if GROUP[cls] != GROUP[tr.cls]:
                    continue
                ar = (box[2] * box[3]) / max(1.0, tr.box[2] * tr.box[3])
                if not 0.4 <= ar <= 2.5:  # a taxi does not turn into a bus
                    continue
                pb = tr.predict(t)
                o = iou(pb, box)
                (cx, cy), (dx, dy) = (pb[0] + pb[2] / 2, pb[1] + pb[3]), (box[0] + box[2] / 2, box[1] + box[3])
                size = max(tr.box[2], tr.box[3], 1)
                dist = math.hypot(cx - dx, cy - dy) / size
                if o > 0.1 or dist < 0.8:
                    pairs.append((o - 0.25 * dist, ti, di))
        pairs.sort(reverse=True)
        mt, md = set(), set()
        for _, ti, di in pairs:
            if ti in mt or di in md:
                continue
            mt.add(ti)
            md.add(di)
            tr = self.tracks[ti]
            tr.boxes.append(dets[di][0])
            tr.times.append(t)
            tr.votes[dets[di][1]] += 1
            tr.miss = 0
        for di in unmatched:
            if di not in md:
                self.tracks.append(Track(dets[di][0], dets[di][1], t))
        alive = []
        for tr in self.tracks:
            if tr.times[-1] < t:
                tr.miss += 1
            (alive if t - tr.times[-1] <= self.max_gap_s else self.done).append(tr)
        self.tracks = alive

    def flush(self):
        self.done += self.tracks
        self.tracks = []

    def confirmed(self, tracks):
        return [t for t in tracks if len(t.boxes) >= self.min_hits]


# --- per-track facts ---------------------------------------------------------------
def describe(tr: Track, W, H):
    dur = tr.times[-1] - tr.times[0]
    hs = [b[3] for b in tr.boxes]
    bh = float(np.median(hs))
    (x0, y0), (x1, y1) = tr.foot(0), tr.foot(-1)
    disp = math.hypot(x1 - x0, y1 - y0)
    path = sum(math.hypot(tr.foot(i)[0] - tr.foot(i - 1)[0], tr.foot(i)[1] - tr.foot(i - 1)[1]) for i in range(1, len(tr.boxes)))
    speed = (path / max(bh, 1)) / dur if dur > 0 else 0.0  # body-heights (or vehicle heights) per second
    cls = tr.cls
    static = dur >= 4 and disp < 0.6 * max(bh, np.median([b[2] for b in tr.boxes]))
    if cls == "person" and not static and speed > 2.2:
        cls = "fast_rider"  # moving far faster than walking with no bike detected: likely e-scooter / skate / runner
    ang = math.degrees(math.atan2(y1 - y0, x1 - x0)) if disp > 0.5 * bh else None
    cross = {"h": 0, "v": 0, "h_dir": None, "v_dir": None}
    for i in range(1, len(tr.boxes)):
        (ax, ay), (bx, by) = tr.foot(i - 1), tr.foot(i)
        if (ay - H / 2) * (by - H / 2) < 0:
            cross["h"] += 1
            cross["h_dir"] = "down" if by > ay else "up"
        if (ax - W / 2) * (bx - W / 2) < 0:
            cross["v"] += 1
            cross["v_dir"] = "right" if bx > ax else "left"
    return {"id": tr.id, "cls": cls, "t0": round(tr.times[0], 2), "t1": round(tr.times[-1], 2), "dur": round(dur, 2),
            "static": bool(static), "speed": round(speed, 3), "angle": None if ang is None else round(ang),
            "cross": cross, "hits": len(tr.boxes), "foot0": [round(x0), round(y0)], "foot1": [round(x1), round(y1)]}


# --- run ---------------------------------------------------------------------------
def head_etag(url):
    try:
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.headers.get("ETag") or r.headers.get("Last-Modified")
    except Exception:
        return None


def run(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    model = ClassObjects(score=0.3)
    anon = Anonymizer(warmup_frames=0)
    tracker = Tracker(max_gap_s=2.0 if not a.clips else 1.5)
    occ = defaultdict(lambda: defaultdict(list))   # minute -> cls -> [count per frame]
    heat, snap, W, H = None, None, None, None
    observed, frames, t_start = 0.0, 0, time.time()
    seen_etags, clip_offset = set(), 0.0
    deadline = t_start + a.minutes * 60
    last_log = 0
    while time.time() < deadline:
        if a.clips:
            tag = head_etag(a.source)
            if tag in seen_etags:
                time.sleep(10)
                continue
            seen_etags.add(tag)
        cap = cv2.VideoCapture(a.source)
        if not cap.isOpened():
            time.sleep(5)
            continue
        fps = cap.get(cv2.CAP_PROP_FPS) or 25
        step = max(1, int(round(fps / a.fps)))
        i, clip_t0 = 0, clip_offset
        while time.time() < deadline:
            ok, fr = cap.read()
            if not ok:
                break
            i += 1
            if i % step:
                continue
            # clip time for files, wall time for live streams
            t = clip_t0 + i / fps if a.clips else time.time() - t_start
            h0, w0 = fr.shape[:2]
            k = max(1.0, DET_W / w0)
            img = cv2.resize(fr, (int(w0 * k), int(h0 * k)), interpolation=cv2.INTER_CUBIC) if k > 1 else fr
            H, W = img.shape[:2]
            dets = [d for d in detect(model, img)  # giant boxes are false (screens, tile edges)
                    if d[0][2] * d[0][3] < 0.35 * W * H and d[0][2] < 0.7 * W]
            dets = fuse_riders(dets)
            tracker.update(dets, t)
            if a.debug and frames % 6 == 0:  # track ids on the frame, to check counting by eye
                dbg = img.copy()
                for tr in tracker.tracks:
                    if tr.times[-1] == t:
                        x, y, bw, bh = map(int, tr.box)
                        cv2.rectangle(dbg, (x, y), (x + bw, y + bh), (0, 200, 255), 2)
                        cv2.putText(dbg, f"{tr.id}{tr.cls[0]}", (x, y - 4), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 2)
                Path(a.debug).mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(Path(a.debug) / f"f{frames:04d}.jpg"), cv2.resize(dbg, (dbg.shape[1] // 2, dbg.shape[0] // 2)))
            minute = int((time.time() - t_start) // 60)
            per = Counter(d[1] for d in dets)
            for c in ("person", "cyclist", "motorcyclist", "car", "bus", "truck", "bicycle", "motorcycle"):
                occ[minute][c].append(per.get(c, 0))
            if heat is None:
                heat = np.zeros((H // 8 + 1, W // 8 + 1), np.float32)
            for (x, y, w, h), c, _ in dets:
                if c == "person":
                    heat[min(H - 1, int(y + h)) // 8, min(W - 1, int(x + w / 2)) // 8] += 1
            frames += 1
            if frames % 25 == 1:  # keep an anonymized frame for the report
                snap, _ = anon.process(fr)
                for _ in range(3):
                    snap, _ = anon.process(fr)
            if time.time() - last_log > 30:
                last_log = time.time()
                print(f"{int(time.time() - t_start)}s frames {frames} tracks {len(tracker.done) + len(tracker.tracks)} now {dict(per)}", flush=True)
        cap.release()
        if a.clips:
            dur = i / fps
            observed += dur
            clip_offset += dur + 30  # gap so tracks never join across clips
            tracker.flush()
        else:
            observed = time.time() - t_start
            if time.time() < deadline:
                time.sleep(3)  # stream dropped; reconnect
    tracker.flush()
    tracks = [describe(t, W, H) for t in tracker.confirmed(tracker.done)]
    occupancy = {m: {c: round(float(np.mean(v)), 2) for c, v in cs.items()} for m, cs in sorted(occ.items())}
    result = {"name": a.name, "source": a.source, "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t_start)),
              "minutes_run": round((time.time() - t_start) / 60, 1), "seconds_observed": round(observed, 1),
              "frames": frames, "analysis_fps": a.fps, "frame_size": [W, H], "clips": a.clips,
              "occupancy_per_minute": occupancy, "tracks": tracks}
    (out / "result.json").write_text(json.dumps(result), encoding="utf-8")
    if snap is not None and heat is not None:
        base = cv2.resize(snap, (W, H))
        cv2.imwrite(str(out / "snapshot.jpg"), base)
        hm = cv2.GaussianBlur(cv2.resize(heat, (W, H)), (0, 0), W / 60)
        if hm.max() > 0:
            hm = (255 * hm / hm.max()).astype(np.uint8)
            col = cv2.applyColorMap(hm, cv2.COLORMAP_INFERNO)
            mask = (hm > 12)[..., None]
            cv2.imwrite(str(out / "heatmap.jpg"), np.where(mask, cv2.addWeighted(base, .45, col, .55, 0), base))
    print(f"done: {frames} frames, {len(tracks)} tracks, {observed:.0f}s observed -> {out}", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True)
    p.add_argument("--minutes", type=float, default=10)
    p.add_argument("--fps", type=float, default=3)
    p.add_argument("--name", default="camera")
    p.add_argument("--out", default="runs/camera")
    p.add_argument("--clips", action="store_true")
    p.add_argument("--debug", default="", help="folder for frames with track ids (public test cameras only)")
    run(p.parse_args())
