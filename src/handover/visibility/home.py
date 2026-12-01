"""The home page — Search AI: the search box first, the engines' answers next to Google's
list, the gap, and the offer to work it.

Built from the published question JSON (``site/s/*.json``): the hero "theatre" cycles
through measured questions (Google's top three against the engines' top three and the
one-line verdict), the gallery shows one card per question, the headline numbers are sums
over the same files. The search itself is ``assets/search.js`` (shared with search.html):
known questions answer instantly from the measurements, new ones run live on the API, and
the claim form starts the free month and shows where the business is missing. Copy in
English with a Hebrew switch; the price in the visitor's currency.

    meerada visibility home --pages site/s --out site/index.html
"""

# ruff: noqa: E501, RUF001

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
APP_STORE = "https://apps.apple.com/app/id6780445573"
PLAY_STORE = "https://play.google.com/store/apps/details?id=com.tryber.social"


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
<title>Meerada Search AI — what the AI engines answer, next to Google</title>
<link rel="canonical" href="https://meerada.app/">
<link rel="icon" href="logo.svg" type="image/svg+xml">
<meta name="theme-color" content="#090D16">
<meta name="description" content="Search inside ChatGPT, Claude and the other AI engines and see what they actually recommend — next to what Google shows for the same question. Check your business, then let Meerada work the gap: $__PRICE__ a month after a free month.">
<meta property="og:type" content="website"><meta property="og:url" content="https://meerada.app/"><meta property="og:title" content="Meerada Search AI — the AI engines next to Google"><meta property="og:description" content="Search the AI engines. See the gap to Google. Get your business into the answer."><meta property="og:image" content="https://meerada.app/assets/og.png">
<script data-goatcounter="https://meerada.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<script src="assets/family.js" defer></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@700;800;900&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;600&display=swap">
<link rel="stylesheet" href="assets/search.css">
<style>
.wrap{max-width:1120px}
.lang{font-family:"IBM Plex Mono",monospace;font-size:.72rem;color:var(--muted);margin:1.1rem 0 0;text-align:right}.lang a{cursor:pointer;margin:0 .3rem}.lang a.on{color:var(--text);font-weight:600}
[data-l]{display:none}html[data-lang=en] [data-l=en],html[data-lang=he] [data-l=he]{display:block}html[data-lang=he] .he{direction:rtl;text-align:right}
.hero{max-width:860px;margin:0 auto;text-align:center;padding:1.6rem 0 .6rem}.hero .lede{margin-left:auto;margin-right:auto}
.hero.compact .theatre{display:none}
.search.big input{font-size:1.2rem;padding:1.15rem 1.4rem;border-radius:18px;box-shadow:0 0 0 1px rgba(45,212,191,.25),0 24px 70px rgba(45,212,191,.12)}.search.big button{border-radius:18px;padding:1.15rem 1.6rem}
.engines-row{display:flex;gap:.4rem;flex-wrap:wrap;justify-content:center;align-items:center;margin:.8rem 0 .3rem;font-family:"IBM Plex Mono",monospace;font-size:.68rem;color:var(--muted)}.engines-row i{font-style:normal;border:1px solid var(--line2);border-radius:999px;padding:.15rem .6rem;color:var(--text)}.engines-row i.soon{opacity:.45}
.hero .theatre{margin:1.4rem auto 0;text-align:left;max-width:760px}html[data-lang=he] .hero .theatre{text-align:right}
.hero .hint{margin-top:.4rem}
.hero h1{font-size:clamp(2.4rem,6vw,4.2rem);margin:.3rem 0 .7rem;letter-spacing:-.04em}.hero h1 em{font-style:normal;background:linear-gradient(90deg,var(--teal),#7DD3FC);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero .lede{font-size:1.06rem;margin-bottom:1rem}
.kicker{font-family:"IBM Plex Mono",monospace;font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:var(--teal)}
.search{margin:.6rem 0 .3rem}.search input{font-size:1.12rem;padding:1rem 1.2rem}.search button{padding:1rem 1.5rem;font-size:1.02rem}
.trust{font-family:"IBM Plex Mono",monospace;font-size:.7rem;color:var(--dim);margin-top:.5rem}
/* the theatre */
.theatre{position:relative;background:linear-gradient(180deg,rgba(23,32,51,.9),rgba(17,24,39,.95));border:1px solid var(--line2);border-radius:20px;padding:1.1rem 1.2rem 1rem;box-shadow:var(--shadow);min-height:360px;overflow:hidden}
.theatre::before{content:"";position:absolute;inset:-40% -20% auto;height:60%;background:radial-gradient(closest-side,rgba(45,212,191,.16),transparent);pointer-events:none}
.theatre .top{display:flex;justify-content:space-between;align-items:center;gap:.6rem;font-family:"IBM Plex Mono",monospace;font-size:.68rem;color:var(--muted)}
.theatre .top b{color:var(--text);font-weight:600}
.theatre .ask{font-weight:600;font-size:1rem;margin:.6rem 0 .8rem;min-height:3em;line-height:1.4}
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
/* results area shares search.css; the claim block becomes the offer */
#out h2{font-size:1.3rem}
/* numbers */
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:.7rem;margin:1.6rem 0 1.2rem}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:.9rem 1rem}.stat b{display:block;font-family:Archivo,system-ui;font-size:1.9rem;font-weight:900;letter-spacing:-.03em}.stat span{font-size:.74rem;color:var(--muted)}
.stat:first-child{background:linear-gradient(135deg,rgba(251,113,133,.14),var(--panel));border-color:rgba(251,113,133,.35)}.stat:first-child b{color:var(--bad)}
/* why + how */
.why{display:grid;grid-template-columns:1fr 1fr 1fr;gap:.8rem;margin:.8rem 0 1.6rem}
.why>div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:.9rem 1rem;font-size:.9rem;color:var(--muted)}.why b{display:block;color:var(--text);font-family:Archivo,system-ui;margin-bottom:.3rem}
.steps4{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem;margin:1rem 0}
.steps4>div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:.9rem 1rem;font-size:.88rem;color:var(--muted)}.steps4 b{display:block;font-family:Archivo,system-ui;color:var(--text);margin-bottom:.3rem;font-size:.95rem}.steps4 b i{font-style:normal;color:var(--teal);margin-right:.4rem}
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
/* plan + app */
.plan{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin:1.2rem 0}
.plan>div{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:1.2rem 1.3rem}.plan>div.hot{border-color:rgba(245,182,75,.5);background:linear-gradient(180deg,rgba(245,182,75,.08),var(--panel))}
.plan .price{font-family:Archivo,system-ui;font-weight:900;font-size:2.3rem;letter-spacing:-.03em}.plan ul{padding-left:1.1rem;font-size:.9rem;color:var(--muted)}.plan li{margin:.35rem 0}
.app{display:grid;grid-template-columns:1.2fr 1fr;gap:1.4rem;align-items:center;background:linear-gradient(135deg,rgba(99,102,241,.14),var(--panel));border:1px solid var(--line2);border-radius:20px;padding:1.4rem 1.5rem;margin:2rem 0}
.app h2{margin-top:0}.app p{color:var(--muted);font-size:.95rem}.stores{display:flex;gap:.6rem;flex-wrap:wrap}.stores a{display:inline-flex;align-items:center;gap:.5rem;background:#fff;color:#0B1020;text-decoration:none;font-weight:700;border-radius:12px;padding:.7rem 1rem;font-family:Archivo,system-ui}.stores a:hover{background:#E6F6EC}.stores a small{display:block;font-weight:500;font-size:.66rem;color:#5B6577;font-family:"IBM Plex Sans",system-ui}
.app .shot{background:var(--bg2);border:1px solid var(--line);border-radius:16px;padding:1rem;font-size:.86rem;color:var(--muted)}.app .shot b{color:var(--text)}
@media(max-width:900px){.app{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}.steps4,.why{grid-template-columns:1fr 1fr}}
@media(max-width:600px){.plan,.steps4,.why,.stats{grid-template-columns:1fr}.theatre .two{grid-template-columns:1fr}.search{flex-direction:column}}
</style></head><body><div class="wrap">
<div class="lang"><a data-set="en" class="on">English</a>·<a data-set="he">עברית</a></div>
<section class="hero" id="herocopy">
  <div class="kicker">Search AI · by Meerada</div>
  <div data-l="en"><h1>Search the AIs,<br><em>not the web.</em></h1>
  <p class="lede">The only search engine that ranks by what ChatGPT, Claude, Gemini and Perplexity actually answer — not by links. One question, every engine at once: what they agree on, where they differ, which pages they read. The old Google stays on the right, for contrast.</p></div>
  <div data-l="he" class="he"><h1>לחפש את ה-AI,<br><em>לא את הרשת.</em></h1>
  <p class="lede">מנוע החיפוש היחיד שמדרג לפי מה ש-ChatGPT, Claude, Gemini ו-Perplexity באמת עונים, לא לפי לינקים. שאלה אחת, כל המנועים בבת אחת: על מה הם מסכימים, איפה הם חולקים, אילו עמודים הם קראו. גוגל הישן נשאר בצד, להשוואה.</p></div>
  <form class="search big" id="f"><input id="q" type="search" placeholder="Ask anything you would ask an AI — a wealth manager in Singapore, the best CRM for a 5-person agency, an immigration law firm in London" autocomplete="off"><button type="submit">Search AI</button></form>
  <div class="engines-row"><span>asks at once</span><i>ChatGPT</i><i>ChatGPT fan-out</i><i>Claude</i><i class="soon">Gemini</i><i class="soon">Perplexity</i><i class="soon">Grok</i></div>
  <div class="hint" id="hint"></div>
  <div class="trust">Known questions answer instantly · new ones run live on the engines · businesses: first month free, then <span data-price="__PRICE__">$__PRICE__</span>/month to get into the answer</div>
  <div class="theatre" id="theatre" aria-live="polite"></div>
</section>
<div class="status" id="status"></div>
<div id="out"></div>
<div class="claim" id="claim" style="display:none">
  <h2 id="claimTitle" style="margin-top:0">Is your business here?</h2>
  <p id="claimText" class="s">If it is not in the list, the AI engines are not recommending it for this question. Leave your details: the free month starts now — we read the pages the engines cite, publish your entity page, send the fix kit, and measure you again every week.</p>
  <form id="cf"><input name="business" placeholder="Business name" required><input name="website" placeholder="Website (if any)"><input name="phone" placeholder="WhatsApp / phone" required><input name="contact" placeholder="Email (optional)"><button type="submit">Start the free month — no card</button></form>
  <div id="cmsg"></div>
</div>

<div class="stats">__STATS__</div>

<h2 data-l="en">Why the AI answer is not the Google answer</h2><h2 data-l="he" class="he">למה תשובת ה-AI היא לא תשובת גוגל</h2>
<div class="why">
  <div><b>Google ranks listings.</b> Maps, reviews, proximity. Businesses pay for the top of it.</div>
  <div><b>The AI reads pages.</b> For each question an engine searches, reads a small set of pages, and names what those pages name. No page, no name — however well you rank on Google.</div>
  <div><b>We measure both.</b> The same question, every engine, several times, next to Google's list. The red line in every card is the gap.</div>
</div>

<h2 data-l="en">How we get a subscriber into the AI answer</h2><h2 data-l="he" class="he">איך אנחנו מכניסים מנוי לתשובת ה-AI</h2>
<div class="steps4">
  <div><b><i>01</i>Measure</b>Your customers' question, every engine, repeatedly, every week — every answer recorded.</div>
  <div><b><i>02</i>Map the pages</b>The engines cite a small set of pages for that question. We read them and mark where you are present and where you are missing, by weight.</div>
  <div><b><i>03</i>Work the gap</b>Our agents publish your factual entity page, create the listings that public facts allow, pitch the editorial pages, and hand you a fix-kit file for your own site and Google listing — paste it into Claude or ChatGPT.</div>
  <div><b><i>04</i>Prove it</b>The same question, measured again, run by run, per engine. You see the move — or you do not pay.</div>
</div>
<p class="s">Meerada is the only engine that measures the AI engines against Google in public, question by question, and works the gap. A business under the quality bar (4.3★ or 20 reviews on Google) is not promoted, whatever it pays.</p>

<h2 id="gallery" data-l="en">Google on the left, the AI on the right — the same question</h2><h2 data-l="he" class="he">גוגל משמאל, ה-AI מימין — אותה שאלה</h2>
<p class="s" data-l="en">Every card is one question we ask the engines repeatedly, next to Google's list for it. Click a card for every run and every business.</p><p class="s he" data-l="he">כל כרטיס הוא שאלה אחת שאנחנו שואלים את המנועים שוב ושוב, לצד רשימת גוגל לאותה שאלה. לחיצה פותחת את כל הריצות וכל העסקים.</p>
<div class="grid">__CARDS__</div>
<p class="s"><a href="s/">All measured questions →</a> · <a href="gap/">Every business Google lists that the AI does not name →</a></p>

<h2 data-l="en">The offer</h2><h2 data-l="he" class="he">ההצעה</h2>
<div class="plan">
  <div><div class="price">Free</div><div class="s">the first month, no card</div><ul><li>your question measured on every engine</li><li>your entity page on meerada.app</li><li>the fix kit for your site</li><li>weekly numbers</li></ul></div>
  <div class="hot"><div class="price"><span data-price="__PRICE__">$__PRICE__</span><span class="s"> / month</span></div><div class="s">after the free month · cancel any time · billed in <span data-cur>USD</span> by Paddle, VAT included</div><ul><li>continuous measurement and re-work, as long as you subscribe</li><li>up to 4 questions, any city, any language</li><li>a to-do note when your side needs a change</li><li>public before/after case, with your permission</li><li>option: pay only for months in which you were named</li></ul><p><a class="cta" href="#claim" id="offercta">Start the free month →</a></p></div>
</div>

<div class="app">
  <div><div class="kicker">Meerada app</div><h2>The city, with an AI that knows your people</h2><p>Meera — the chat that plans walks, runs and meetups with people near you, and answers from your own mail and calendar when you connect them. Free on iPhone and Android.</p>
  <div class="stores"><a href="__APP_STORE__" target="_blank" rel="noopener"> App Store<small>iPhone · iPad</small></a><a href="__PLAY_STORE__" target="_blank" rel="noopener">▶ Google Play<small>Android</small></a><a href="tribes.html" class="btn ghost" style="padding:.7rem 1rem">About the app →</a></div></div>
  <div class="shot"><b>Inside:</b> Chats · Meera · Go Outs · Feed. Steps-first groups, leagues, pop-up parties with a shared soundtrack, and an assistant that acts: WhatsApp, calls, navigation, mail — one tap each.</div>
</div>

<div class="note"><b>What we do not do.</b> No reviews, no ratings, no paid placement in anyone's answer. The businesses on this page did not pay and were not asked; Google positions come from dated reads of Google Maps, AI counts from the engines' APIs with web search. <a href="visibility.html">How the engines choose</a> · <a href="cases.html">Before/after cases</a> · <a href="company.html">Company</a>.</div>
</div>
<script type="application/json" id="theatre-data">__THEATRE__</script>
<script src="assets/search.js"></script>
<script>
(function(){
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
  if (box) { play(); box.addEventListener('mouseenter', function(){ clearTimeout(timer); }); box.addEventListener('mouseleave', function(){ timer = setTimeout(function(){ ti = (ti + 1) % T.length; play(); }, 2500); }); box.addEventListener('click', function(e){ if (e.target.closest('a')) return; var q = T[ti]; if (q) { $('q').value = q.q; $('f').requestSubmit(); } }); }
  $('offercta').addEventListener('click', function(){ $('claim').style.display = ''; });
  // Paddle checkout appears once the account exists: fill token + price ids, nothing else changes.
  var PADDLE = { token: '', priceUSD: '', priceEUR: '' };
  if (PADDLE.token && (PADDLE.priceUSD || PADDLE.priceEUR)) {
    var sc = document.createElement('script'); sc.src = 'https://cdn.paddle.com/paddle/v2/paddle.js'; sc.onload = function(){ window.Paddle.Initialize({ token: PADDLE.token }); }; document.head.appendChild(sc);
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
        .replace("__APP_STORE__", APP_STORE)
        .replace("__PLAY_STORE__", PLAY_STORE)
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
