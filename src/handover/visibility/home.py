"""The home page — Google against the AI engines across every measured question, a
checker for one business, and the offer.

Built from the published question JSON (``site/s/*.json``): every question with a Google
side becomes a card (Google's top three, the engines' top three, how many of Google's list
no engine names) and feeds the hero "theatre" that cycles through them; the headline
numbers are sums over the same files. The checker calls the live API (``/api/search`` and
``/api/audit``) and shows the engines being asked one by one; the sign-up posts to the same
Supabase table as the search page. Copy in English with a Hebrew switch (international
first); the price is shown in the visitor's currency.

    meerada visibility home --pages site/s --out site/index.html
"""

# ruff: noqa: E501

from __future__ import annotations

import json
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any

PRICE_USD = 29
MAX_CARDS = 24
THEATRE_N = 10
LOCAL_MARKET = ("Tel Aviv", "Haifa", "Jerusalem", "Israel", "Eilat")


def load_questions(pages_dir: Path) -> list[dict[str, Any]]:
    out = []
    for path in sorted(pages_dir.glob("*.json")):
        if path.name == "index.json":
            continue
        out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


def stats(questions: list[dict[str, Any]]) -> dict[str, int]:
    engines: set[str] = set()
    runs = 0
    g_total = g_invisible = 0
    for q in questions:
        runs += int(q.get("runs", 0))
        engines |= set((q.get("engines") or {}).keys())
        c = q.get("comparison")
        if c:
            g_total += int(c["google_count"])
            g_invisible += len(c["google_only"])
    return {
        "questions": len(questions),
        "answers": runs,
        "engines": len(engines),
        "google_listed": g_total,
        "invisible": g_invisible,
        "invisible_pct": round(100 * g_invisible / g_total) if g_total else 0,
    }


def _card_order(q: dict[str, Any]) -> tuple[int, int, float, int]:
    """Professional services first, then the rest; the home market last; within a group
    the widest gap first."""
    local = 1 if q.get("city") in LOCAL_MARKET or q.get("lang") == "he" else 0
    pro = 0 if q.get("intent") == "pro" else 1
    return (local, pro, -float(q["comparison"]["invisible_share"]), -int(q.get("runs", 0)))


def _google_rows(q: dict[str, Any], n: int = 3) -> list[dict[str, Any]]:
    c = q["comparison"]
    return sorted(c["both"] + c["google_only"], key=lambda r: r["google_rank"])[:n]


def _card(q: dict[str, Any]) -> str:
    c = q["comparison"]
    google = _google_rows(q)
    ai = (q.get("results") or [])[:3]
    g_rows = "".join(
        f'<li>{escape(r["name"])} <span class="{"on" if r.get("ai_rank") else "off"}">{"AI #" + str(r["ai_rank"]) if r.get("ai_rank") else "not in AI"}</span></li>'
        for r in google
    )
    a_rows = (
        "".join(
            f'<li>{escape(r["name"])} <span class="n">{r["named_runs"]}/{r["runs"]}</span></li>'
            for r in ai
        )
        or '<li class="s">no option named</li>'
    )
    inv, n = len(c["google_only"]), c["google_count"]
    rtl = ' dir="rtl"' if q.get("lang") == "he" else ""
    return (
        f'<a class="card" href="s/{escape(q["id"])}.html"{rtl}><div class="where">{escape(q.get("city") or "")}</div><div class="q">{escape(q["text"][:90])}</div>'
        f'<div class="two"><div><div class="k">Google shows</div><ol>{g_rows}</ol></div><div><div class="k">The AI names</div><ol>{a_rows}</ol></div></div>'
        f'<div class="badge {"bad" if inv else "good"}">{inv} of Google\'s {n} never named by any engine · {c["runs"]} answers</div></a>'
    )


