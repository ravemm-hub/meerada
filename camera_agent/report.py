"""Business report from an analytics run: runs/<name>/result.json -> runs/<name>/report.html
(English + Hebrew, dark, self-contained except the two images next to it).

    .venv\\Scripts\\python report.py runs\\<name> "Place name"
"""
from __future__ import annotations

import html
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path

# Fixed categorical order (validated: dataviz reference palette, dark steps, surface #111827)
CLASSES = [
    ("person", "#338ced", "Pedestrians", "הולכי רגל"),
    ("car", "#e76624", "Cars", "מכוניות"),
    ("bus", "#00a888", "Buses", "אוטובוסים"),
    ("truck", "#d28e05", "Trucks & vans", "משאיות וטנדרים"),
    ("motorcyclist", "#e24d8b", "Motorcyclists", "רוכבי אופנוע"),
    ("cyclist", "#0aac23", "Cyclists", "רוכבי אופניים"),
    ("fast_rider", "#9887ef", "Fast riders, no bike seen (likely e-scooters)", "רוכבים מהירים בלי אופניים (כנראה קורקינטים)"),
]
COLOR = {c: col for c, col, _, _ in CLASSES}
VEHICLES = {"car", "bus", "truck"}
TWO_WHEEL = {"motorcyclist", "cyclist", "fast_rider"}


def esc(s):
    return html.escape(str(s))


def analyse(r):
    tr = r["tracks"]
    obs_h = max(r["seconds_observed"], 1) / 3600
    moving = [t for t in tr if not t["static"]]
    static = [t for t in tr if t["static"]]
    cnt = Counter(t["cls"] for t in moving)
    # Rates come from line crossings (standard traffic-count practice): a broken track
    # that never spans a counting line is not counted twice.
    W, H = r["frame_size"]

    def net_cross(t):  # start and end on opposite sides of a centre line: jitter on the line does not count
        (x0, y0), (x1, y1) = t["foot0"], t["foot1"]
        return (y0 - H / 2) * (y1 - H / 2) < 0 or (x0 - W / 2) * (x1 - W / 2) < 0
    crossed = Counter(t["cls"] for t in moving if net_cross(t))
    per_h = {c: crossed.get(c, 0) / obs_h for c, *_ in CLASSES}
    peds = [t for t in tr if t["cls"] == "person"]
    dwell = [t["dur"] for t in peds]
    linger = [t for t in peds if t["dur"] >= 15 and t["speed"] < 0.35]
    buses = sorted(t["t0"] for t in moving if t["cls"] == "bus")
    arrivals = [b for i, b in enumerate(buses) if i == 0 or b - buses[i - 1] > 20]
    headways = [round(b - a) for a, b in zip(arrivals, arrivals[1:])]
    two = sum(crossed.get(c, 0) for c in TWO_WHEEL)
    road = two + sum(crossed.get(c, 0) for c in VEHICLES)
    parked = Counter(t["cls"] for t in static if t["cls"] in VEHICLES | {"bicycle", "motorcycle"})
    flows = {}
    for grp, keep in (("ped", lambda c: c == "person"), ("veh", lambda c: c in VEHICLES or c in TWO_WHEEL)):
        f = Counter()
        for t in moving:
            if keep(t["cls"]):
                if t["cross"]["h"]:
                    f[t["cross"]["h_dir"]] += 1
                if t["cross"]["v"]:
                    f[t["cross"]["v_dir"]] += 1
        flows[grp] = f
    occ = r["occupancy_per_minute"]
    minutes = sorted(occ, key=int)
    ped_occ = [occ[m].get("person", 0) for m in minutes]
    peak_i = max(range(len(ped_occ)), key=lambda i: ped_occ[i]) if ped_occ else None
    return {
        "obs_h": obs_h, "per_h": per_h, "cnt": cnt, "crossed": crossed,
        "veh_h": sum(per_h[c] for c in VEHICLES), "two_share": two / road if road else 0,
        "dwell_med": st.median(dwell) if dwell else 0, "linger_share": len(linger) / len(peds) if peds else 0,
        "arrivals": len(arrivals), "headway_med": st.median(headways) if headways else None,
        "parked": parked, "flows": flows, "minutes": minutes, "occ": occ,
        "ped_peak": (minutes[peak_i], ped_occ[peak_i]) if peak_i is not None else None,
        "ped_avg": st.mean(ped_occ) if ped_occ else 0,
    }


