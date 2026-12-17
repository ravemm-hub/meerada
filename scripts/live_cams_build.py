"""Meerada Live World: build one index of public live cameras.

Pulls open government camera feeds (no key needed) and, when keys are set,
Windy Webcams and YouTube Live. Writes site/live/cameras.json, which
site/live.html reads.

Only official, public, documented sources. No unsecured private cameras and
no scraping of sites that do not publish their feeds.

Usage:
    python scripts/live_cams_build.py
    set WINDY_API_KEY=...   (optional, https://api.windy.com/keys)
    set YOUTUBE_API_KEY=... (optional, Google Cloud, YouTube Data API v3)

Row format, compact: [id, name, lat, lon, source, kind, url, thumb]
kind: hls (live video) | img (still, refreshed) | mp4 (short recent clip)
      | yt (YouTube live embed) | frame (player page in an iframe)
"""
from __future__ import annotations

import concurrent.futures as cf
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "site" / "live" / "cameras.json"
UA = "MeeradaLiveWorld/0.1 (camera index)"


def get(url: str, headers: dict | None = None, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data


def jget(url: str, headers: dict | None = None):
    return json.loads(get(url, headers))


def ok_coord(lat, lon) -> bool:
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return -90 <= lat <= 90 and -180 <= lon <= 180 and not (lat == 0 and lon == 0)


def row(id_, name, lat, lon, src, kind, url, thumb=""):
    return [str(id_), (name or "").strip()[:120], round(float(lat), 5), round(float(lon), 5), src, kind, url, thumb]


# --- sources -----------------------------------------------------------------

def caltrans():
    """California DOT: about 3,000 cameras, many with live HLS video."""
    rows = []

    def one(d):
        try:
            data = jget(f"https://cwwp2.dot.ca.gov/data/d{d}/cctv/cctvStatusD{d:02d}.json")
        except Exception as e:  # a district can be down
            print(f"  caltrans d{d}: {e}", file=sys.stderr)
            return []
        out = []
        for it in data.get("data", []):
            c = it.get("cctv", {})
            if c.get("inService") != "true":
                continue
            loc, img = c.get("location", {}), c.get("imageData", {})
            lat, lon = loc.get("latitude"), loc.get("longitude")
            if not ok_coord(lat, lon):
                continue
            still = (img.get("static") or {}).get("currentImageURL", "")
            hls = img.get("streamingVideoURL", "")
            name = f"{loc.get('locationName', '')} · {loc.get('nearbyPlace', '')}"
            cid = f"ca{d}-{c.get('index')}"
            if hls:
                out.append(row(cid, name, lat, lon, "caltrans", "hls", hls, still))
            elif still:
                out.append(row(cid, name, lat, lon, "caltrans", "img", still, still))
        return out

    with cf.ThreadPoolExecutor(6) as ex:
        for part in ex.map(one, range(1, 13)):
            rows += part

    # Many listed streams are dead (404). Keep a camera as live video only if
    # its playlist answers now; otherwise show its refreshed still.
    def alive(r):
        try:
            return b"#EXTM3U" in get(r[6], timeout=15)[:200]
        except Exception:
            return False

    hls_rows = [r for r in rows if r[5] == "hls"]
    with cf.ThreadPoolExecutor(32) as ex:
        for r, ok in zip(hls_rows, ex.map(alive, hls_rows)):
            if not ok:
                r[5], r[6] = ("img", r[7]) if r[7] else ("dead", "")
    rows = [r for r in rows if r[5] != "dead"]
    print(f"  caltrans live video {sum(r[5] == 'hls' for r in rows)} of {len(hls_rows)} listed", file=sys.stderr)
    return rows


def tfl():
    """Transport for London JamCams: about 900, short clips refreshed every few minutes."""
    rows = []
    for p in jget("https://api.tfl.gov.uk/Place/Type/JamCam"):
        props = {a["key"]: a["value"] for a in p.get("additionalProperties", [])}
        if props.get("available") != "true" or not ok_coord(p.get("lat"), p.get("lon")):
            continue
        vid, img = props.get("videoUrl", ""), props.get("imageUrl", "")
        kind, url = ("mp4", vid) if vid else ("img", img)
        rows.append(row(p["id"], p.get("commonName"), p["lat"], p["lon"], "tfl", kind, url, img))
    return rows


def singapore():
    """Singapore LTA traffic images."""
    rows = []
    for c in jget("https://api.data.gov.sg/v1/transport/traffic-images")["items"][0]["cameras"]:
        loc = c["location"]
        rows.append(row(f"sg{c['camera_id']}", f"Singapore camera {c['camera_id']}", loc["latitude"],
                        loc["longitude"], "sg-lta", "img", c["image"], c["image"]))
    return rows


def hongkong():
    """Hong Kong Transport Department snapshots."""
    rows = []
    root = ET.fromstring(get("https://static.data.gov.hk/td/traffic-snapshot-images/code/Traffic_Camera_Locations_En.xml"))
    for im in root.iter("image"):
        f = {ch.tag: (ch.text or "") for ch in im}
        if ok_coord(f.get("latitude"), f.get("longitude")) and f.get("url"):
            rows.append(row(f"hk{f.get('key')}", f.get("description"), f["latitude"], f["longitude"], "hk-td", "img", f["url"], f["url"]))
    return rows


def newzealand():
    """NZ Transport Agency traffic cameras."""
    rows = []
    root = ET.fromstring(get("https://trafficnz.info/service/traffic/rest/4/cameras/all"))
    for cam in root.iter("camera"):
        f = {ch.tag: (ch.text or "") for ch in cam}
        if f.get("offline") == "true" or not ok_coord(f.get("latitude"), f.get("longitude")):
            continue
        url = "https://trafficnz.info" + f.get("imageUrl", "")
        rows.append(row(f"nz{f.get('id')}", f"{f.get('name', '')} · {f.get('description', '')}", f["latitude"],
                        f["longitude"], "nzta", "img", url, "https://trafficnz.info" + f.get("thumbUrl", "")))
    return rows


def drivebc():
    """British Columbia DriveBC webcams."""
    rows = []
    for c in jget("https://www.drivebc.ca/api/webcams/"):
        if not c.get("is_on") or not c.get("should_appear"):
            continue
        lon, lat = c["location"]["coordinates"][:2]
        if not ok_coord(lat, lon):
            continue
        url = f"https://www.drivebc.ca/images/{c['id']}.jpg"
        rows.append(row(f"bc{c['id']}", c.get("caption") or c.get("name"), lat, lon, "drivebc", "img", url, url))
    return rows


def finland():
    """Finland Digitraffic road weather cameras (one view per station)."""
    rows = []
    for f in jget("https://tie.digitraffic.fi/api/weathercam/v1/stations")["features"]:
        p = f["properties"]
        presets = [x["id"] for x in p.get("presets", []) if x.get("inCollection")]
        if not presets or p.get("collectionStatus") != "GATHERING":
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        url = f"https://weathercam.digitraffic.fi/{presets[0]}.jpg"
        rows.append(row(f"fi{p['id']}", p.get("name", "").replace("_", " "), lat, lon, "digitraffic", "img", url, url))
    return rows


def iceland():
    """Icelandic Road Administration (Vegagerdin) webcams."""
    rows = []
    for c in jget("https://gagnaveita.vegagerdin.is/api/vefmyndavelar2014_1"):
        lat, lon = c.get("Breidd"), c.get("Lengd")
        if ok_coord(lat, lon) and c.get("Slod"):
            rows.append(row(f"is{c['Maelist_nr']}-{len(rows)}", c.get("Skyring") or c.get("Myndavel"), lat, lon,
                            "vegagerdin", "img", c["Slod"], c["Slod"]))
    return rows


def windy():
    """Windy Webcams (tens of thousands worldwide). Needs WINDY_API_KEY."""
    key = os.environ.get("WINDY_API_KEY")
    if not key:
        return None
    rows, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"limit": 50, "offset": offset, "include": "location,images,player"})
        try:
            data = jget(f"https://api.windy.com/webcams/api/v3/webcams?{q}", {"x-windy-api-key": key})
        except Exception as e:  # the free tier caps the offset
            print(f"  windy stopped at offset {offset}: {e}", file=sys.stderr)
            break
        cams = data.get("webcams", [])
        if not cams:
            break
        for c in cams:
            loc = c.get("location") or {}
            if not ok_coord(loc.get("latitude"), loc.get("longitude")):
                continue
            player = (c.get("player") or {})
            url = player.get("live") or player.get("day") or ""
            thumb = ((c.get("images") or {}).get("current") or {}).get("preview", "")
            if url:
                rows.append(row(f"w{c['webcamId']}", c.get("title"), loc["latitude"], loc["longitude"], "windy", "frame", url, thumb))
        offset += 50
        time.sleep(0.2)
    return rows