def theatre_items(cards: list[dict[str, Any]], n: int = THEATRE_N) -> list[dict[str, Any]]:
    """What the hero cycles through: the question, Google's top three with their AI count,
    the engines' top three, and the gap in one line."""
    items = []
    for q in cards[:n]:
        c = q["comparison"]
        items.append(
            {
                "id": q["id"],
                "city": q.get("city") or "",
                "q": q["text"],
                "rtl": q.get("lang") == "he",
                "google": [
                    {
                        "name": r["name"],
                        "ai": r.get("ai_rank"),
                        "named": int(r.get("named_runs", 0)),
                    }
                    for r in _google_rows(q)
                ],
                "ai": [
                    {"name": r["name"], "named": r["named_runs"], "runs": r["runs"]}
                    for r in (q.get("results") or [])[:3]
                ],
                "inv": len(c["google_only"]),
                "n": c["google_count"],
                "runs": c["runs"],
            }
        )
    return items


TEMPLATE = """<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Meerada — is your business in the AI answer?</title>
<link rel="canonical" href="https://meerada.app/">
<link rel="icon" href="logo.svg" type="image/svg+xml">
<meta name="theme-color" content="#090D16">
<meta name="description" content="What ChatGPT and the other AI engines recommend, next to what Google shows, for the same questions — measured in public. Check your business, then let Meerada work the gap: $__PRICE__ a month after a free month.">
<meta property="og:type" content="website"><meta property="og:url" content="https://meerada.app/"><meta property="og:title" content="Meerada — is your business in the AI answer?"><meta property="og:description" content="Google vs the AI engines, question by question, in public. Check your business free."><meta property="og:image" content="https://meerada.app/assets/og.png">
<script data-goatcounter="https://meerada.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<script src="assets/family.js" defer></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@700;800;900&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;600&display=swap">
<link rel="stylesheet" href="assets/search.css">
<style>
.wrap{max-width:1120px}
.lang{font-family:"IBM Plex Mono",monospace;font-size:.72rem;color:var(--muted);margin:1.2rem 0 0}.lang a{cursor:pointer;margin:0 .3rem}.lang a.on{color:var(--text);font-weight:600}
[data-l]{display:none}html[data-lang=en] [data-l=en],html[data-lang=he] [data-l=he]{display:block}html[data-lang=he] .he{direction:rtl;text-align:right}
.hero{display:grid;grid-template-columns:1.05fr 1fr;gap:2.4rem;align-items:center;padding:1.6rem 0 1rem}
.hero h1{font-size:clamp(2.1rem,4.6vw,3.4rem);margin:.4rem 0 .8rem}.hero h1 em{font-style:normal;background:linear-gradient(90deg,var(--teal),#7DD3FC);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero .lede{font-size:1.08rem;margin-bottom:1.1rem}
.kicker{font-family:"IBM Plex Mono",monospace;font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:var(--teal)}
.ctas{display:flex;gap:.6rem;flex-wrap:wrap;margin:.4rem 0 .8rem}
.trust{font-family:"IBM Plex Mono",monospace;font-size:.7rem;color:var(--dim)}
/* the theatre */
.theatre{position:relative;background:linear-gradient(180deg,rgba(23,32,51,.9),rgba(17,24,39,.95));border:1px solid var(--line2);border-radius:20px;padding:1.1rem 1.2rem 1rem;box-shadow:var(--shadow);min-height:380px;overflow:hidden}
.theatre::before{content:"";position:absolute;inset:-40% -20% auto;height:60%;background:radial-gradient(closest-side,rgba(45,212,191,.16),transparent);pointer-events:none}
.theatre .top{display:flex;justify-content:space-between;align-items:center;gap:.6rem;font-family:"IBM Plex Mono",monospace;font-size:.68rem;color:var(--muted)}
.theatre .top b{color:var(--text);font-weight:600}
.theatre .ask{font-weight:600;font-size:1.02rem;margin:.6rem 0 .8rem;min-height:3.1em;line-height:1.4}
.theatre .two{display:grid;grid-template-columns:1fr 1fr;gap:.8rem}
.theatre .pane{background:rgba(9,13,22,.6);border:1px solid var(--line);border-radius:12px;padding:.7rem .8rem}
.theatre .k{font-family:"IBM Plex Mono",monospace;font-size:.62rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);display:flex;align-items:center;gap:.4rem}
.theatre .k i{width:.5rem;height:.5rem;border-radius:50%;display:inline-block}.theatre .k i.g{background:#4285F4}.theatre .k i.a{background:var(--teal)}
.theatre ol{margin:.4rem 0 0;padding:0;list-style:none;font-size:.86rem}.theatre li{display:flex;justify-content:space-between;gap:.5rem;padding:.3rem 0;border-top:1px solid var(--line)}.theatre li:first-child{border-top:0}
.theatre li span{font-family:"IBM Plex Mono",monospace;font-size:.64rem;white-space:nowrap}.theatre li .nm{font-family:inherit;font-size:inherit;white-space:normal}.theatre .off{color:var(--bad)}.theatre .on{color:var(--good)}.theatre .n{color:var(--muted)}
.theatre .verdict{margin-top:.9rem;font-family:Archivo,system-ui;font-weight:800;font-size:1.02rem}.theatre .verdict b{color:var(--bad)}
.theatre .dots{display:flex;gap:.3rem;margin-top:.7rem}.theatre .dots i{height:3px;flex:1;background:var(--line2);border-radius:2px;overflow:hidden;position:relative}.theatre .dots i.on::after{content:"";position:absolute;inset:0;background:var(--teal);animation:fill 6s linear forwards}
@keyframes fill{from{transform:translateX(-100%)}to{transform:translateX(0)}}
.theatre .scene{animation:fade .5s ease}@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.theatre a.more{display:block;margin-top:.5rem;font-size:.74rem;color:var(--muted);text-decoration:none}.theatre a.more:hover{color:var(--teal)}
/* numbers */
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:.7rem;margin:1.4rem 0 2rem}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:.9rem 1rem}.stat b{display:block;font-family:Archivo,system-ui;font-size:1.9rem;font-weight:900;letter-spacing:-.03em}.stat span{font-size:.74rem;color:var(--muted)}
.stat:first-child{background:linear-gradient(135deg,rgba(251,113,133,.14),var(--panel));border-color:rgba(251,113,133,.35)}.stat:first-child b{color:var(--bad)}
/* gallery */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:.8rem;margin:1rem 0}
.card{display:block;background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:1rem 1.05rem;text-decoration:none;color:inherit;transition:transform .15s,border-color .15s,box-shadow .15s}
.card:hover{border-color:rgba(45,212,191,.5);transform:translateY(-2px);box-shadow:var(--shadow)}
.card .where{font-family:"IBM Plex Mono",monospace;font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;color:var(--teal)}
.card .q{font-weight:600;font-size:.92rem;margin:.25rem 0 .6rem;line-height:1.35}
.card .two{display:grid;grid-template-columns:1fr 1fr;gap:.6rem}
.card .k{font-family:"IBM Plex Mono",monospace;font-size:.62rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
.card ol{margin:.25rem 0 0;padding-left:1.05rem;font-size:.8rem}.card li{margin:.14rem 0}.card li span{font-family:"IBM Plex Mono",monospace;font-size:.62rem;margin-left:.25rem}.card .off{color:var(--bad)}.card .on{color:var(--good)}.card .n{color:var(--muted)}
.badge{margin-top:.7rem;font-family:"IBM Plex Mono",monospace;font-size:.68rem;border-radius:999px;padding:.18rem .65rem;display:inline-block}.badge.bad{color:var(--bad);background:rgba(251,113,133,.1);border:1px solid rgba(251,113,133,.35)}.badge.good{color:var(--good);background:rgba(52,211,153,.1);border:1px solid rgba(52,211,153,.35)}
/* checker */
.check{background:linear-gradient(180deg,var(--panel2),var(--panel));border:1px solid var(--line2);border-radius:20px;padding:1.4rem 1.5rem;margin:2.4rem 0;box-shadow:var(--shadow)}
.check form{display:grid;grid-template-columns:1.4fr 1fr 1fr auto;gap:.5rem;margin-top:.8rem}
.check button{padding:.72rem 1.2rem;border-radius:11px}
.engines{display:grid;gap:.35rem;margin-top:1rem}
.eng{display:flex;justify-content:space-between;align-items:center;background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:.5rem .8rem;font-size:.86rem}
.eng .st{font-family:"IBM Plex Mono",monospace;font-size:.7rem;color:var(--muted)}.eng.done .st{color:var(--good)}.eng.hit .st{color:var(--good);font-weight:600}.eng.miss .st{color:var(--bad)}.eng.na{opacity:.5}
.res{margin-top:1rem;display:none}.fixbox{margin-top:.9rem;background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:.8rem 1rem;font-size:.9rem}.fixbox .k{font-family:"IBM Plex Mono",monospace;font-size:.64rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin-bottom:.3rem}.res .big{font-family:Archivo,system-ui;font-weight:900;font-size:1.7rem;letter-spacing:-.02em}.res .big.bad{color:var(--bad)}.res .big.good{color:var(--good)}
/* how + plan */
.steps4{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem;margin:1rem 0}
.steps4>div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:.9rem 1rem;font-size:.88rem;color:var(--muted)}.steps4 b{display:block;font-family:Archivo,system-ui;color:var(--text);margin-bottom:.3rem;font-size:.95rem}.steps4 b i{font-style:normal;color:var(--teal);margin-right:.4rem}
.plan{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin:1.2rem 0}
.plan>div{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:1.2rem 1.3rem}.plan>div.hot{border-color:rgba(245,182,75,.5);background:linear-gradient(180deg,rgba(245,182,75,.08),var(--panel))}
.plan .price{font-family:Archivo,system-ui;font-weight:900;font-size:2.3rem;letter-spacing:-.03em}.plan ul{padding-left:1.1rem;font-size:.9rem;color:var(--muted)}.plan li{margin:.35rem 0}
.signup{display:grid;grid-template-columns:1fr 1fr;gap:.55rem;margin-top:.8rem}
@media(max-width:900px){.hero{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}.steps4{grid-template-columns:1fr 1fr}.check form{grid-template-columns:1fr 1fr}.check button{grid-column:1/-1}}
@media(max-width:600px){.plan,.signup,.steps4,.check form,.stats{grid-template-columns:1fr}.theatre .two{grid-template-columns:1fr}}
</style></head><body><div class="wrap">
<div class="lang"><a data-set="en" class="on">English</a>·<a data-set="he">עברית</a></div>
<section class="hero">
  <div>
    <div class="kicker">AI Visibility · measured in public</div>
    <div data-l="en"><h1>Your customers now ask AI.<br><em>Is your business in the answer?</em></h1>
    <p class="lede">Meerada is the only engine that measures what ChatGPT and the other AI assistants actually recommend <b>next to what Google shows</b>, for the same questions, in public — then works the gap for your business: it finds the exact pages the AI reads for your question, fixes what can be fixed from the outside, hands you a file for your side, and measures you again every week.</p></div>
    <div data-l="he" class="he"><h1>הלקוחות שלך כבר שואלים AI.<br><em>העסק שלך בתשובה?</em></h1>
    <p class="lede">Meerada הוא המנוע היחיד שמודד מה ChatGPT ושאר עוזרי ה-AI באמת ממליצים <b>לצד מה שגוגל מראה</b>, לאותן שאלות, בפומבי — ואז עובד על הפער בשביל העסק שלך: מוצא את העמודים המדויקים שה-AI קורא לשאלה שלך, מתקן מבחוץ מה שאפשר, נותן לך קובץ לצד שלך, ומודד אותך שוב כל שבוע.</p></div>
    <div class="ctas"><a class="btn" href="#check">Check my business — free</a><a class="btn ghost" href="#gallery">See the measurements</a></div>
    <div class="trust">No card · first month free · then <span data-price="__PRICE__">$__PRICE__</span>/month · cancel any time</div>
  </div>
  <div class="theatre" id="theatre" aria-live="polite"></div>
</section>
<div class="stats">__STATS__</div>

<h2 id="gallery" data-l="en">Google on the left, the AI on the right — the same question</h2><h2 id="gallery-he" data-l="he" class="he">גוגל משמאל, ה-AI מימין — אותה שאלה</h2>
<p class="s" data-l="en">Every card is one question we ask the engines repeatedly, next to Google's list for it. Click a card for every run and every business.</p><p class="s he" data-l="he">כל כרטיס הוא שאלה אחת שאנחנו שואלים את המנועים שוב ושוב, לצד רשימת גוגל לאותה שאלה. לחיצה פותחת את כל הריצות וכל העסקים.</p>
<div class="grid">__CARDS__</div>
<p class="s"><a href="s/">All measured questions →</a> · <a href="gap/">Every business Google lists that the AI does not name →</a> · <a href="search.html">Ask any question →</a></p>

<div class="check" id="check">
  <div class="kicker">Live check</div>
  <h2 data-l="en" style="margin-top:.3rem">Check your business — free, one minute</h2><h2 data-l="he" class="he" style="margin-top:.3rem">בדקו את העסק שלכם — חינם, דקה אחת</h2>
  <p class="s" data-l="en">What do your customers ask an AI when they look for you? We ask the engines, show who they name, whether you are among them, and what an engine can and cannot read on your site.</p>
  <p class="s he" data-l="he">מה הלקוחות שלכם שואלים AI כשהם מחפשים אתכם? נשאל את המנועים, נראה במי הם נוקבים, אם אתם ביניהם, ומה מנוע מצליח או לא מצליח לקרוא באתר שלכם.</p>
  <form id="cf"><input name="q" placeholder="an immigration law firm in London · a fertility clinic in New York" required><input name="business" placeholder="Business name" required><input name="website" placeholder="Website"><button type="submit" id="go">Check</button></form>
  <div class="engines" id="engines" style="display:none"></div>
  <div class="status" id="status"></div>
  <div class="res" id="res"></div>
</div>

<h2 data-l="en">How the lift works</h2><h2 data-l="he" class="he">איך ההעלאה עובדת</h2>
<div class="steps4">
  <div><b><i>01</i>Measure</b>We ask the engines your customers' question, several times, every week, and record every answer.</div>
  <div><b><i>02</i>Find the pages</b>For each question the engines read a small set of pages. We know which, and check whether you are on each.</div>
  <div><b><i>03</i>Work the gap</b>Our robots publish your factual entity page, request the listings that can be created from public facts, and send you a fix-kit file for your site and Google listing — paste it into Claude or ChatGPT and it does the work.</div>
  <div><b><i>04</i>Prove it</b>Weekly numbers, run by run, per engine. A note only when there is something for you to do.</div>
</div>

<h2 data-l="en">The offer</h2><h2 data-l="he" class="he">ההצעה</h2>
<div class="plan">
  <div><div class="price">Free</div><div class="s">the first month, no card</div><ul><li>your question measured on every engine</li><li>your entity page on meerada.app</li><li>the fix kit for your site</li><li>weekly numbers</li></ul></div>
  <div class="hot"><div class="price"><span data-price="__PRICE__">$__PRICE__</span><span class="s"> / month</span></div><div class="s">after the free month · cancel any time · billed in <span data-cur>USD</span> by Paddle, VAT included</div><ul><li>continuous measurement and re-work, as long as you subscribe</li><li>up to 4 questions, any city, any language</li><li>a to-do note when your side needs a change</li><li>public before/after case, with your permission</li><li>option: pay only for months in which you were named</li></ul></div>
</div>
<div class="claim" id="claim"><h2 id="claimTitle" style="margin-top:0">Start the free month</h2>
<form class="signup" id="sf"><input name="business" placeholder="Business name" required><input name="website" placeholder="Website"><input name="q" placeholder="What customers ask (e.g. an immigration law firm in London)" required><input name="phone" placeholder="WhatsApp / phone" required><input name="contact" placeholder="Email"><button type="submit">Start free — no card</button></form><div id="smsg"></div><p class="s" id="paynow" style="display:none"><a class="cta" id="paylink" href="#">Subscribe now — <span data-price="__PRICE__">$__PRICE__</span>/month</a></p></div>

<div class="note"><b>What we do not do.</b> No reviews, no ratings, no paid placement in anyone's answer. A business under the quality bar (4.3★ or 20 reviews on Google) is not promoted, whatever it pays. The businesses on this page did not pay and were not asked; Google positions come from dated reads of Google Maps, AI counts from the engines' APIs with web search. <a href="visibility.html">How the engines choose</a> · <a href="cases.html">Before/after cases</a> · <a href="company.html">Company</a>.</div>
</div>
<script type="application/json" id="theatre-data">__THEATRE__</script>
<script>
(function(){
  var API = 'https://app.meerada.app/api', SB_URL = 'https://vytkiwibuohtcmjmslkh.supabase.co', SB_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InZ5dGtpd2lidW9odGNtam1zbGtoIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzUzODIwNDUsImV4cCI6MjA5MDk1ODA0NX0.jgggUmp5stzW-9QKLjtrVJdQE4MBbKaFLuySZjgi-ds';
  var ENGINES = [['chatgpt','ChatGPT'],['chatgpt5','ChatGPT (fan-out)'],['claude','Claude'],['perplexity','Perplexity'],['gemini','Gemini']];
  var $ = function(id){ return document.getElementById(id); };
  var esc = function(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); };
  // Currency by the visitor's clock: European time zones see euros, everyone else dollars. Same number.
  var EU = /^(Europe\\/|Atlantic\\/(Canary|Madeira|Azores|Reykjavik))/, tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch(e){}
  var CUR = EU.test(tz) ? 'EUR' : 'USD', SYM = CUR === 'EUR' ? '€' : '$';
  document.querySelectorAll('[data-price]').forEach(function(el){ el.textContent = SYM + el.getAttribute('data-price'); });
  document.querySelectorAll('[data-cur]').forEach(function(el){ el.textContent = CUR; });
  function setLang(l){ document.documentElement.setAttribute('data-lang', l); document.querySelectorAll('.lang a').forEach(function(a){ a.classList.toggle('on', a.getAttribute('data-set') === l); }); try { localStorage.setItem('mlang', l); } catch(e){} }
  document.querySelectorAll('.lang a').forEach(function(a){ a.addEventListener('click', function(){ setLang(a.getAttribute('data-set')); }); });
  var saved = null; try { saved = localStorage.getItem('mlang'); } catch(e){}
  setLang(saved || (/^he/.test(navigator.language || '') ? 'he' : 'en'));
  // The theatre: one measured question at a time, Google's list against the engines' answers.
  var T = []; try { T = JSON.parse($('theatre-data').textContent) || []; } catch(e){}
  var ti = 0, timer = null, box = $('theatre');
  function scene(x){
    var g = x.google.map(function(r){ return '<li><span class="nm">' + esc(r.name) + '</span><span class="' + (r.ai ? 'on' : 'off') + '">' + (r.ai ? 'AI #' + r.ai + ' · ' + r.named + '/' + x.runs : '0/' + x.runs + ' · not in AI') + '</span></li>'; }).join('');
    var a = x.ai.map(function(r){ return '<li><span class="nm">' + esc(r.name) + '</span><span class="n">' + r.named + '/' + r.runs + '</span></li>'; }).join('') || '<li class="s">no option named</li>';
    var dots = T.map(function(_, i){ return '<i class="' + (i === ti ? 'on' : '') + '"></i>'; }).join('');
    return '<div class="scene"' + (x.rtl ? ' dir="rtl"' : '') + '><div class="top"><span>Asked the engines <b>' + x.runs + ' times</b> · ' + esc(x.city) + '</span><span>Google Maps · ' + x.n + ' listed</span></div>'
      + '<div class="ask">“' + esc(x.q) + '”</div><div class="two"><div class="pane"><div class="k"><i class="g"></i>Google shows</div><ol>' + g + '</ol></div><div class="pane"><div class="k"><i class="a"></i>The AI names</div><ol>' + a + '</ol></div></div>'
      + '<div class="verdict"><b>' + x.inv + ' of Google\\'s ' + x.n + '</b> never appear in any AI answer.</div><a class="more" href="s/' + esc(x.id) + '.html">Every run and every business for this question →</a><div class="dots">' + dots + '</div></div>';
  }
  function play(){ if (!T.length) { box.innerHTML = '<div class="s">The first comparisons are being recorded.</div>'; return; } box.innerHTML = scene(T[ti]); clearTimeout(timer); timer = setTimeout(function(){ ti = (ti + 1) % T.length; play(); }, 6000); }
  if (box) { play(); box.addEventListener('mouseenter', function(){ clearTimeout(timer); }); box.addEventListener('mouseleave', function(){ timer = setTimeout(function(){ ti = (ti + 1) % T.length; play(); }, 2500); }); }
  function same(a, b){ a = (a||'').toLowerCase(); b = (b||'').toLowerCase(); return a && b && (a.indexOf(b) >= 0 || b.indexOf(a) >= 0); }
  function engineRows(state, d, hit){
    return ENGINES.map(function(e){
      var key = e[0], label = e[1], cls = '', st = '<span class="spin"></span>asking…';
      if (state === 'done') {
        var n = d && d.engines ? d.engines[key] : 0;
        if (!n) { cls = 'na'; st = 'not asked'; }
        else if (hit && hit.r.engines && hit.r.engines[key]) { var v = hit.r.engines[key]; cls = v.named ? 'hit' : 'miss'; st = (v.named ? '✓ named ' : '✗ named ') + v.named + '/' + v.runs; }
        else { cls = 'miss'; st = '✗ named 0/' + n; }
      }
      return '<div class="eng ' + cls + '"><span>' + label + '</span><span class="st">' + st + '</span></div>';
    }).join('');
  }
  $('cf').addEventListener('submit', function(e){
    e.preventDefault();
    var fd = new FormData(e.target), q = fd.get('q'), biz = fd.get('business'), site = fd.get('website');
    $('engines').style.display = ''; $('engines').innerHTML = engineRows('asking'); $('status').textContent = ''; $('res').style.display = 'none';
    var calls = [fetch(API + '/search?q=' + encodeURIComponent(q)).then(function(r){ return r.json(); }).catch(function(){ return null; })];
    if (site) calls.push(fetch(API + '/audit?url=' + encodeURIComponent(site) + '&name=' + encodeURIComponent(biz)).then(function(r){ return r.json(); }).catch(function(){ return null; }));
    Promise.all(calls).then(function(out){
      var d = out[0], a = out[1], html = '', hit = null;
      if (d && d.results) { d.results.forEach(function(r, i){ if (!hit && same(r.name, biz)) hit = { i: i + 1, r: r }; }); }
      $('engines').innerHTML = engineRows('done', d, hit);
      if (d && d.results) {
        html += hit ? '<div class="big good">Named in ' + hit.r.named_runs + ' of ' + hit.r.runs + ' AI answers</div><div class="s">#' + hit.i + ' among the options the engines name for “' + esc(d.query) + '”.</div>'
                    : '<div class="big bad">Not named in ' + (d.runs || 0) + ' AI answers</div><div class="s">For “' + esc(d.query) + '” the engines name: ' + esc(d.results.slice(0, 5).map(function(r){ return r.name; }).join(', ') || 'no specific option') + '.</div>';
        if (d.matched) html += '<div class="s"><a href="s/' + esc(d.matched) + '.html">Every run, every business, and Google\\'s list for this question →</a></div>';
      } else { html += '<div class="s">The engines could not be asked right now; leave your details below and we run it for you.</div>'; }
      if (a && a.score != null) html += '<div style="margin-top:.7rem"><b>What an engine reads on your site: ' + a.score + '/100</b>' + (a.fixes && a.fixes.length ? '<ol class="fixes">' + a.fixes.slice(0, 4).map(function(f){ return '<li>' + esc(f) + '</li>'; }).join('') + '</ol>' : '') + '</div>';
      html += '<p><a class="cta" href="#claim">Start the free month for ' + esc(biz) + ' →</a></p>';
      $('res').innerHTML = html; $('res').style.display = 'block';
      var sf = $('sf'); sf.business.value = biz; sf.website.value = site || ''; sf.q.value = q;
      if (d && d.matched) {
        var fixBox = document.createElement('div'); fixBox.className = 'fixbox'; fixBox.innerHTML = '<span class="spin"></span>reading the pages the engines cite for this question…'; $('res').appendChild(fixBox);
        fetch(API + '/presence?q=' + encodeURIComponent(q) + '&business=' + encodeURIComponent(biz) + '&website=' + encodeURIComponent(site || '')).then(function(r){ return r.json(); }).then(function(p){
          if (!p || !p.pages) { fixBox.remove(); return; }
          var maps = p.google_maps_rank ? 'listed #' + p.google_maps_rank : 'not in the recorded list';
          var fix = (p.fix_first || []).map(function(f){ return '<li><b>' + esc(f.host) + '</b> <span class="s">cited ' + f.weight + 'x</span> — ' + esc(f.action) + '</li>'; }).join('');
          fixBox.innerHTML = '<div class="k">Where the engines read for this question</div><div><b>' + esc(biz) + '</b> is on ' + p.present_on + ' of ' + p.checked + ' pages the engines cite · Google Maps: ' + maps + '.</div>' + (fix ? '<div class="k" style="margin-top:.5rem">Fix first</div><ol class="steps">' + fix + '</ol>' : '<div class="s">Present on every page we could read.</div>');
        }).catch(function(){ fixBox.remove(); });
      }
    });
  });
  $('sf').addEventListener('submit', function(e){
    e.preventDefault(); var fd = new FormData(e.target);
    var row = { kind: 'signup', query: fd.get('q'), business: fd.get('business'), website: fd.get('website'), phone: fd.get('phone'), contact: fd.get('contact'), lang: document.documentElement.getAttribute('data-lang'), page: location.href.slice(0, 300), user_agent: navigator.userAgent.slice(0, 200) };
    $('smsg').innerHTML = '<span class="spin"></span>saving…';
    fetch(SB_URL + '/rest/v1/search_claims', { method: 'POST', headers: { 'apikey': SB_KEY, 'Authorization': 'Bearer ' + SB_KEY, 'Content-Type': 'application/json', 'Prefer': 'return=minimal' }, body: JSON.stringify(row) })
      .then(function(r){ if (!r.ok) throw new Error('save failed ' + r.status); $('smsg').innerHTML = '<span class="ok"><b>Saved.</b> Your free month starts now: within a day you get the first measurement, your entity page draft and the fix kit. Nothing to pay, no card.</span>'; })
      .catch(function(err){ $('smsg').innerHTML = '<span class="err">Could not save (' + esc(err.message) + '). Write to hello@meerada.app and we start by hand.</span>'; });
  });
  // Paddle checkout appears once the account exists: fill token + price ids, nothing else changes.
  var PADDLE = { token: '', priceUSD: '', priceEUR: '' };
  if (PADDLE.token && (PADDLE.priceUSD || PADDLE.priceEUR)) {
    var sc = document.createElement('script'); sc.src = 'https://cdn.paddle.com/paddle/v2/paddle.js'; sc.onload = function(){
      window.Paddle.Initialize({ token: PADDLE.token }); $('paynow').style.display = '';
      $('paylink').addEventListener('click', function(e){ e.preventDefault(); window.Paddle.Checkout.open({ items: [{ priceId: CUR === 'EUR' && PADDLE.priceEUR ? PADDLE.priceEUR : PADDLE.priceUSD, quantity: 1 }], customData: { business: $('sf').business.value, q: $('sf').q.value, website: $('sf').website.value } }); });
    }; document.head.appendChild(sc);
  }
})();
</script>
</body></html>
"""


def render_home(questions: list[dict[str, Any]]) -> str:
    cards = [q for q in questions if q.get("comparison")]
    cards.sort(key=_card_order)
    cards = cards[:MAX_CARDS]
    s = stats(questions)
    stat_html = "".join(
        f"<div class='stat'><b>{v}</b><span>{label}</span></div>"
        for v, label in (
            (
                f"{s['invisible_pct']}%",
                f"of {s['google_listed']} Google-listed businesses never named by any AI engine",
            ),
            (s["questions"], "questions measured"),
            (s["answers"], "AI answers recorded"),
            (s["engines"], "engines asked"),
        )
    )
    theatre = json.dumps(theatre_items(cards), ensure_ascii=False).replace("</", "<\\/")
    return (
        TEMPLATE.replace("__PRICE__", str(PRICE_USD))
        .replace("__STATS__", stat_html)
        .replace("__THEATRE__", theatre)
        .replace(
            "__CARDS__",
            "".join(_card(q) for q in cards)
            or '<p class="s">The first comparisons are being recorded.</p>',
        )
        .replace("__UPDATED__", datetime.now(tz=UTC).date().isoformat())
    )


def build_home(pages_dir: Path, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_home(load_questions(pages_dir)), encoding="utf-8")
    return out
