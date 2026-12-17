"""Download the three privacy models from the official OpenCV model zoo and verify
their SHA-256 (the hashes are the zoo's own Git LFS pointers). About 8.2 MB.

    .venv\\Scripts\\python fetch_models.py
"""
import hashlib
import urllib.request

from detectors import MODELS, SHA256

ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
SRC = {
    "face_yunet.onnx": "face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "objects_nanodet.onnx": "object_detection_nanodet/object_detection_nanodet_2022nov.onnx",
    "plate_lpd_yunet.onnx": "license_plate_detection_yunet/license_plate_detection_lpd_yunet_2023mar.onnx",
}

MODELS.mkdir(exist_ok=True)
for name, path in SRC.items():
    dest = MODELS / name
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == SHA256[name]:
        print("ok      ", name)
        continue
    data = urllib.request.urlopen(ZOO + path, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != SHA256[name]:
        raise SystemExit(f"checksum mismatch for {name} — not saved")
    dest.write_bytes(data)
    print("fetched ", name, len(data), "bytes")