CITIES = [  # YouTube live search anchors: (name, lat, lon)
    ("New York", 40.7128, -74.0060), ("Los Angeles", 34.05, -118.24), ("Miami", 25.76, -80.19),
    ("Las Vegas", 36.17, -115.14), ("Chicago", 41.88, -87.63), ("Honolulu", 21.31, -157.86),
    ("Toronto", 43.65, -79.38), ("Mexico City", 19.43, -99.13), ("Rio de Janeiro", -22.91, -43.17),
    ("Buenos Aires", -34.60, -58.38), ("London", 51.51, -0.13), ("Paris", 48.86, 2.35),
    ("Amsterdam", 52.37, 4.90), ("Berlin", 52.52, 13.40), ("Prague", 50.08, 14.44),
    ("Vienna", 48.21, 16.37), ("Rome", 41.90, 12.50), ("Venice", 45.44, 12.33),
    ("Barcelona", 41.39, 2.17), ("Madrid", 40.42, -3.70), ("Lisbon", 38.72, -9.14),
    ("Zurich", 47.37, 8.54), ("Athens", 37.98, 23.73), ("Istanbul", 41.01, 28.98),
    ("Tel Aviv", 32.08, 34.78), ("Jerusalem", 31.78, 35.22), ("Dubai", 25.20, 55.27),
    ("Cairo", 30.04, 31.24), ("Cape Town", -33.92, 18.42), ("Nairobi", -1.29, 36.82),
    ("Mumbai", 19.08, 72.88), ("Bangkok", 13.76, 100.50), ("Singapore", 1.35, 103.82),
    ("Hong Kong", 22.32, 114.17), ("Tokyo", 35.68, 139.69), ("Osaka", 34.69, 135.50),
    ("Seoul", 37.57, 126.98), ("Taipei", 25.03, 121.57), ("Sydney", -33.87, 151.21),
    ("Bali", -8.65, 115.22), ("Reykjavik", 64.15, -21.94), ("Oslo", 59.91, 10.75),
]


