r"""Keep every feed in feeds.json analysed nonstop: one live_analyst process per feed, restarted if it
dies or stops writing state. Also writes ../site/live/feeds/index.json for the site.

    .venv\Scripts\python run_live.py
"""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FEEDS = HERE.parent / "site" / "live" / "feeds"


def main():
    procs = {}
    while True:
        cfg = json.loads((HERE / "feeds.json").read_text(encoding="utf-8"))["feeds"]
        FEEDS.mkdir(parents=True, exist_ok=True)
        index = []
        for f in cfg:
            out = FEEDS / f["slug"]
            p = procs.get(f["slug"])
            st = out / "state.json"
            stale = st.exists() and time.time() - st.stat().st_mtime > 180
            if p is None or p.poll() is not None or stale:
                if p is not None and p.poll() is None:
                    p.kill()
                out.mkdir(parents=True, exist_ok=True)
                log = open(out / "analyst.log", "a", encoding="utf-8")
                cmd = [sys.executable, "-u", str(HERE / "live_analyst.py"), "--cam", f["cam"], "--name", f["name"],
                       "--out", str(out), "--fps", str(f.get("fps", 2))]
                procs[f["slug"]] = subprocess.Popen(cmd, cwd=HERE, stdout=log, stderr=subprocess.STDOUT)
                print(time.strftime("%H:%M:%S"), "started" if p is None else "restarted", f["slug"], flush=True)
            meta = {}
            if st.exists():
                try:
                    s = json.loads(st.read_text(encoding="utf-8"))
                    r = (s.get("rates") or {}).get("60m") or (s.get("rates") or {}).get("15m") or {}
                    meta = {"updated": s.get("updated"), "lat": s["cam"]["lat"], "lon": s["cam"]["lon"], "cam": s["cam"]["id"],
                            "ped_h": r.get("person"), "veh_h": r.get("veh"), "minutes": s.get("minutes_total")}
                except Exception:
                    pass
            index.append({"slug": f["slug"], "name": f["name"], **meta})
        (FEEDS / "index.tmp.json").write_text(json.dumps({"updated": time.time(), "feeds": index}), encoding="utf-8")
        (FEEDS / "index.tmp.json").replace(FEEDS / "index.json")
        time.sleep(30)


if __name__ == "__main__":
    main()
