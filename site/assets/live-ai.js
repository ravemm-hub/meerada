/* Meerada Live AI: real-time analysis drawn on top of the stream the user is watching.
 * Runs in the viewer's browser (TensorFlow.js, COCO-SSD MobileNet v2, WebGL): detects people,
 * cars, buses, trucks, bikes and motorbikes on the video frames themselves (full frame + 2x2
 * tiles for small, far objects), tracks them, counts crossings of a counting line and draws
 * boxes, trails, a heatmap and live counters. Nothing leaves the browser.
 *
 *   LiveAI.attach(mediaEl, playerEl, {lang, onStats})   mediaEl = <video> or <img crossOrigin>
 *   LiveAI.detach()
 */
(function () {
  var TF = 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.22.0/dist/tf.min.js';
  var COCO = 'https://cdn.jsdelivr.net/npm/@tensorflow-models/coco-ssd@2.2.3/dist/coco-ssd.min.js';
  var COL = { person: '#338ced', car: '#e76624', bus: '#00a888', truck: '#d28e05', motorcyclist: '#e24d8b', cyclist: '#0aac23', bicycle: '#0aac23', motorcycle: '#e24d8b' };
  var ICON = { person: '🚶', car: '🚗', bus: '🚌', truck: '🚚', motorcyclist: '🏍️', cyclist: '🚲' };
  var GROUP = { person: 'p', cyclist: 'r', motorcyclist: 'r', bicycle: 'r', motorcycle: 'r', car: 'v', bus: 'v', truck: 'v' };
  var NAMES = {
    en: { person: 'people', car: 'cars', bus: 'buses', truck: 'trucks', motorcyclist: 'motorbikes', cyclist: 'bikes', loading: 'Loading the AI model…', live: 'AI LIVE', now: 'in view', crossed: 'crossed the line', perh: '/h', line: 'Counting line', flip: 'Turn line', heat: 'Heatmap', trails: 'Trails', boxes: 'Boxes', deep: 'Deep scan', setLine: 'Click the video to place the line', noAI: 'AI analysis is not available for this source.', elapsed: 'watching', busiest: 'peak in view', dir: 'direction', fs: 'Full screen' },
    he: { person: 'אנשים', car: 'מכוניות', bus: 'אוטובוסים', truck: 'משאיות', motorcyclist: 'אופנועים', cyclist: 'אופניים', loading: 'טוען את מודל ה-AI…', live: 'AI חי', now: 'בפריים', crossed: 'חצו את הקו', perh: 'לשעה', line: 'קו ספירה', flip: 'סובב קו', heat: 'מפת חום', trails: 'שובלים', boxes: 'מסגרות', deep: 'סריקה עמוקה', setLine: 'לחצו על הווידאו כדי למקם את הקו', noAI: 'ניתוח AI אינו זמין למקור הזה.', elapsed: 'צופים', busiest: 'שיא בפריים', dir: 'כיוון', fs: 'מסך מלא' }
  };
  var modelP = null, S = null, nextId = 1;

  function load(src) {
    return new Promise(function (res, rej) {
      if (document.querySelector('script[src="' + src + '"]')) return res();
      var s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s);
    });
  }
  function getModel() {
    if (!modelP) modelP = load(TF).then(function () { return load(COCO); }).then(function () { return cocoSsd.load({ base: 'mobilenet_v2' }); });
    return modelP;
  }
  function iou(a, b) {
    var x1 = Math.max(a[0], b[0]), y1 = Math.max(a[1], b[1]), x2 = Math.min(a[0] + a[2], b[0] + b[2]), y2 = Math.min(a[1] + a[3], b[1] + b[3]);
    var i = Math.max(0, x2 - x1) * Math.max(0, y2 - y1); return i / (a[2] * a[3] + b[2] * b[3] - i + 1e-6);
  }
  function inside(a, b) {
    var iw = Math.max(0, Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0])), ih = Math.max(0, Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]));
    return iw * ih / (a[2] * a[3] + 1e-6);
  }
  function T(k) { return (NAMES[S && S.lang] || NAMES.en)[k] || NAMES.en[k] || k; }

  // ---- detection: full frame + overlapping 2x2 tiles, merged ------------------------------
  function detectAll(model, src, W, H, deep) {
    var cv = S.cv, cx = cv.getContext('2d', { willReadFrequently: true });
    cv.width = W; cv.height = H; cx.drawImage(src, 0, 0, W, H);
    var jobs = [model.detect(cv, 40, 0.33).then(function (r) { return r.map(function (d) { return { b: d.bbox, c: d.class, s: d.score }; }); })];
    if (deep) {
      var tw = Math.round(W * 0.56), th = Math.round(H * 0.56);
      S.tileN = ((S.tileN || 0) + 1) % 4;  // one tile per frame, round robin: the tracker keeps the rest
      [[[0, 0], [W - tw, 0], [0, H - th], [W - tw, H - th]][S.tileN]].forEach(function (o, i) {
        var tc = S.tiles[i]; tc.width = tw; tc.height = th;
        tc.getContext('2d').drawImage(cv, o[0], o[1], tw, th, 0, 0, tw, th);
        jobs.push(model.detect(tc, 30, 0.38).then(function (r) {
          return r.map(function (d) { return { b: [d.bbox[0] + o[0], d.bbox[1] + o[1], d.bbox[2], d.bbox[3]], c: d.class, s: d.score }; });
        }));
      });
    }
    return Promise.all(jobs).then(function (parts) {
      var all = [].concat.apply([], parts).filter(function (d) {
        if (!GROUP[d.c] || d.b[2] * d.b[3] > 0.3 * W * H || d.b[2] > 0.7 * W) return false;
        if (d.c === 'person') return d.b[2] < 1.0 * d.b[3] && d.b[3] < 0.6 * H && d.b[2] * d.b[3] < 0.08 * W * H;
        return true;
      });
      all.sort(function (a, b) { return b.s - a.s; });
      var keep = [];
      all.forEach(function (d) {
        var g = GROUP[d.c];
        if (keep.some(function (k) { return GROUP[k.c] === g && (iou(k.b, d.b) > 0.45 || inside(d.b, k.b) > 0.75); })) return;
        keep.push(d);
      });
      // a person on a bike / motorbike is one rider
      var wheels = keep.filter(function (d) { return d.c === 'bicycle' || d.c === 'motorcycle'; }), used = {};
      var out = [];
      keep.forEach(function (d) {
        if (d.c === 'person') {
          var w = wheels.find(function (x) { return inside(d.b, [x.b[0] - x.b[2] * 0.15, x.b[1] - x.b[3] * 1.2, x.b[2] * 1.3, x.b[3] * 2.2]) > 0.5; });
          if (w) { used[wheels.indexOf(w)] = 1; var x0 = Math.min(d.b[0], w.b[0]), y0 = Math.min(d.b[1], w.b[1]);
            out.push({ b: [x0, y0, Math.max(d.b[0] + d.b[2], w.b[0] + w.b[2]) - x0, Math.max(d.b[1] + d.b[3], w.b[1] + w.b[3]) - y0], c: w.c === 'bicycle' ? 'cyclist' : 'motorcyclist', s: d.s }); return; }
        }
        if (d.c === 'bicycle' || d.c === 'motorcycle') return;
        out.push(d);
      });
      wheels.forEach(function (w, i) { if (!used[i]) out.push({ b: w.b, c: w.c === 'bicycle' ? 'cyclist' : 'motorcyclist', s: w.s }); });
      return out;
    });
  }

  // ---- tracking ------------------------------------------------------------------------------
  function foot(b) { return [b[0] + b[2] / 2, b[1] + b[3]]; }
  function predict(tr, t) {
    var n = tr.pts.length, b = tr.box;
    if (n < 2) return b;
    var k = n - 2; while (k > 0 && tr.ts[n - 1] - tr.ts[k] < 0.8) k--;
    var dt = tr.ts[n - 1] - tr.ts[k]; if (dt <= 0) return b;
    var vx = (tr.pts[n - 1][0] - tr.pts[k][0]) / dt, vy = (tr.pts[n - 1][1] - tr.pts[k][1]) / dt, h = Math.min(1.5, Math.max(0, t - tr.ts[n - 1]));
    return [b[0] + vx * h, b[1] + vy * h, b[2], b[3]];
  }
  function cls(tr) { var best = null, n = -1; for (var c in tr.votes) if (tr.votes[c] > n) { n = tr.votes[c]; best = c; } return best; }
  function track(dets, t) {
    var tracks = S.tracks, pairs = [];
    tracks.forEach(function (tr, ti) {
      var pb = predict(tr, t), size = Math.max(tr.box[2], tr.box[3], 1);
      dets.forEach(function (d, di) {
        if (GROUP[d.c] !== GROUP[cls(tr)]) return;
        var ar = d.b[2] * d.b[3] / Math.max(1, tr.box[2] * tr.box[3]); if (ar < 0.35 || ar > 2.8) return;
        var o = iou(pb, d.b), f1 = foot(pb), f2 = foot(d.b), dist = Math.hypot(f1[0] - f2[0], f1[1] - f2[1]) / size;
        if (o > 0.1 || dist < 0.9) pairs.push([o - 0.25 * dist, ti, di]);
      });
    });
    pairs.sort(function (a, b) { return b[0] - a[0]; });
    var mt = {}, md = {};
    pairs.forEach(function (p) {
      if (mt[p[1]] || md[p[2]]) return; mt[p[1]] = md[p[2]] = 1;
      var tr = tracks[p[1]], d = dets[p[2]];
      tr.box = d.b; tr.pts.push(foot(d.b)); tr.ts.push(t); tr.votes[d.c] = (tr.votes[d.c] || 0) + 1; tr.hits++;
      if (tr.pts.length > 60) { tr.pts.shift(); tr.ts.shift(); }
    });
    dets.forEach(function (d, di) {
      if (md[di]) return; var v = {}; v[d.c] = 1;
      tracks.push({ id: nextId++, box: d.b, pts: [foot(d.b)], ts: [t], votes: v, hits: 1, counted: false, first: foot(d.b) });
    });
    S.tracks = tracks.filter(function (tr) { return t - tr.ts[tr.ts.length - 1] <= 2.5; });
    // counting line + heat
    var L = S.line;
    S.tracks.forEach(function (tr) {
      var n = tr.pts.length; if (tr.hits < 3 || n < 2 || tr.ts[n - 1] !== t) return;
      var a = tr.pts[n - 2], b = tr.pts[n - 1], c = cls(tr);
      if (c === 'person' && S.W) S.heat[Math.min(S.GH - 1, Math.floor(b[1] / S.H * S.GH))][Math.min(S.GW - 1, Math.floor(b[0] / S.W * S.GW))]++;
      if (tr.counted) return;
      var p = L.horiz ? L.pos * S.H : L.pos * S.W, sa = (L.horiz ? a[1] : a[0]) - p, sb = (L.horiz ? b[1] : b[0]) - p;
      var moved = Math.hypot(b[0] - tr.first[0], b[1] - tr.first[1]) > 0.35 * Math.max(tr.box[3], 1);
      if (sa * sb < 0 && moved) {
        tr.counted = true; S.counts[c] = (S.counts[c] || 0) + 1;
        var dir = L.horiz ? (sb > 0 ? '↓' : '↑') : (sb > 0 ? '→' : '←');
        S.dirs[dir] = (S.dirs[dir] || 0) + 1; S.flash = { t: performance.now(), c: c };
      }
    });
  }

  // ---- drawing ----------------------------------------------------------------------------------
  function contentRect() {
    var m = S.media, pw = S.ov.clientWidth, ph = S.ov.clientHeight, vw = S.W || 16, vh = S.H || 9;
    var s = Math.min(pw / vw, ph / vh); return { x: (pw - vw * s) / 2, y: (ph - vh * s) / 2, s: s };
  }
  function now() { return S.isVideo ? S.media.currentTime : performance.now() / 1000; }
  function draw() {
    if (!S) return;
    var ov = S.ov, dpr = window.devicePixelRatio || 1, cw = ov.clientWidth, ch = ov.clientHeight;
    if (ov.width !== Math.round(cw * dpr) || ov.height !== Math.round(ch * dpr)) { ov.width = Math.round(cw * dpr); ov.height = Math.round(ch * dpr); }
    var g = ov.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, cw, ch);
    if (!S.W) { S.raf = requestAnimationFrame(draw); return; }
    var r = contentRect(), X = function (x) { return r.x + x * r.s; }, Y = function (y) { return r.y + y * r.s; }, t = now();
    // heatmap
    if (S.opt.heat) {
      var mx = 1; S.heat.forEach(function (row) { row.forEach(function (v) { if (v > mx) mx = v; }); });
      for (var i = 0; i < S.GH; i++) for (var j = 0; j < S.GW; j++) { var v = S.heat[i][j]; if (!v) continue;
        var a = Math.min(0.55, 0.12 + 0.5 * v / mx), cx = X((j + 0.5) * S.W / S.GW), cy = Y((i + 0.5) * S.H / S.GH), rad = 1.6 * S.W / S.GW * r.s;
        var gr = g.createRadialGradient(cx, cy, 0, cx, cy, rad); gr.addColorStop(0, 'rgba(251,146,60,' + a + ')'); gr.addColorStop(1, 'rgba(251,146,60,0)');
        g.fillStyle = gr; g.fillRect(cx - rad, cy - rad, rad * 2, rad * 2); }
    }
    // counting line
    var L = S.line, fl = S.flash && performance.now() - S.flash.t < 450;
    g.lineWidth = fl ? 4 : 2; g.strokeStyle = fl ? (COL[S.flash.c] || '#2DD4BF') : 'rgba(45,212,191,.85)'; g.setLineDash([10, 6]); g.beginPath();
    if (L.horiz) { g.moveTo(X(0), Y(L.pos * S.H)); g.lineTo(X(S.W), Y(L.pos * S.H)); } else { g.moveTo(X(L.pos * S.W), Y(0)); g.lineTo(X(L.pos * S.W), Y(S.H)); }
    g.stroke(); g.setLineDash([]);
    // tracks
    g.font = '600 11px "IBM Plex Mono", monospace';
    S.tracks.forEach(function (tr) {
      if (tr.hits < 2) return;
      var c = cls(tr), col = COL[c] || '#fff', last = tr.ts[tr.ts.length - 1];
      if (t - last > 1.2) return;
      if (S.opt.trails && tr.pts.length > 2) {
        g.strokeStyle = col; g.lineWidth = 2; g.globalAlpha = 0.55; g.beginPath();
        tr.pts.forEach(function (p, k) { k ? g.lineTo(X(p[0]), Y(p[1])) : g.moveTo(X(p[0]), Y(p[1])); }); g.stroke(); g.globalAlpha = 1;
      }
      if (!S.opt.boxes) return;
      var b = S.isVideo ? predict(tr, t) : tr.box, x = X(b[0]), y = Y(b[1]), w = b[2] * r.s, h = b[3] * r.s;
      g.strokeStyle = col; g.lineWidth = tr.counted ? 2.5 : 1.5; g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, 4); else g.rect(x, y, w, h); g.stroke();
      if (w > 14) { var lab = (ICON[c] ? '' : '') + c + (tr.counted ? ' ✓' : ''), tw = g.measureText(lab).width + 8;
        g.fillStyle = col; g.fillRect(x, y - 15, tw, 15); g.fillStyle = '#0B1020'; g.fillText(lab, x + 4, y - 4); }
    });
    S.raf = requestAnimationFrame(draw);
  }

  // ---- HUD + stats ------------------------------------------------------------------------------
  function hud() {
    if (!S) return;
    var nowC = {}; S.tracks.forEach(function (tr) { if (tr.hits >= 2 && now() - tr.ts[tr.ts.length - 1] < 1.2) { var c = cls(tr); nowC[c] = (nowC[c] || 0) + 1; } });
    var tot = 0; for (var k in nowC) tot += nowC[k]; if (tot > S.peak) S.peak = tot;
    var el = (performance.now() - S.t0) / 1000, h = '<b class="ai-live">● ' + T('live') + '</b> <span class="ai-fps">' + S.fps.toFixed(1) + ' fps</span>';
    ['person', 'car', 'bus', 'truck', 'motorcyclist', 'cyclist'].forEach(function (c) { if (nowC[c]) h += ' <span>' + ICON[c] + ' ' + nowC[c] + '</span>'; });
    S.hud.innerHTML = h;
    var rows = '', any = false;
    ['person', 'car', 'bus', 'truck', 'motorcyclist', 'cyclist'].forEach(function (c) {
      var n = S.counts[c] || 0; if (!n) return; any = true;
      rows += '<div class="ai-row"><i style="background:' + COL[c] + '"></i>' + ICON[c] + ' ' + T(c) + '<b>' + n + '</b>' + (el > 60 ? '<span>' + Math.round(n * 3600 / el).toLocaleString() + ' ' + T('perh') + '</span>' : '') + '</div>';
    });
    var dirs = Object.keys(S.dirs).map(function (d) { return d + ' ' + S.dirs[d]; }).join(' · ');
    var mm = Math.floor(el / 60), ss = Math.floor(el % 60);
    S.stats.innerHTML = '<div class="ai-h">' + T('crossed') + ' · ' + T('elapsed') + ' ' + mm + ':' + (ss < 10 ? '0' : '') + ss + '</div>' + (any ? rows : '<div class="ai-row s">—</div>') +
      '<div class="ai-foot">' + T('now') + ' <b>' + tot + '</b> · ' + T('busiest') + ' <b>' + S.peak + '</b>' + (dirs ? ' · ' + T('dir') + ' ' + dirs : '') + '</div>';
    if (S.onStats) S.onStats({ counts: S.counts, now: nowC, elapsed: el, dirs: S.dirs });
  }

  // ---- main loop -----------------------------------------------------------------------------------
  function loop() {
    if (!S) return;
    var m = S.media, ready = S.isVideo ? (m.readyState >= 2 && m.videoWidth) : (m.complete && m.naturalWidth);
    if (!ready || S.busy || (S.isVideo && m.paused && m.currentTime === S.lastT)) { S.timer = setTimeout(loop, 200); return; }
    var vw = S.isVideo ? m.videoWidth : m.naturalWidth, vh = S.isVideo ? m.videoHeight : m.naturalHeight, sc = Math.min(1, 1280 / vw);
    S.W = Math.round(vw * sc); S.H = Math.round(vh * sc);
    if (!S.isVideo && S.lastSrc === m.src) { S.timer = setTimeout(loop, 500); return; }
    var t = now(); S.busy = true; S.lastT = m.currentTime; S.lastSrc = m.src;
    var t0 = performance.now();
    detectAll(S.model, m, S.W, S.H, S.opt.deep && vw >= 480).then(function (dets) {
      if (!S) return;
      if (!S.isVideo) S.tracks = [];
      track(dets, t);
      var dt = (performance.now() - t0) / 1000; S.fps = S.fps ? S.fps * 0.8 + 0.2 / Math.max(dt, 0.05) : 1 / Math.max(dt, 0.05);
      S.busy = false; S.timer = setTimeout(loop, 30);
    }).catch(function (e) {
      if (!S) return; S.busy = false;
      if (String(e).indexOf('SecurityError') >= 0 || String(e).indexOf('tainted') >= 0) { S.hud.innerHTML = T('noAI'); return; }
      S.timer = setTimeout(loop, 1000);
    });
  }

  function controls() {
    var c = S.ctl, o = S.opt;
    var btn = function (k, label) { return '<button data-k="' + k + '" class="' + (o[k] ? 'on' : '') + '">' + label + '</button>'; };
    c.innerHTML = btn('boxes', T('boxes')) + btn('trails', T('trails')) + btn('heat', T('heat')) + btn('deep', T('deep')) +
      '<button data-k="flip">↻ ' + T('flip') + '</button><button data-k="place">📍 ' + T('line') + '</button><button data-k="fs">⛶ ' + T('fs') + '</button>';
    c.querySelectorAll('button').forEach(function (b) {
      b.onclick = function () {
        var k = b.dataset.k;
        if (k === 'flip') { S.line.horiz = !S.line.horiz; S.line.pos = 0.55; resetCounts(); return; }
        if (k === 'place') { S.placing = true; S.ov.style.pointerEvents = 'auto'; S.ov.style.cursor = 'crosshair'; S.hud.innerHTML = T('setLine'); return; }
        if (k === 'fs') { var p = S.player; (p.requestFullscreen || p.webkitRequestFullscreen).call(p); return; }
        o[k] = !o[k]; b.classList.toggle('on', o[k]);
      };
    });
  }
  function resetCounts() { S.counts = {}; S.dirs = {}; S.t0 = performance.now(); S.peak = 0; S.tracks.forEach(function (tr) { tr.counted = false; tr.first = tr.pts[tr.pts.length - 1]; }); }

  function attach(media, player, opts) {
    detach(); opts = opts || {};
    var ov = document.createElement('canvas'); ov.className = 'ai-ov';
    var hd = document.createElement('div'); hd.className = 'ai-hud'; hd.textContent = (NAMES[opts.lang] || NAMES.en).loading;
    player.appendChild(ov); player.appendChild(hd);
    var stats = opts.statsEl || document.createElement('div'), ctl = opts.controlsEl || document.createElement('div');
    stats.className = 'ai-stats'; ctl.className = 'ai-ctl';
    var GW = 32, GH = 18, heat = []; for (var i = 0; i < GH; i++) { heat.push(new Array(GW).fill(0)); }
    S = { media: media, player: player, ov: ov, hud: hd, stats: stats, ctl: ctl, lang: opts.lang || 'en', onStats: opts.onStats,
      isVideo: media.tagName === 'VIDEO', cv: document.createElement('canvas'), tiles: [0, 1, 2, 3].map(function () { return document.createElement('canvas'); }),
      tracks: [], counts: {}, dirs: {}, fps: 0, peak: 0, t0: performance.now(), line: { horiz: true, pos: 0.55 }, heat: heat, GW: GW, GH: GH,
      opt: { boxes: true, trails: true, heat: false, deep: true } };
    controls();
    ov.onclick = function (e) {
      if (!S.placing || !S.W) return; var r = contentRect(), b = ov.getBoundingClientRect();
      var x = (e.clientX - b.left - r.x) / r.s, y = (e.clientY - b.top - r.y) / r.s;
      S.line.pos = Math.max(0.05, Math.min(0.95, S.line.horiz ? y / S.H : x / S.W)); S.placing = false; ov.style.pointerEvents = 'none'; ov.style.cursor = ''; resetCounts();
    };
    S.raf = requestAnimationFrame(draw);
    S.hudTimer = setInterval(hud, 500);
    var mine = S;
    getModel().then(function (m) { if (S !== mine) return; S.model = m; loop(); })
      .catch(function () { if (S === mine) hd.textContent = T('noAI'); });
  }
  function detach() {
    if (!S) return;
    cancelAnimationFrame(S.raf); clearTimeout(S.timer); clearInterval(S.hudTimer);
    S.ov.remove(); S.hud.remove(); S.stats.innerHTML = ''; S.ctl.innerHTML = '';
    S = null;
  }
  function setLang(l) { if (S) { S.lang = l; controls(); } }
  window.LiveAI = { attach: attach, detach: detach, setLang: setLang, preload: getModel };
})();