def youtube():
    """YouTube live streams near major cities. Needs YOUTUBE_API_KEY (about 4,500 quota units)."""
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return None
    seen, rows = set(), []
    for name, lat, lon in CITIES:
        q = urllib.parse.urlencode({
            "part": "snippet", "type": "video", "eventType": "live", "q": "live cam",
            "location": f"{lat},{lon}", "locationRadius": "60km", "maxResults": 25, "key": key})
        try:
            items = jget(f"https://www.googleapis.com/youtube/v3/search?{q}").get("items", [])
        except Exception as e:
            print(f"  youtube {name}: {e}", file=sys.stderr)
            continue
        ids = [it["id"]["videoId"] for it in items if it["id"]["videoId"] not in seen]
        if not ids:
            continue
        q2 = urllib.parse.urlencode({"part": "snippet,recordingDetails", "id": ",".join(ids), "key": key})
        for v in jget(f"https://www.googleapis.com/youtube/v3/videos?{q2}").get("items", []):
            seen.add(v["id"])
            loc = (v.get("recordingDetails") or {}).get("location") or {}
            vlat, vlon = loc.get("latitude", lat), loc.get("longitude", lon)
            thumb = ((v["snippet"].get("thumbnails") or {}).get("medium") or {}).get("url", "")
            rows.append(row(f"yt{v['id']}", v["snippet"]["title"], vlat, vlon, "youtube", "yt", v["id"], thumb))
    return rows


SOURCES = {
    "caltrans": ("California DOT", "US · California", caltrans),
    "tfl": ("Transport for London", "UK · London", tfl),
    "drivebc": ("DriveBC", "Canada · British Columbia", drivebc),
    "digitraffic": ("Digitraffic", "Finland", finland),
    "vegagerdin": ("Vegagerdin", "Iceland", iceland),
    "hk-td": ("Transport Department", "Hong Kong", hongkong),
    "nzta": ("NZ Transport Agency", "New Zealand", newzealand),
    "sg-lta": ("LTA", "Singapore", singapore),
    "windy": ("Windy Webcams", "Worldwide (key needed)", windy),
    "youtube": ("YouTube Live", "Worldwide (key needed)", youtube),
}


def main():
    cams, meta = [], []
    with cf.ThreadPoolExecutor(len(SOURCES)) as ex:
        futs = {k: ex.submit(fn) for k, (_, _, fn) in SOURCES.items()}
        for k, (label, region, _) in SOURCES.items():
            try:
                got = futs[k].result()
                status = "needs key" if got is None else "ok"
                got = got or []
            except Exception as e:
                print(f"{k}: FAILED {e}", file=sys.stderr)
                got, status = [], "failed"
            print(f"{k:12} {status:9} {len(got):6}")
            meta.append({"id": k, "label": label, "region": region, "status": status, "count": len(got)})
            cams += got
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "sources": meta,
                               "cams": cams}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"total {len(cams)} cameras -> {OUT}")


if __name__ == "__main__":
    main()