def bars(a):
    rows = [(c, col, en, he, a["per_h"][c]) for c, col, en, he in CLASSES if a["per_h"][c] > 0]
    rows.sort(key=lambda r: -r[4])
    mx = max([r[4] for r in rows] + [1])
    W, rowh, lw = 640, 34, 250
    h = rowh * len(rows) + 10
    out = [f'<svg viewBox="0 0 {W} {h}" class="chart" role="img" aria-label="Unique per hour by class">']
    for i, (c, col, en, he, v) in enumerate(rows):
        y = i * rowh + 6
        bw = max(4, (W - lw - 90) * v / mx)
        out.append(f'<g class="hov" data-tip="{esc(en)} · {v:,.0f}/h">'
                   f'<rect x="0" y="{y - 4}" width="{W}" height="{rowh}" fill="transparent"/>'
                   f'<text x="{lw - 10}" y="{y + 15}" text-anchor="end" class="lab"><tspan data-l="en">{esc(en)}</tspan><tspan data-l="he">{esc(he)}</tspan></text>'
                   f'<rect x="{lw}" y="{y + 2}" width="{bw:.1f}" height="18" rx="4" fill="{col}"/>'
                   f'<text x="{lw + bw + 8:.1f}" y="{y + 16}" class="val">{v:,.0f}</text></g>')
    out.append("</svg>")
    return "".join(out)


def lines(a):
    series = [("person", "Pedestrians", "הולכי רגל", lambda o: o.get("person", 0)),
              ("car", "Cars", "מכוניות", lambda o: o.get("car", 0)),
              ("bus", "Buses", "אוטובוסים", lambda o: o.get("bus", 0)),
              ("motorcyclist", "Two-wheelers", "דו-גלגלי", lambda o: o.get("motorcyclist", 0) + o.get("cyclist", 0))]
    ms = a["minutes"]
    if len(ms) < 2:
        return '<p class="s"><span data-l="en">Too short for a time series.</span><span data-l="he">קצר מדי לסדרת זמן.</span></p>'
    data = {k: [round(f(a["occ"][m]), 2) for m in ms] for k, _, _, f in series}
    mx = max(max(v) for v in data.values()) or 1
    W, H, L, B, T = 680, 240, 40, 26, 10
    x = lambda i: L + (W - L - 110) * i / (len(ms) - 1)
    y = lambda v: T + (H - T - B) * (1 - v / mx)
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" id="lc" role="img" aria-label="Average present per minute">']
    for g in range(5):
        gv = mx * g / 4
        out.append(f'<line x1="{L}" x2="{W - 110}" y1="{y(gv):.1f}" y2="{y(gv):.1f}" class="grid"/><text x="{L - 6}" y="{y(gv) + 4:.1f}" text-anchor="end" class="ax">{gv:.0f}</text>')
    step = max(1, len(ms) // 8)
    for i in range(0, len(ms), step):
        out.append(f'<text x="{x(i):.1f}" y="{H - 6}" text-anchor="middle" class="ax">{int(ms[i])}′</text>')
    ends = []
    for k, en, he, _ in series:
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(data[k]))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{COLOR[k]}" stroke-width="2" stroke-linejoin="round"/>')
        ends.append([y(data[k][-1]), en, he])
    ends.sort()
    for j in range(1, len(ends)):  # keep end labels apart
        ends[j][0] = max(ends[j][0], ends[j - 1][0] + 14)
    for yy, en, he in ends:
        out.append(f'<text x="{W - 104}" y="{yy + 4:.1f}" class="lab"><tspan data-l="en">{esc(en)}</tspan><tspan data-l="he">{esc(he)}</tspan></text>')
    out.append(f'<line id="xh" x1="0" x2="0" y1="{T}" y2="{H - B}" class="xh" visibility="hidden"/>'
               f'<rect x="{L}" y="{T}" width="{W - L - 110}" height="{H - T - B}" fill="transparent" id="lchit"/></svg>')
    js = {"x0": L, "x1": W - 110, "ms": ms, "series": [[en, COLOR[k], data[k]] for k, en, _, _ in series]}
    return "".join(out) + f"<script>window.LC={json.dumps(js)}</script>"


