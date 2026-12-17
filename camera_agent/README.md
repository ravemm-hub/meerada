# Meerada Camera Agent: prototype

A partner installs the agent on the machine that already sees their cameras.
It anonymizes every frame there, then pushes only the anonymized picture and
numbers out to the Meerada relay. Live World reads from the relay.

```
camera (RTSP/HLS/file, LAN) -> agent.py + anonymize.py (partner's machine)
                             -> signed HTTPS, outbound only -> relay.py -> Live World (site/live.html)
```

## Guarantees and their sources

| Guarantee | Where in the code |
|---|---|
| Raw frames never leave the agent process: not sent, not stored, not served | `agent.py`: the raw frame stays in memory only, and only `anonymize.process()` output is encoded |
| People veiled whole, faces and plates blurred, also when still | `anonymize.py`, layer 3 + `detectors.py`: NanoDet (people/vehicles, full + 2x2 tiles), YuNet (faces), LPD-YuNet (plates); every vehicle's lower half blurred too |
| Only verified models run | `detectors.verify_models()` checks SHA-256; a partial or altered set refuses to start. No models at all falls back to Haar |
| Anything that moves is pixelated, even if a detector misses it | `anonymize.py`, layer 2 (motion veil) |
| Partner privacy masks (filled solid) | `anonymize.py`, layer 1, `masks` per camera in the config |
| Fail closed | warm-up, any exception, or a slow frame produces a BLOCKED card |
| No audio | the agent never opens an audio track |
| No inbound port to the internet | the status page binds to 127.0.0.1 only. A test from the LAN address was refused |
| Video leaves only while someone watches | a 2 s signed heartbeat; full frames only when `viewers > 0`, otherwise one frame every `idle_interval` |
| Partner kill switch | Pause on the status page. A "paused" card is sent, then nothing |
| Only the device can publish | HMAC-SHA256 over path, timestamp and body hash; 30 s window; timestamps per path never go backwards |

## Run locally

```
python -m venv .venv && .venv\Scripts\pip install "opencv-python<5" numpy
.venv\Scripts\python fetch_models.py                     # 3 models from the OpenCV zoo, ~8.2 MB, sha256-checked
.venv\Scripts\python relay.py add-device demo-tlv-01      # prints the key -> config.json
.venv\Scripts\python relay.py serve 8770
.venv\Scripts\python agent.py config.json                 # status page http://127.0.0.1:8771
```

`config.example.json` uses three public cameras as stand-ins for partner cameras:
Trafalgar Square and Piccadilly Circus (TfL clips) and I-105 in Los Angeles
(Caltrans live). Live World (`site/live.html`) shows the relay's cameras as
"Partner cameras".

Pinned to OpenCV 4.x because 5.x no longer bundles the Haar detectors.

## Models (OpenCV zoo, CPU, OpenCV DNN, no extra runtime)

| File | Model | License | Size |
|---|---|---|---|
| `face_yunet.onnx` | YuNet face 2023mar | MIT | 232 KB |
| `objects_nanodet.onnx` | NanoDet-Plus 416, COCO (person, bicycle, car, motorcycle, bus, truck used) | Apache-2.0 | 3.8 MB |
| `plate_lpd_yunet.onnx` | LPD-YuNet 2023mar (trained on Chinese plates) | Apache-2.0 | 4.1 MB |

Measured 17.12.2026 on the three demo cameras, compared with Haar:
- **Piccadilly:** 0 detected → 8 people and 3 vehicles.
- **Trafalgar:** 16 vehicles and 3–6 people.
- **Time:** about 0.45 s per frame for a single camera with a tiled scan; 0.4–0.9 s with three cameras sharing the CPU, so in practice about 1–2 fps per camera. Fail closed if a frame is over 2.5 s.

## Known limits, to fix before a real partner

- People only a few pixels tall (far away, low-res cameras) are still missed by
  NanoDet. The motion veil covers them while they move. At that size a face is not
  identifiable, but a pilot needs a written threshold (for example "a face under 12 px is fine").
- Plates: LPD-YuNet was trained on Chinese plates. What protects Israeli, EU and US plates is
  the vehicle-lower-half blur, not the plate detector. A local plate model is still worth adding.
- False positives (a "face" on a road at night) cause over-blurring. That is safe, but it hurts the picture.
- About 1–2 fps per camera on a CPU with three cameras. A partner with many cameras needs a
  GPU or NPU box (Jetson, Coral) or a lighter tiling schedule.
- Over-blurring when a clip restarts or the light changes (the whole frame reads as motion).
  This errs on the privacy side, but it hurts the picture.
- The relay holds everything in memory. Device keys sit in plain text in `relay_data/devices.json`
  (prototype). Production needs a secrets store, TLS, per-device rotation and revocation.
- HTTP JPEG uplink at up to 4 fps. For real video: WebRTC or SRT to a media relay
  (LiveKit or Cloudflare Calls), with the same anonymize step before encoding.
- No installer, no auto-update, no ONVIF discovery, no mask editor in the UI yet.
