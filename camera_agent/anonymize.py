"""Privacy pipeline of the Meerada Camera Agent.

Runs on the partner's machine. A raw frame goes in; only an anonymized frame
and numbers come out. Raw frames are never stored, sent or served.

Layers, applied in this order:
  1. Privacy masks   partner-drawn polygons, filled solid (a till, a neighbour's window).
  2. Motion veil     everything that moves (people, cars and so their plates) is
                     pixelated, whatever any detector says. A detector can miss a
                     face; a moving person is still veiled.
  3. Detectors       also when standing still or parked. With the models in models/
                     (detectors.py, OpenCV zoo, checksummed): every person is veiled
                     whole (NanoDet), faces blurred (YuNet), every vehicle's lower half
                     and every detected plate blurred (LPD-YuNet). Without them:
                     Haar cascades bundled with OpenCV (weaker; fallback only).
  4. Downscale       the output is capped at 960 px wide.

Fail closed: during warm-up (the motion model has not learned the scene yet),
on any exception, or when a frame takes too long, the output is a BLOCKED
card, never the raw frame.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
import cv2
import numpy as np

import detectors

OUT_MAX_W = 960
DET_MIN_W = 1280  # small camera frames are upscaled for the detectors (small faces, far people)
TILE_EVERY = 3    # a tiled people/vehicle scan every Nth frame; its boxes are held for N frames


@dataclass
class Stats:
    moving: int = 0          # moving blobs (people and vehicles, not told apart)
    motion: float = 0.0      # share of the frame that moves, 0..1
    faces: int = 0
    plates: int = 0
    people: int | None = None    # only with the neural models
    vehicles: int | None = None  # only with the neural models
    detector: str = ""
    blocked: str = ""        # reason when the frame was withheld
    ms: int = 0              # processing time

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass
class Anonymizer:
    masks: list = field(default_factory=list)   # [[[x,y],...] in 0..1 fractions], per camera
    warmup_frames: int = 12
    deadline_ms: int = 2500
    work_w: int = 960

    def __post_init__(self):
        self.neural = detectors.verify_models()  # raises on a partial or altered set
        if self.neural:
            self.faces, self.objects, self.plates_nn = detectors.Faces(), detectors.Objects(), detectors.Plates()
            self.sticky = ([], [])  # people, vehicles from the last tiled scan
        else:
            d = cv2.data.haarcascades
            self.face_f = cv2.CascadeClassifier(d + "haarcascade_frontalface_default.xml")
            self.face_p = cv2.CascadeClassifier(d + "haarcascade_profileface.xml")
            self.plate = cv2.CascadeClassifier(d + "haarcascade_russian_plate_number.xml")
            if self.face_f.empty() or self.face_p.empty() or self.plate.empty():
                raise RuntimeError("privacy detectors failed to load — refusing to run")
        self.bg = cv2.createBackgroundSubtractorMOG2(history=600, varThreshold=24, detectShadows=False)
        self.seen = 0

    # --- public ---------------------------------------------------------------
    def process(self, frame: np.ndarray) -> tuple[np.ndarray, Stats]:
        t0 = time.perf_counter()
        st = Stats()
        try:
            out = self._process(frame, st)
            st.ms = int((time.perf_counter() - t0) * 1000)
            if self.seen <= self.warmup_frames:
                return blocked_card("warming up", out.shape), self._blocked(st, "warming up")
            if st.ms > self.deadline_ms:
                return blocked_card("too slow", out.shape), self._blocked(st, "too slow")
            return out, st
        except Exception as e:  # fail closed
            st.ms = int((time.perf_counter() - t0) * 1000)
            return blocked_card("privacy check failed", (540, 960, 3)), self._blocked(st, f"error: {type(e).__name__}")

    # --- internals ------------------------------------------------------------
    @staticmethod
    def _blocked(st: Stats, why: str) -> Stats:
        st.blocked = why
        return st

    def _process(self, frame: np.ndarray, st: Stats) -> np.ndarray:
        if frame is None or frame.size == 0:
            raise ValueError("empty frame")
        h, w = frame.shape[:2]
        if w > self.work_w:
            frame = cv2.resize(frame, (self.work_w, int(h * self.work_w / w)), interpolation=cv2.INTER_AREA)
            h, w = frame.shape[:2]
        img = frame.copy()
        self.seen += 1

        # 1. privacy masks
        for poly in self.masks:
            pts = np.array([[int(x * w), int(y * h)] for x, y in poly], np.int32)
            cv2.fillPoly(img, [pts], (24, 28, 36))

        # 2. motion veil — on the raw frame, so masks do not hide motion from it
        fg = self.bg.apply(frame, learningRate=-1)
        fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        fg = cv2.dilate(fg, np.ones((9, 9), np.uint8), iterations=3)
        st.motion = round(float(np.count_nonzero(fg)) / fg.size, 4)
        min_area = max(60, (w * h) // 4000)
        cnts, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            if cv2.contourArea(c) < min_area:
                continue
            st.moving += 1
            x, y, bw, bh = cv2.boundingRect(c)
            pad = int(0.15 * max(bw, bh))
            pixelate(img, x - pad, y - pad, bw + 2 * pad, bh + 2 * pad)

        # 3. detectors
        st.detector = "neural" if self.neural else "haar"
        if self.neural:
            self._neural(frame, img, st)
        else:
            self._haar(frame, img, st, w)

        # 4. downscale
        if w > OUT_MAX_W:
            img = cv2.resize(img, (OUT_MAX_W, int(h * OUT_MAX_W / w)), interpolation=cv2.INTER_AREA)
        return img

    def _neural(self, frame, img, st: Stats):
        h, w = frame.shape[:2]
        k = max(1.0, DET_MIN_W / w)
        det = cv2.resize(frame, (int(w * k), int(h * k)), interpolation=cv2.INTER_CUBIC) if k > 1 else frame
        sc = lambda b: (b[0] / k, b[1] / k, b[2] / k, b[3] / k)
        people, vehicles = self.objects(det)
        if self.seen % TILE_EVERY == 1:
            self.sticky = detectors.tiled(self.objects, det)
        people = detectors.merge(people, self.sticky[0])
        vehicles = detectors.merge(vehicles, self.sticky[1])
        faces = self.faces(det)
        plates = self.plates_nn(det)
        st.people, st.vehicles, st.faces, st.plates = len(people), len(vehicles), len(faces), len(plates)
        for b in map(sc, people):  # the whole person, with a margin
            x, y, bw, bh = b
            pixelate(img, x - bw * .1, y - bh * .05, bw * 1.2, bh * 1.1, cell=10)
        for b in map(sc, vehicles):  # plates sit in the lower half, front or back
            x, y, bw, bh = b
            blur(img, x, y + bh * .45, bw, bh * .55)
        for b in map(sc, faces):
            x, y, fw, fh = b
            blur(img, x - fw / 3, y - fh / 3, fw * 5 / 3, fh * 5 / 3)
        for b in map(sc, plates):
            x, y, pw, ph = b
            blur(img, x - pw / 4, y - ph / 2, pw * 3 / 2, ph * 2)

    def _haar(self, frame, img, st: Stats, w):
        gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        min_face = max(14, w // 80)
        faces = list(self.face_f.detectMultiScale(gray, 1.1, 4, minSize=(min_face, min_face)))
        faces += list(self.face_p.detectMultiScale(gray, 1.1, 4, minSize=(min_face, min_face)))
        st.faces = len(faces)
        for (x, y, fw, fh) in faces:
            blur(img, x - fw // 3, y - fh // 3, fw * 5 // 3, fh * 5 // 3)
        plates = self.plate.detectMultiScale(gray, 1.1, 3, minSize=(max(20, w // 60), max(8, w // 160)))
        st.plates = len(plates)
        for (x, y, pw, ph) in plates:
            blur(img, x - pw // 4, y - ph // 2, pw * 3 // 2, ph * 2)


def _clip(img, x, y, w, h):
    H, W = img.shape[:2]
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(W, int(x + w)), min(H, int(y + h))
    return x0, y0, x1, y1


def pixelate(img, x, y, w, h, cell=12):
    x0, y0, x1, y1 = _clip(img, x, y, w, h)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    roi = img[y0:y1, x0:x1]
    small = cv2.resize(roi, (max(1, (x1 - x0) // cell), max(1, (y1 - y0) // cell)), interpolation=cv2.INTER_LINEAR)
    img[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)


def blur(img, x, y, w, h):
    x0, y0, x1, y1 = _clip(img, x, y, w, h)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    k = max(15, ((max(x1 - x0, y1 - y0) // 2) | 1))
    img[y0:y1, x0:x1] = cv2.GaussianBlur(img[y0:y1, x0:x1], (k, k), 0)


def blocked_card(reason: str, shape=(540, 960, 3)) -> np.ndarray:
    h, w = shape[:2]
    if w > OUT_MAX_W:
        h, w = int(h * OUT_MAX_W / w), OUT_MAX_W
    card = np.full((h, w, 3), (22, 16, 9), np.uint8)
    cv2.putText(card, "BLOCKED BY PRIVACY GUARD", (int(w * .08), h // 2 - 10), cv2.FONT_HERSHEY_SIMPLEX, w / 900, (191, 212, 45), 2, cv2.LINE_AA)
    cv2.putText(card, reason, (int(w * .08), h // 2 + 30), cv2.FONT_HERSHEY_SIMPLEX, w / 1400, (171, 150, 139), 1, cv2.LINE_AA)
    return card