def main(run_dir, place):
    run = Path(run_dir)
    r = json.loads((run / "result.json").read_text(encoding="utf-8"))
    a = analyse(r)
    p, fl = a["per_h"], a["flows"]
    sampled = r["clips"]
    tile = lambda v, en, he, sub_en="", sub_he="": (
        f'<div class="tile"><div class="v">{v}</div><div class="k"><span data-l="en">{en}</span><span data-l="he">{he}</span></div>'
        + (f'<div class="sub"><span data-l="en">{sub_en}</span><span data-l="he">{sub_he}</span></div>' if sub_en else "") + "</div>")
    hw = f'{a["headway_med"] / 60:.1f} min' if a["headway_med"] else "—"
    tiles = "".join([
        tile(f'{p["person"]:,.0f}', "pedestrians / hour", "הולכי רגל לשעה", "footfall index", "מדד תנועה רגלית"),
        tile(f'{a["veh_h"]:,.0f}', "cars, buses, trucks / hour", "רכבים לשעה"),
        tile(f'{p["bus"]:,.0f}', "buses / hour", "אוטובוסים לשעה", f"median gap {hw}" if not sampled else "", f"מרווח חציוני {hw}" if not sampled else ""),
        tile(f'{100 * a["two_share"]:.0f}%', "two-wheeler share of road users", "חלק הדו-גלגלי מהתנועה בכביש"),
        tile(f'{a["dwell_med"]:.0f}s', "median pedestrian time in view", "זמן חציוני של הולך רגל בפריים", f'{100 * a["linger_share"]:.0f}% linger 15s+', f'{100 * a["linger_share"]:.0f}% נשארים 15 שניות+'),
        tile(f'{sum(a["parked"].values())}', "parked vehicles seen", "רכבים חונים שנראו"),
    ])
    flow = lambda f: " · ".join(f"{k} {v}" for k, v in f.most_common()) or "—"
    who = [
        ("Retail & landlords", "קמעונאות ובעלי נכסים", "footfall per hour, peaks, lingering share — rent and opening-hours decisions; compare streets", "תנועה רגלית לשעה, שיאים ושיעור השוהים — החלטות שכירות ושעות פתיחה; השוואה בין רחובות"),
        ("Outdoor advertising (OOH)", "פרסום חוצות", "audience per hour by mode (on foot vs in vehicles), dwell in view — priced per thousand impressions", "קהל לשעה לפי אופן תנועה (רגלי מול ברכב) וזמן חשיפה — תמחור לפי אלף חשיפות"),
        ("Cities & transport", "ערים ותחבורה", "modal split, bus gaps and bunching, two-wheeler and scooter volumes, parking use", "פיצול אופני תנועה, מרווחי אוטובוסים והצטופפותם, נפחי דו-גלגלי וקורקינטים, ניצול חניה"),
        ("Real estate & investors", "נדל\"ן ומשקיעים", "a live, comparable activity index per address over months", "מדד פעילות חי ובר השוואה לכל כתובת לאורך חודשים"),
        ("Micromobility operators", "מפעילי מיקרו-מוביליטי", "where riders already flow, by hour — fleet placement", "איפה רוכבים כבר זורמים, לפי שעה — פריסת צי"),
    ]
    who_html = "".join(f'<tr><td><span data-l="en">{a1}</span><span data-l="he">{a2}</span></td><td><span data-l="en">{b1}</span><span data-l="he">{b2}</span></td></tr>' for a1, a2, b1, b2 in who)
    table = "".join(f'<tr><td><span data-l="en">{en}</span><span data-l="he">{he}</span></td><td>{a["cnt"].get(c, 0)}</td><td>{a["crossed"].get(c, 0)}</td><td>{p[c]:,.0f}</td><td>{a["parked"].get(c, 0)}</td></tr>' for c, _, en, he in CLASSES)
    caveat_en = (f"Sampled: the source publishes short clips every few minutes; {r['seconds_observed']:.0f} s of video over {r['minutes_run']} min were analysed and hourly rates are extrapolated from them." if sampled
                 else f"Continuous: {r['minutes_run']} min of live video analysed at {r['analysis_fps']} frames per second.")
    caveat_he = (f"דגימה: המקור מפרסם קליפים קצרים כל כמה דקות; נותחו {r['seconds_observed']:.0f} שניות וידאו במשך {r['minutes_run']} דקות, והקצב לשעה הוא אקסטרפולציה." if sampled
                 else f"רציף: נותחו {r['minutes_run']} דקות וידאו חי ב-{r['analysis_fps']} פריימים לשנייה.")
    doc = f"""<!doctype html><html lang="en" data-lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Street activity — {esc(place)} · Meerada Live World</title>
<style>
:root{{--bg:#090D16;--panel:#111827;--line:rgba(255,255,255,.1);--text:#EEF2F8;--muted:#8B96AB;--teal:#2DD4BF}}
body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 "IBM Plex Sans",system-ui,sans-serif}}
.w{{max-width:1040px;margin:0 auto;padding:1.4rem}}
[data-l]{{display:none}}html[data-lang=en] [data-l=en],html[data-lang=he] [data-l=he]{{display:inline}}html[data-lang=he] body{{direction:rtl}}
.kick{{font:600 .7rem "IBM Plex Mono",monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--teal)}}
h1{{font-size:1.9rem;margin:.2rem 0 .3rem;letter-spacing:-.02em}}h2{{font-size:1.1rem;margin:2rem 0 .6rem}}
.s{{color:var(--muted);font-size:.85rem}}.lang{{float:right;font:.75rem "IBM Plex Mono",monospace;color:var(--muted)}}.lang a{{cursor:pointer;margin:0 .3rem}}.lang a.on{{color:var(--text)}}
html[data-lang=he] .lang{{float:left}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fill,minmax(155px,1fr));gap:.7rem;margin-top:1rem}}
.tile{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:.8rem}}.tile .v{{font:700 1.7rem "IBM Plex Sans",sans-serif}}.tile .k{{color:var(--muted);font-size:.8rem}}.tile .sub{{color:var(--text);font-size:.75rem;margin-top:.3rem;opacity:.8}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:1rem;margin-top:.7rem}}
.chart{{width:100%;height:auto;display:block}}.lab{{fill:var(--text);font-size:12px}}.val{{fill:var(--muted);font:12px "IBM Plex Mono",monospace}}.ax{{fill:var(--muted);font:10px "IBM Plex Mono",monospace}}
.grid{{stroke:rgba(255,255,255,.07)}}.xh{{stroke:rgba(255,255,255,.35)}}
.imgs{{display:grid;grid-template-columns:1fr 1fr;gap:.7rem}}.imgs img{{width:100%;border-radius:10px;display:block}}@media(max-width:760px){{.imgs{{grid-template-columns:1fr}}}}
table{{width:100%;border-collapse:collapse;font-size:.85rem}}td,th{{padding:.45rem .5rem;border-bottom:1px solid var(--line);text-align:start;vertical-align:top}}th{{color:var(--muted);font-weight:500}}
#tip{{position:fixed;pointer-events:none;background:#0B1020;border:1px solid rgba(255,255,255,.2);border-radius:8px;padding:.35rem .55rem;font:12px "IBM Plex Mono",monospace;display:none;z-index:9}}
.hov:hover rect[rx]{{opacity:.85}}
</style></head><body><div class="w">
<div class="lang"><a data-set="en" class="on">English</a>·<a data-set="he">עברית</a></div>
<div class="kick">Meerada Live World · street activity</div>
<h1>{esc(place)}</h1>
<div class="s"><span data-l="en">Camera analysed {esc(r['started'])} · {caveat_en} Only numbers were kept; the pictures below are anonymized.</span><span data-l="he">המצלמה נותחה ב-{esc(r['started'])} · {caveat_he} נשמרו רק מספרים; התמונות למטה מטושטשות.</span></div>
<div class="tiles">{tiles}</div>

<h2><span data-l="en">Who passes, per hour</span><span data-l="he">מי עובר, לשעה</span></h2>
<div class="card">{bars(a)}<div class="s"><span data-l="en">Objects crossing the two counting lines (through the centre of the view), scaled to one hour. Parked vehicles are counted separately.</span><span data-l="he">אובייקטים שחצו את שני קווי הספירה (במרכז הפריים), מנורמלים לשעה. רכבים חונים נספרים בנפרד.</span></div></div>

<h2><span data-l="en">How busy, minute by minute</span><span data-l="he">כמה עמוס, דקה אחרי דקה</span></h2>
<div class="card">{lines(a)}<div class="s"><span data-l="en">Average number in view at once, per minute of the run.</span><span data-l="he">ממוצע הנוכחים בפריים בו-זמנית, לכל דקה בהרצה.</span></div></div>

<h2><span data-l="en">Where people walk · what the camera sees</span><span data-l="he">איפה אנשים הולכים · מה המצלמה רואה</span></h2>
<div class="imgs"><img src="heatmap.jpg" alt="Pedestrian heatmap"><img src="snapshot.jpg" alt="Anonymized view"></div>
<div class="card"><table>
<tr><th><span data-l="en">Direction (crossing the centre lines)</span><span data-l="he">כיוון (חציית קווי המרכז)</span></th><th></th></tr>
<tr><td><span data-l="en">Pedestrians</span><span data-l="he">הולכי רגל</span></td><td>{flow(fl['ped'])}</td></tr>
<tr><td><span data-l="en">Vehicles & two-wheelers</span><span data-l="he">רכבים ודו-גלגלי</span></td><td>{flow(fl['veh'])}</td></tr>
</table></div>

<h2><span data-l="en">Who would pay for this</span><span data-l="he">מי ישלם על זה</span></h2>
<div class="card"><table>{who_html}</table></div>

<h2><span data-l="en">The numbers</span><span data-l="he">המספרים</span></h2>
<div class="card"><table><tr><th></th><th><span data-l="en">tracked, moving</span><span data-l="he">נספרו בתנועה</span></th><th><span data-l="en">crossed a counting line</span><span data-l="he">חצו קו ספירה</span></th><th><span data-l="en">per hour</span><span data-l="he">לשעה</span></th><th><span data-l="en">parked</span><span data-l="he">חונים</span></th></tr>{table}</table></div>

<h2><span data-l="en">Method and limits</span><span data-l="he">שיטה ומגבלות</span></h2>
<div class="card s"><span data-l="en">NanoDet-Plus (COCO classes) on the full frame and on 2×2 tiles, a tracker with motion prediction, riders fused with their bicycle or motorcycle. COCO has no e-scooter class: a person moving faster than 2.2 body-heights per second with no bike detected is reported as a likely scooter or skate rider. Counts are estimates: distant or hidden objects are missed, and a track can break into two (over-counting). Before selling numbers, calibrate each camera against a manual count of 15 minutes.</span><span data-l="he">NanoDet-Plus (מחלקות COCO) על כל הפריים ועל 2×2 אריחים, מעקב עם חיזוי תנועה, ורוכב מאוחד עם האופניים או האופנוע שלו. ב-COCO אין מחלקת קורקינט: אדם שנע מהר מ-2.2 גבהי-גוף לשנייה בלי אופניים שזוהו מדווח כרוכב קורקינט או סקייט משוער. המספרים הם הערכה: אובייקטים רחוקים או מוסתרים מתפספסים, ומסלול יכול להתפצל לשניים (ספירת יתר). לפני מכירת נתונים יש לכייל כל מצלמה מול ספירה ידנית של 15 דקות.</span></div>
</div><div id="tip"></div>
<script>
(function(){{var L=localStorage.getItem('mlang')||((navigator.language||'').indexOf('he')===0?'he':'en');
function set(l){{L=l;document.documentElement.setAttribute('data-lang',l);document.querySelectorAll('.lang a').forEach(function(a){{a.classList.toggle('on',a.dataset.set===l)}})}}
document.querySelectorAll('.lang a').forEach(function(a){{a.onclick=function(){{localStorage.setItem('mlang',a.dataset.set);set(a.dataset.set)}}}});set(L);
var tip=document.getElementById('tip');
document.querySelectorAll('.hov').forEach(function(g){{g.onmousemove=function(e){{tip.style.display='block';tip.textContent=g.dataset.tip;tip.style.left=(e.clientX+12)+'px';tip.style.top=(e.clientY+12)+'px'}};g.onmouseleave=function(){{tip.style.display='none'}}}});
var hit=document.getElementById('lchit');if(hit&&window.LC){{var svg=document.getElementById('lc'),xh=document.getElementById('xh');
hit.onmousemove=function(e){{var pt=svg.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;var p=pt.matrixTransform(svg.getScreenCTM().inverse());
var n=LC.ms.length,i=Math.max(0,Math.min(n-1,Math.round((p.x-LC.x0)/(LC.x1-LC.x0)*(n-1)))),x=LC.x0+(LC.x1-LC.x0)*i/(n-1);
xh.setAttribute('x1',x);xh.setAttribute('x2',x);xh.setAttribute('visibility','visible');
tip.style.display='block';tip.innerHTML='min '+LC.ms[i]+'<br>'+LC.series.map(function(s){{return '<span style="color:'+s[1]+'">■</span> '+s[0]+' '+s[2][i]}}).join('<br>');
tip.style.left=(e.clientX+14)+'px';tip.style.top=(e.clientY+14)+'px'}};
hit.onmouseleave=function(){{xh.setAttribute('visibility','hidden');tip.style.display='none'}}}}
}})();
</script></body></html>"""
    (run / "report.html").write_text(doc, encoding="utf-8")
    print("report ->", run / "report.html")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "Camera")
