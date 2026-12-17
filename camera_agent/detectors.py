"""Neural detectors for the privacy pipeline — all from the official OpenCV model zoo
(github.com/opencv/opencv_zoo), run with OpenCV's own DNN module, CPU only.

  models/face_yunet.onnx        YuNet face detector 2023mar          MIT         232 KB
  models/objects_nanodet.onnx   NanoDet-Plus, 80 COCO classes        Apache-2.0  3.8 MB
  models/plate_lpd_yunet.onnx   YuNet licence-plate detector 2023mar Apache-2.0  4.1 MB
                                (trained on Chinese plates; vehicles' plate zone is blurred anyway)

Decoding follows the zoo's reference code (yunet.py, nanodet.py, lpd_yunet.py).
Every detector returns boxes as (x, y, w, h) in the coordinates of the frame given.
"""
from __future__ import annotations

from itertools import product
from pathlib import Path

import cv2
import numpy as np

MODELS = Path(__file__).resolve().parent / "models"
SHA256 = {
    "face_yunet.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "objects_nanodet.onnx": "4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186",
    "plate_lpd_yunet.onnx": "6d4978a7b6d25514d5e24811b82bfb511d166bdd8ca3b03aa63c1623d4d039c7",
}
PERSON, VEHICLES = 0, {1, 2, 3, 5, 7}  # COCO: person; bicycle, car, motorcycle, bus, truck


def verify_models() -> bool:
    """True when all three files are present and untampered. Raises if present but altered."""
    import hashlib
    present = [n for n in SHA256 if (MODELS / n).exists()]
    if not present:
        return False
    for n, h in SHA256.items():
        p = MODELS / n
        if not p.exists():
            raise RuntimeError(f"model {n} missing — refusing to run with a partial set")
        if hashlib.sha256(p.read_bytes()).hexdigest() != h:
            raise RuntimeError(f"model {n} does not match its checksum — refusing to run")
    return True


class Faces:
    def __init__(self, score=0.6):
        self.net = cv2.FaceDetectorYN.create(str(MODELS / "face_yunet.onnx"), "", (320, 320), score, 0.3, 5000)

    def __call__(self, img):
        h, w = img.shape[:2]
        self.net.setInputSize((w, h))
        _, faces = self.net.detect(img)
        return [] if faces is None else [tuple(int(v) for v in f[:4]) for f in faces]


class Objects:
    """NanoDet-Plus 416x416, letterboxed."""
    SIZE, STRIDES, REG_MAX = 416, (8, 16, 32, 64), 7

    def __init__(self, score=0.3, iou=0.6):
        self.net = cv2.dnn.readNet(str(MODELS / "objects_nanodet.onnx"))
        self.score, self.iou = score, iou
        self.mean = np.array([103.53, 116.28, 123.675], np.float32).reshape(1, 1, 3)
        self.std = np.array([57.375, 57.12, 58.395], np.float32).reshape(1, 1, 3)
        self.project = np.arange(self.REG_MAX + 1)
        self.anchors = []
        for s in self.STRIDES:
            n = self.SIZE // s
            xv, yv = np.meshgrid(np.arange(n) * s, np.arange(n) * s)
            self.anchors.append(np.column_stack((xv.flatten() + 0.5 * (s - 1), yv.flatten() + 0.5 * (s - 1))))

    def __call__(self, img):
        h, w = img.shape[:2]
        r = self.SIZE / max(h, w)
        nw, nh = int(round(w * r)), int(round(h * r))
        canvas = np.zeros((self.SIZE, self.SIZE, 3), np.uint8)
        top, left = (self.SIZE - nh) // 2, (self.SIZE - nw) // 2
        canvas[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh))
        blob = cv2.dnn.blobFromImage((canvas.astype(np.float32) - self.mean) / self.std)
        self.net.setInput(blob)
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
        cls_id, conf = scores.argmax(1), scores.max(1)
        keep = (conf >= self.score) & ((cls_id == PERSON) | np.isin(cls_id, list(VEHICLES)))
        boxes, cls_id, conf = boxes[keep], cls_id[keep], conf[keep]
        if not len(boxes):
            return [], []
        wh = boxes.copy()
        wh[:, 2:] -= wh[:, :2]
        idx = np.array(cv2.dnn.NMSBoxes(wh.tolist(), conf.tolist(), self.score, self.iou)).flatten()
        people, vehicles = [], []
        for i in idx:
            x1, y1, x2, y2 = boxes[i]
            box = (int((x1 - left) / r), int((y1 - top) / r), int((x2 - x1) / r), int((y2 - y1) / r))
            (people if cls_id[i] == PERSON else vehicles).append(box)
        return people, vehicles


