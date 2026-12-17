/* Meerada family chrome — one company bar on top and one "More from Meerada" footer at the
   bottom of every page. Only products that work end to end are listed; the other pages stay
   on the site but are not linked (founder, 1.12.2026).
   Include with <script src="assets/family.js" defer></script>. */
(function () {
  var P = [
    { href: "index.html", id: "index", ic: "🔍", name: "Search AI", tag: "what the AI engines answer — next to Google" },
    { href: "lab.html", id: "lab", ic: "📊", name: "Exchange", tag: "every model, measured hourly" },
    { href: "manager.html", id: "manager", ic: "🎛️", name: "Manager", tag: "one app for every model" },
    { href: "visibility.html", id: "visibility", ic: "📍", name: "Search Lab", tag: "how the AI engines choose" },
    { href: "cases.html", id: "cases", ic: "🧪", name: "Cases", tag: "before and after" },
    { href: "live.html", id: "live", ic: "📹", name: "Live World", tag: "type a place, see it live" },
    { href: "tribes.html", id: "tribes", ic: "📱", name: "Meerada app", tag: "the city app — iPhone and Android" },
    { href: "company.html", id: "company", ic: "🏢", name: "Company", tag: "who we are" }
  ];
  var here = (location.pathname.split("/").pop() || "index.html").replace(".html", "");
  var depth = (location.pathname.match(/\/(guides|s|gap|b)\//) ? "../" : "");
  var B = depth;  // pages one level down
  if (here === "llmanager") here = "manager";
  if (here === "search") here = "index";
  var css = [
    "#mfam{position:relative;z-index:30;background:#0B1020;color:#E2E8F0;font-family:'IBM Plex Sans',system-ui,sans-serif;font-size:.78rem;border-bottom:1px solid rgba(255,255,255,.08)}",
    "#mfam .w{max-width:1180px;margin:0 auto;padding:.42rem 1.1rem;display:flex;align-items:center;gap:1rem;flex-wrap:wrap}",
    "#mfam .co{display:flex;align-items:center;gap:.55rem;color:#fff;text-decoration:none;white-space:nowrap}",
    "#mfam .co img{height:18px;width:auto;display:block;filter:brightness(0) invert(1)}",
    "#mfam .co small{color:#94A3B8;font-size:.7rem}",
    "#mfam .links{display:flex;gap:.15rem;flex-wrap:wrap;margin-left:auto}",
    "#mfam .links a{color:#CBD5E1;text-decoration:none;padding:.22rem .55rem;border-radius:6px;white-space:nowrap}",
    "#mfam .links a:hover{background:#1E293B;color:#fff}",
    "#mfam .links a.on{background:#0E8A7E;color:#fff}",
    "#mfoot{background:#0B1020;color:#CBD5E1;font-family:'IBM Plex Sans',system-ui,sans-serif;margin-top:3rem;border-top:1px solid rgba(255,255,255,.08)}",
    "#mfoot .w{max-width:1180px;margin:0 auto;padding:2.2rem 1.1rem 2.6rem}",
    "#mfoot .title{font-family:Archivo,system-ui,sans-serif;font-weight:800;font-size:1.05rem;color:#fff;margin:0 0 1.2rem}",
    "#mfoot .cols{display:grid;grid-template-columns:1.3fr repeat(4,1fr);gap:1.4rem}",
    "@media(max-width:820px){#mfoot .cols{grid-template-columns:1fr 1fr}}",
    "#mfoot h4{margin:0 0 .5rem;font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;color:#94A3B8;font-family:'IBM Plex Mono',monospace}",
    "#mfoot a{display:block;color:#E2E8F0;text-decoration:none;font-size:.86rem;padding:.14rem 0}",
    "#mfoot a:hover{color:#5EEAD4}",
    "#mfoot a.store{display:inline-flex;align-items:center;gap:.4rem;background:#fff;color:#0B1020;border-radius:9px;padding:.4rem .7rem;margin:.25rem .3rem .25rem 0;font-weight:600;font-size:.82rem}",
    "#mfoot a.store:hover{color:#0E8A7E}",
    "#mfoot .about{color:#94A3B8;font-size:.86rem;line-height:1.55}",
    "#mfoot .about b{color:#fff}",
    "#mfoot .about img{height:22px;filter:brightness(0) invert(1);display:block;margin-bottom:.6rem}",
    "#mfoot .legal{border-top:1px solid #1E293B;margin-top:1.4rem;padding-top:1rem;color:#64748B;font-size:.74rem;display:flex;gap:1rem;flex-wrap:wrap}"
  ].join("");
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  var links = P.map(function (p) {
    return '<a href="' + B + p.href + '"' + (p.id === here ? ' class="on"' : "") + ' title="' + p.tag + '">' + p.ic + " " + p.name + "</a>";
  }).join("");
  var bar = '<div id="mfam"><div class="w"><a class="co" href="' + B + 'index.html"><img src="' + B + 'assets/meerada-wordmark.png" alt="Meerada"><small>the AI operations company</small></a><nav class="links">' + links + "</nav></div></div>";
  document.body.insertAdjacentHTML("afterbegin", bar);

  var col = function (title, items) {
    return "<div><h4>" + title + "</h4>" + items.map(function (i) {
      var ext = /^https?:/.test(i[1]);
      return '<a href="' + (ext ? "" : B) + i[1] + '"' + (i[2] ? ' class="' + i[2] + '"' : "") + (ext ? ' target="_blank" rel="noopener"' : "") + '>' + i[0] + "</a>";
    }).join("") + "</div>";
  };
  var foot = '<footer id="mfoot"><div class="w"><div class="title">More from Meerada</div><div class="cols">'
    + '<div class="about"><img src="' + B + 'assets/meerada-wordmark.png" alt="Meerada"><b>Meerada</b> is the AI operations company: we <b>measure</b> the AI engines and the models behind them, <b>work the gap</b> for businesses, and <b>build</b> AI-powered apps. One rule under everything: measure what is real.</div>'
    + col("Search AI", [["Search AI — the engines next to Google", "index.html"], ["Ask any question", "search.html"], ["Every measured question", "s/"], ["Businesses Google lists that the AI never names", "gap/"], ["How the engines choose", "visibility.html"], ["Before/after cases", "cases.html"], ["Guides", "guides/"]])
    + col("Models", [["Exchange — every model, measured hourly", "lab.html"], ["Which model for me?", "pick.html"], ["Grade board", "grade.html"], ["Manager — one app for every model", "manager.html"], ["Handshake — switch models with history", "handshake.html"], ["RSS: grade moves & new models", "feed.xml"]])
    + col("Meerada app", [["Meerada for iPhone — App Store", "https://apps.apple.com/app/id6780445573", "store"], ["Meerada for Android — Google Play", "https://play.google.com/store/apps/details?id=com.tryber.social", "store"], ["About the app", "tribes.html"]])
    + col("Company", [["About Meerada", "company.html"], ["Pricing", "pricing.html"], ["Open source on GitHub", "https://github.com/ravemm-hub/meerada"], ["Contact", "mailto:hello@meerada.app"]])
    + '</div><div class="legal"><span>© 2026 Meerada</span><span>Measurements are reproducible; nothing in a ranking can be bought.</span><span>Engine: Apache-2.0</span></div>'
    + "</div></footer>";
  document.body.insertAdjacentHTML("beforeend", foot);
})();
