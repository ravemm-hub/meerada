"""Compare several analytics runs side by side: runs/<a> runs/<b> ... -> runs/compare.html

    .venv\\Scripts\\python compare.py "London, central streets" runs\\a=Name\\ A runs\\b="Name B" ...
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import report

KPIS = [  # key, en, he, formatter
    ("person", "Pedestrians / hour", "הולכי רגל לשעה", lambda a: a["per_h"]["person"]),
    ("veh", "Cars, buses, trucks / hour", "רכבים לשעה", lambda a: a["veh_h"]),
    ("bus", "Buses / hour", "אוטובוסים לשעה", lambda a: a["per_h"]["bus"]),
    ("two", "Two-wheelers & scooters / hour", "דו-גלגלי וקורקינטים לשעה",
     lambda a: sum(a["per_h"][c] for c in report.TWO_WHEEL)),
    ("occ", "Pedestrians in view at once (avg)", "הולכי רגל בפריים בו-זמנית (ממוצע)", lambda a: a["ped_avg"]),
    ("dwell", "Median pedestrian time in view (s)", "זמן חציוני של הולך רגל בפריים (שניות)", lambda a: a["dwell_med"]),
    ("parked", "Parked vehicles seen", "רכבים חונים שנראו", lambda a: sum(a["parked"].values())),
]


def main(title, items):
    runs = []
    for it in items:
        path, _, name = it.partition("=")
        r = json.loads((Path(path) / "result.json").read_text(encoding="utf-8"))
        runs.append((Path(path).name, name or Path(path).name, r, report.analyse(r)))
    head = "".join(f'<th><a href="{html.escape(d)}/report.html">{html.escape(n)}</a></th>' for d, n, _, _ in runs)
    body = ""
    for key, en, he, f in KPIS:
        vals = [f(a) for *_, a in runs]
        best = max(range(len(vals)), key=lambda i: vals[i])
        cells = "".join(f'<td class="{"best" if i == best and vals[i] > 0 else ""}">{v:,.0f}</td>' for i, v in enumerate(vals))
        body += f'<tr><td><span data-l="en">{en}</span><span data-l="he">{he}</span></td>{cells}</tr>'
    obs = "".join(f'<td>{r["seconds_observed"]:.0f}s / {r["minutes_run"]}′</td>' for _, _, r, _ in runs)
    imgs = "".join(f'<figure><img src="{html.escape(d)}/heatmap.jpg" alt=""><figcaption>{html.escape(n)}</figcaption></figure>' for d, n, _, _ in runs)
    doc = f"""<!doctype html><html lang="en" data-lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{html.escape(title)} · Meerada Live World</title>
<style>body{{margin:0;background:#090D16;color:#EEF2F8;font:15px/1.55 "IBM Plex Sans",system-ui,sans-serif}}.w{{max-width:1100px;margin:0 auto;padding:1.4rem}}
[data-l]{{display:none}}html[data-lang=en] [data-l=en],html[data-lang=he] [data-l=he]{{display:inline}}html[data-lang=he] body{{direction:rtl}}
.kick{{font:600 .7rem "IBM Plex Mono",monospace;letter-spacing:.12em;text-transform:uppercase;color:#2DD4BF}}h1{{margin:.2rem 0 .4rem}}.s{{color:#8B96AB;font-size:.85rem}}
.lang{{float:right;font:.75rem "IBM Plex Mono",monospace;color:#8B96AB}}.lang a{{cursor:pointer;margin:0 .3rem}}html[data-lang=he] .lang{{float:left}}
table{{width:100%;border-collapse:collapse;background:#111827;border-radius:14px;overflow:hidden;margin-top:1rem}}td,th{{padding:.6rem .7rem;border-bottom:1px solid rgba(255,255,255,.08);text-align:start}}
th a{{color:#EEF2F8}}td{{font-variant-numeric:tabular-nums}}td.best{{color:#2DD4BF;font-weight:700}}
.imgs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:.7rem;margin-top:1rem}}img{{width:100%;border-radius:10px}}figcaption{{color:#8B96AB;font-size:.8rem}}</style></head>
<body><div class="w"><div class="lang"><a data-set="en">English</a>·<a data-set="he">עברית</a></div>
<div class="kick">Meerada Live World · street comparison</div><h1>{html.escape(title)}</h1>
<div class="s"><span data-l="en">Same method on every camera, same time window. Highest value per row in teal. Click a street for its full report.</span><span data-l="he">אותה שיטה בכל מצלמה, באותו חלון זמן. הערך הגבוה בכל שורה בטורקיז. לחיצה על רחוב פותחת את הדוח המלא שלו.</span></div>
<table><tr><th></th>{head}</tr>{body}<tr><td class="s"><span data-l="en">Video analysed / run time</span><span data-l="he">וידאו שנותח / זמן הרצה</span></td>{obs}</tr></table>
<div class="imgs">{imgs}</div>
<p class="s"><span data-l="en">Hourly rates are extrapolated from the clips analysed (TfL publishes a few seconds every few minutes). Calibrate against a manual count before selling numbers.</span><span data-l="he">הקצב לשעה הוא אקסטרפולציה מהקליפים שנותחו (TfL מפרסמת כמה שניות כל כמה דקות). לפני מכירת נתונים יש לכייל מול ספירה ידנית.</span></p>
</div><script>(function(){{var L=localStorage.getItem('mlang')||((navigator.language||'').indexOf('he')===0?'he':'en');function s(l){{document.documentElement.setAttribute('data-lang',l)}}s(L);
document.querySelectorAll('.lang a').forEach(function(a){{a.onclick=function(){{localStorage.setItem('mlang',a.dataset.set);s(a.dataset.set)}}}})}})()</script></body></html>"""
    out = Path(items[0].partition("=")[0]).parent / "compare.html"
    out.write_text(doc, encoding="utf-8")
    print("compare ->", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