def tiled(objects: "Objects", img, overlap=0.25):
    """NanoDet on 2x2 overlapping tiles: finds the small, far people a single
    416 px pass misses. About 4x the cost of one pass."""
    H, W = img.shape[:2]
    th, tw = int(H / 2 * (1 + overlap)), int(W / 2 * (1 + overlap))
    people, vehicles = [], []
    for ty in (0, H - th):
        for tx in (0, W - tw):
            p, v = objects(img[ty:ty + th, tx:tx + tw])
            people += [(x + tx, y + ty, w, h) for x, y, w, h in p]
            vehicles += [(x + tx, y + ty, w, h) for x, y, w, h in v]
    return people, vehicles


def merge(*lists, iou=0.5):
    """Union of box lists with duplicates (same object seen twice) removed."""
    boxes = [b for l in lists for b in l]
    if len(boxes) < 2:
        return boxes
    areas = [float(b[2] * b[3]) for b in boxes]  # keep the larger box of a duplicate pair
    idx = np.array(cv2.dnn.NMSBoxes([list(b) for b in boxes], areas, 0.0, iou)).flatten()
    return [boxes[i] for i in idx]


class Plates:
    """LPD-YuNet; boxes from the 4 corner points it predicts."""
    MIN_SIZES = [[10, 16, 24], [32, 48], [64, 96], [128, 192, 256]]
    STEPS = [8, 16, 32, 64]

    def __init__(self, score=0.6, size=(640, 480)):
        self.net = cv2.dnn.readNet(str(MODELS / "plate_lpd_yunet.onnx"))
        self.score, self.size = score, size
        w, h = size
        f2 = [int(int((h + 1) / 2) / 2), int(int((w + 1) / 2) / 2)]
        fms = []
        f = f2
        for _ in range(4):
            f = [int(f[0] / 2), int(f[1] / 2)]
            fms.append(f)
        pri = []
        for k, (fh, fw) in enumerate(fms):
            for i, j in product(range(fh), range(fw)):
                for m in self.MIN_SIZES[k]:
                    pri.append([(j + 0.5) * self.STEPS[k] / w, (i + 0.5) * self.STEPS[k] / h, m / w, m / h])
        self.priors = np.array(pri, np.float32)

    def __call__(self, img):
        h, w = img.shape[:2]
        sw, sh = self.size
        self.net.setInput(cv2.dnn.blobFromImage(cv2.resize(img, (sw, sh))))
        loc, conf, iou = self.net.forward(["loc", "conf", "iou"])
        sc = np.sqrt(conf[:, 1] * np.clip(iou[:, 0], 0, 1))
        keep = sc >= self.score
        if not keep.any():
            return []
        loc, pri, sc = loc[keep], self.priors[keep], sc[keep]
        pts = [(pri[:, :2] + loc[:, a:a + 2] * 0.1 * pri[:, 2:4]) * (sw, sh) for a in (4, 6, 10, 12)]
        pts = np.stack(pts, 1)  # (n, 4 corners, 2)
        x1, y1 = pts[:, :, 0].min(1), pts[:, :, 1].min(1)
        x2, y2 = pts[:, :, 0].max(1), pts[:, :, 1].max(1)
        wh = np.column_stack([x1, y1, x2 - x1, y2 - y1])
        idx = np.array(cv2.dnn.NMSBoxes(wh.tolist(), sc.tolist(), self.score, 0.3)).flatten()
        fx, fy = w / sw, h / sh
        return [(int(wh[i, 0] * fx), int(wh[i, 1] * fy), int(wh[i, 2] * fx), int(wh[i, 3] * fy)) for i in idx]
