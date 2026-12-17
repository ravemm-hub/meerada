"""Location context for a camera: address, what is around it, area highlights, local time and weather.

Only the camera's own public coordinates are sent (to OpenStreetMap Nominatim/Overpass,
Wikipedia and Open-Meteo). Results are cached in <out>/context.json.
"""
from __future__ import annotations

import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "MeeradaLiveWorld/0.1 (camera context)"


def _get(url, data=None, timeout=40):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _dist(lat1, lon1, lat2, lon2):
    k = math.cos(math.radians(lat1))
    return math.hypot((lat2 - lat1) * 111_320, (lon2 - lon1) * 111_320 * k)


SHOP_KEYS = ("shop", "amenity", "office", "leisure", "tourism", "craft", "healthcare")
SKIP_AMENITY = {"parking_space", "bench", "waste_basket", "bicycle_parking", "post_box", "vending_machine",
                "parking_entrance", "telephone", "recycling", "drinking_water", "charging_station", "atm", "toilets"}


def address(lat, lon):
    d = _get("https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        {"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18, "addressdetails": 1}))
    a = d.get("address", {})
    street = a.get("road") or a.get("pedestrian") or a.get("highway") or ""
    city = a.get("city") or a.get("town") or a.get("village") or a.get("county") or ""
    return {"display": d.get("display_name", ""), "street": street, "house": a.get("house_number", ""),
            "suburb": a.get("suburb") or a.get("neighbourhood") or "", "city": city,
            "state": a.get("state", ""), "country": a.get("country", ""), "cc": a.get("country_code", "")}


def around(lat, lon, near_m=200, far_m=1200):
    q = f"""[out:json][timeout:40];
(
  nwr(around:{near_m},{lat},{lon})[name][~"^(shop|amenity|office|leisure|tourism|craft|healthcare)$"~"."];
  nwr(around:{near_m},{lat},{lon})[building][name];
  nwr(around:{far_m},{lat},{lon})[name][~"^(tourism|historic)$"~"."];
  nwr(around:{far_m},{lat},{lon})[name][amenity~"^(university|college|hospital|stadium|theatre|cinema|marketplace|bus_station|townhall|arts_centre)$"];
  nwr(around:{far_m},{lat},{lon})[name][shop=mall];
  nwr(around:{far_m},{lat},{lon})[name][railway=station];
  nwr(around:{far_m},{lat},{lon})[name][leisure~"^(park|stadium)$"];
);
out center tags 400;"""
    d = None
    for host in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            d = _get(host, data=urllib.parse.urlencode({"data": q}).encode(), timeout=60)
            break
        except Exception:
            continue
    near, far, seen = [], [], set()
    for e in (d or {}).get("elements", []):
        t = e.get("tags", {})
        la, lo = e.get("lat") or e.get("center", {}).get("lat"), e.get("lon") or e.get("center", {}).get("lon")
        if la is None or not t.get("name"):
            continue
        kind = next((f"{k}:{t[k]}" for k in SHOP_KEYS + ("historic", "railway", "building") if k in t), "place")
        if t.get("amenity") in SKIP_AMENITY:
            continue
        key = (t["name"], kind)
        if key in seen:
            continue
        seen.add(key)
        item = {"name": t["name"], "name_he": t.get("name:he", ""), "kind": kind, "m": round(_dist(lat, lon, la, lo)),
                "lat": la, "lon": lo}
        is_far = kind.split(":")[0] in ("tourism", "historic", "railway") or t.get("shop") == "mall" or \
            t.get("leisure") in ("park", "stadium") or t.get("amenity") in (
                "university", "college", "hospital", "stadium", "theatre", "cinema", "marketplace", "bus_station", "townhall", "arts_centre")
        (far if is_far and item["m"] > 60 else near).append(item)
    near.sort(key=lambda x: x["m"])
    far.sort(key=lambda x: x["m"])
    return near[:40], far[:25]


def wiki(lat, lon, lang="en"):
    try:
        d = _get(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}", "gsradius": 1500, "gslimit": 12, "format": "json"}))
        return [{"title": p["title"], "m": round(p["dist"]),
                 "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(p["title"].replace(" ", "_"))}
                for p in d.get("query", {}).get("geosearch", [])]
    except Exception:
        return []


def weather(lat, lon):
    try:
        d = _get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
            {"latitude": lat, "longitude": lon, "timezone": "auto",
             "current": "temperature_2m,precipitation,weather_code,is_day,wind_speed_10m"}))
        c = d.get("current", {})
        return {"tz": d.get("timezone"), "utc_offset_s": d.get("utc_offset_seconds", 0), "temp_c": c.get("temperature_2m"),
                "precip_mm": c.get("precipitation"), "code": c.get("weather_code"), "is_day": c.get("is_day"),
                "wind_kmh": c.get("wind_speed_10m"), "at": c.get("time")}
    except Exception:
        return {}


def build(lat, lon, out: Path, refresh_h=24):
    f = out / "context.json"
    if f.exists():
        old = json.loads(f.read_text(encoding="utf-8"))
        if time.time() - old.get("built", 0) < refresh_h * 3600:
            old["weather"] = weather(lat, lon) or old.get("weather", {})
            f.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            return old
    ctx = {"built": time.time(), "lat": lat, "lon": lon}
    try:
        ctx["address"] = address(lat, lon)
    except Exception as e:
        ctx["address"] = {"display": "", "error": str(e)}
    time.sleep(1.1)  # Nominatim: at most one request per second
    ctx["near"], ctx["highlights"] = around(lat, lon)
    ctx["wiki"] = wiki(lat, lon, "en")
    ctx["wiki_he"] = wiki(lat, lon, "he")
    ctx["weather"] = weather(lat, lon)
    f.write_text(json.dumps(ctx, ensure_ascii=False), encoding="utf-8")
    return ctx


if __name__ == "__main__":
    import sys
    c = build(float(sys.argv[1]), float(sys.argv[2]), Path(sys.argv[3]), refresh_h=0)
    print(json.dumps({k: (v if k != "near" else v[:8]) for k, v in c.items()}, ensure_ascii=False, indent=1)[:3000])
