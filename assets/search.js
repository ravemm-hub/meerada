/* Search AI — the engine behind index.html and search.html: known questions answer from the
   published measurements, new ones run live on the API; the claim form starts the free month. */
(function(){
  var API = 'https://app.meerada.app/api';
  var SB_URL = 'https://vytkiwibuohtcmjmslkh.supabase.co', SB_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InZ5dGtpd2lidW9odGNtam1zbGtoIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzUzODIwNDUsImV4cCI6MjA5MDk1ODA0NX0.jgggUmp5stzW-9QKLjtrVJdQE4MBbKaFLuySZjgi-ds';
  var $ = function(id){ return document.getElementById(id); };
  var esc = function(s){ return String(s==null?'':s).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); };
  var heb = function(s){ return /[֐-׿]/.test(s); };
  var index = null, current = null;
  fetch('s/index.json', { cache: 'no-cache' }).then(function(r){ return r.json(); }).then(function(d){ index = d.queries || []; var FEATURED = ['ldn-immigration', 'sin-wealth', 'ber-derm']; var ex = FEATURED.map(function(id){ return index.filter(function(q){ return q.id === id; })[0]; }).filter(Boolean).map(function(q){ var LABEL = { immigration: 'Immigration law', wealth: 'Wealth management', derm: 'Dermatology clinic' }; return '<a href="#" data-q="'+esc(q.text)+'">'+esc(LABEL[q.category] || q.category)+' · '+esc(q.city)+'</a>'; }).join(''); $('hint').innerHTML = 'Try: '+ex; }).catch(function(){ index = []; });
  $('hint').addEventListener('click', function(e){ var a = e.target.closest('a[data-q]'); if (!a) return; e.preventDefault(); $('q').value = a.getAttribute('data-q'); go(); });

  function tokens(s){ return s.toLowerCase().replace(/[^\w֐-׿ ]+/g,' ').split(/\s+/).filter(function(t){ return t.length > 2; }); }
  function labMatch(q){
    if (!index || !index.length) return null;
    var qt = tokens(q), best = null, bs = 0;
    index.forEach(function(e){
      var et = tokens(e.text + ' ' + e.city + ' ' + e.category), hit = 0;
      qt.forEach(function(t){ if (et.indexOf(t) >= 0) hit++; });
      var score = qt.length ? hit / qt.length : 0;
      if (score > bs) { bs = score; best = e; }
    });
    return bs >= 0.6 ? best : null;
  }
  function stars(r){ return r.rating == null ? '' : '<span class="g-rating">'+r.rating+'★ ('+(r.reviews||0)+')</span>'; }
  function googleCol(d){
    var c = d.comparison;
    if (!c) return '<div class="col google"><h2>What Google shows</h2><p class="s">Not recorded yet for this question.</p></div>';
    var rows = c.both.concat(c.google_only).sort(function(a,b){ return a.google_rank-b.google_rank; }).map(function(r){
      var tag = r.ai_rank ? '<span class="tag on">AI #'+r.ai_rank+' · '+r.named_runs+'/'+r.runs+'</span>' : '<span class="tag off">invisible to AI · 0/'+r.runs+'</span>';
      return '<li><div class="rank">'+r.google_rank+'</div><div class="body"><div class="name">'+esc(r.name)+' '+stars(r)+'</div>'+tag+'</div></li>';
    }).join('');
    return '<div class="col google"><h2>What Google shows</h2><div class="meta">'+esc(c.google_label)+' · \u201c'+esc(c.google_query)+'\u201d</div><ol class="results g">'+rows+'</ol></div>';
  }
  function gapBlock(d){
    var c = d.comparison; if (!c) return '';
    var inv = c.google_only || [];
    var gap = inv.length ? '<b>'+inv.length+' of Google\'s top '+c.google_count+'</b> never appear in any AI answer ('+c.runs+' runs).' : 'Every one of Google\'s top '+c.google_count+' is named by at least one engine.';
    var cards = inv.slice(0, 5).map(function(b){
      return '<div class="lift"><div class="lift-head"><b>'+esc(b.name)+'</b> '+stars(b)+' <span class="s">Google #'+b.google_rank+' · AI 0/'+b.runs+'</span></div>'+(b.quality === false ? '<div class="bar-note">Below the quality bar — not promoted.</div>' : '')+'<ol class="steps">'+(b.lift||[]).map(function(x){ return '<li>'+esc(x)+'</li>'; }).join('')+'</ol><a class="cta" href="#claim" data-business="'+esc(b.name)+'">Lift this business →</a></div>';
    }).join('');
    return '<div class="gap"><h2>The gap</h2><p>'+gap+' The engines for this question cite '+esc((c.cited_families||[]).join(', ') || 'the business sites')+'; a business that is not on those pages is not in the answer, however well it ranks on Google.</p>'+cards+'</div>';
  }
  function render(d, note){
    current = d;
    var rtl = heb(d.query || d.text || '') ? ' dir="rtl"' : '';
    var top = d.results && d.results.length ? d.results[0].score : 1;
    var labels = d.engine_labels || {};
    var rows = (d.results || []).map(function(r, i){
      var chips = Object.keys(r.engines || {}).map(function(e){ var v = r.engines[e]; return '<span class="chip'+(v.named?' on':'')+'">'+esc(labels[e]||e)+' '+v.named+'/'+v.runs+'</span>'; }).join('');
      return '<li><div class="rank">'+(i+1)+'</div><div class="body"><div class="name">'+esc(r.name)+'</div><div class="bar"><span style="width:'+Math.max(4, Math.round(100*r.score/Math.max(0.0001, top)))+'%"></span></div><div class="chips">'+chips+'</div><div class="src">cited sources: '+esc((r.sources||[]).join(', ') || '—')+' · best position '+esc(r.best_position)+'</div></div></li>';
    }).join('');
    var engines = Object.keys(d.engines || {}).map(function(e){ return (labels[e]||e)+' ×'+d.engines[e]; }).join(', ');
    var errs = d.errors && Object.keys(d.errors).length ? '<div class="s">Not answering right now: '+Object.keys(d.errors).join(', ')+'</div>' : '';
    var qq = encodeURIComponent(d.query || d.text || '');
    var openin = '<div class="openin"><span>Continue in</span><a href="https://chatgpt.com/?q='+qq+'" target="_blank" rel="noopener">ChatGPT</a><a href="https://claude.ai/new?q='+qq+'" target="_blank" rel="noopener">Claude</a><a href="https://www.perplexity.ai/search?q='+qq+'" target="_blank" rel="noopener">Perplexity</a><a href="https://gemini.google.com/app" target="_blank" rel="noopener">Gemini</a><a href="https://www.google.com/search?q='+qq+'" target="_blank" rel="noopener" class="old">old Google</a></div>';
    var nEng = Object.keys(d.engines || {}).length, top = (d.results || [])[0];
    var agreeN = top && top.engines ? Object.keys(top.engines).filter(function(e){ return top.engines[e].named > 0; }).length : 0;
    var agree = !top ? '' : agreeN >= 2 && agreeN === nEng ? '<div class="agree on">All '+nEng+' engines agree on #1: '+esc(top.name)+'</div>' : agreeN >= 2 ? '<div class="agree">'+agreeN+' of '+nEng+' engines name '+esc(top.name)+' — the rest differ</div>' : '<div class="agree off">The engines do not agree — no option is named by more than one engine. An open field.</div>';
    var byEngine = Object.keys(d.engines || {}).map(function(e){
      var mine = (d.results || []).filter(function(r){ return r.engines && r.engines[e] && r.engines[e].named > 0; }).sort(function(a, b){ return (b.engines[e].named - a.engines[e].named) || ((a.engines[e].best_position || 99) - (b.engines[e].best_position || 99)); }).slice(0, 6);
      return '<div class="eng-col"><h3>'+esc(labels[e]||e)+' <span class="s">'+d.engines[e]+' answers</span></h3><ol>'+(mine.map(function(r){ return '<li>'+esc(r.name)+' <span class="s">'+r.engines[e].named+'/'+r.engines[e].runs+'</span></li>'; }).join('') || '<li class="s">named no specific option</li>')+'</ol></div>';
    }).join('');
    var engineBlock = byEngine ? '<div class="byengine"><h2>Each engine on its own</h2><div class="eng-grid">'+byEngine+'</div></div>' : '';
    $('out').innerHTML = '<h2'+rtl+'>'+esc(d.query || d.text)+'</h2><div class="meta">'+esc(note)+' · '+(d.runs||0)+' answers · '+esc(engines)+(d.last_asked ? ' · last asked '+esc(String(d.last_asked).slice(0,10)) : '')+(d.matched ? ' · <a href="s/'+esc(d.matched)+'.html">permanent page</a>' : '')+'</div>'+agree+openin+errs
      + '<div class="cols"><div class="col ai"><h2>What the AI engines show</h2><ol class="results"'+rtl+'>'+(rows || '<li class="none">The engines named no specific option for this question.</li>')+'</ol></div>'+googleCol(d)+'</div>'+engineBlock+gapBlock(d);
    $('claim').style.display = '';
    $('claimTitle').textContent = rows ? 'Is your business here?' : 'Your business is not here — nobody is.';
    $('status').textContent = '';
  }
  function unavailable(reason){
    $('out').innerHTML = '<div class="snapshot">We have not measured this question yet'+(reason ? ' ('+esc(reason)+')' : '')+'. Leave your details below and we will run it and send you the result.</div>';
    $('claim').style.display = ''; $('claimTitle').textContent = 'Get this question measured for your business'; $('status').textContent = '';
    current = { query: $('q').value, results: [], unmeasured: true };
  }
  function go(){
    var q = $('q').value.trim(); if (q.length < 2) return;
    history.replaceState(null, '', location.pathname+'?q='+encodeURIComponent(q));
    var th = document.getElementById('theatre'); if (th) th.style.display = 'none';
    var hero = document.getElementById('herocopy'); if (hero) hero.classList.add('compact');
    var m = labMatch(q);
    if (m) {
      $('status').innerHTML = '<span class="spin"></span>loading the measured answers…';
      fetch('s/'+encodeURIComponent(m.id)+'.json', { cache: 'no-cache' }).then(function(r){ return r.json(); }).then(function(d){ d.query = d.text; d.matched = d.id; render(d, 'measured repeatedly by the lab'); }).catch(function(){ live(q); });
    } else { live(q); }
  }
  function live(q){
    $('status').innerHTML = '<span class="spin"></span>asking the engines live — 15 to 30 seconds…';
    var ctrl = new AbortController(); var t = setTimeout(function(){ ctrl.abort(); }, 45000);
    fetch(API+'/search?q='+encodeURIComponent(q), { signal: ctrl.signal }).then(function(r){ return r.json(); }).then(function(d){
      clearTimeout(t);
      if (d.source === 'unavailable') return unavailable(d.reason);
      render(d, d.source === 'cache' ? 'measured recently' : d.source === 'lab' ? 'measured repeatedly by the lab' : 'asked live just now');
    }).catch(function(){ clearTimeout(t); unavailable('the live service did not answer'); });
  }
  $('f').addEventListener('submit', function(e){ e.preventDefault(); go(); });
  $('out').addEventListener('click', function(e){ var a = e.target.closest('a[data-business]'); if (!a) return; e.preventDefault(); document.querySelector('#cf [name=business]').value = a.getAttribute('data-business'); $('claimTitle').textContent = 'Lift '+a.getAttribute('data-business')+' into the AI answers'; $('claim').scrollIntoView({ behavior: 'smooth' }); });
  var p = new URLSearchParams(location.search); if (p.get('q')) { $('q').value = p.get('q'); setTimeout(go, 300); }
  if (p.get('business')) { document.querySelector('#cf [name=business]').value = p.get('business'); setTimeout(function(){ $('claim').scrollIntoView({ behavior: 'smooth' }); }, 1800); }

  $('cf').addEventListener('submit', function(e){
    e.preventDefault();
    var fd = new FormData(e.target); var row = {
      kind: current && current.unmeasured ? 'request' : 'claim', query: current ? (current.query || current.text || $('q').value) : $('q').value,
      business: fd.get('business'), website: fd.get('website'), phone: fd.get('phone'), contact: fd.get('contact'),
      lang: heb($('q').value) ? 'he' : 'en', page: location.href.slice(0, 300), user_agent: navigator.userAgent.slice(0, 200)
    };
    $('cmsg').innerHTML = '<span class="spin"></span>saving…';
    fetch(SB_URL+'/rest/v1/search_claims', { method: 'POST', headers: { 'apikey': SB_KEY, 'Authorization': 'Bearer '+SB_KEY, 'Content-Type': 'application/json', 'Prefer': 'return=minimal' }, body: JSON.stringify(row) })
      .then(function(r){ if (!r.ok) throw new Error('save failed '+r.status); snapshot(row); })
      .catch(function(err){ $('cmsg').innerHTML = '<span class="err">Could not save ('+esc(err.message)+'). Write to hello@meerada.app and we will do it by hand.</span>'; });
  });
  function snapshot(row){
    var name = (row.business || '').toLowerCase(); var hits = [];
    (current && current.results || []).forEach(function(r, i){ var n = r.name.toLowerCase(); if (name && (n.indexOf(name) >= 0 || name.indexOf(n) >= 0)) hits.push({ pos: i+1, r: r }); });
    var html = '<div class="snapshot"><b>Saved.</b> ';
    if (hits.length) { var h = hits[0]; html += 'Good news: the engines already name <b>'+esc(h.r.name)+'</b> at position '+h.pos+' for this question ('+h.r.named_runs+' of '+h.r.runs+' runs). The report will show how to make that consistent.'; }
    else if (current && current.unmeasured) { html += 'We will run this question on the engines and send you what they show, and where you stand.'; }
    else { html += 'For this question the engines did not name <b>'+esc(row.business)+'</b> in any of '+(current ? current.runs : 0)+' runs. That is the gap the report is about: what the named options have that you do not (a readable site, prices, listings the engines read, mentions on pages they cite).'; }
    html += '</div>';
    if (row.website) {
      html += '<div class="status" id="audStatus"><span class="spin"></span>checking your site the way an engine would…</div><div id="aud"></div>';
      $('cmsg').innerHTML = html;
      fetch(API+'/audit?url='+encodeURIComponent(row.website)+'&name='+encodeURIComponent(row.business)).then(function(r){ return r.json(); }).then(function(a){
        $('audStatus').textContent = '';
        var fixes = (a.fixes || []).slice(0, 6).map(function(f){ return '<li>'+esc(f)+'</li>'; }).join('');
        $('aud').innerHTML = '<div class="snapshot"><b>Site readability score: '+a.score+'/100</b> <span class="s">(heuristic, '+esc(a.grade)+')</span>'+(fixes ? '<ol class="fixes">'+fixes+'</ol>' : '<div class="ok">Nothing obvious to fix on the site itself.</div>')+'<div class="s">The full report adds what the engines read for your category and the off-site steps. We send it to the number you left.</div></div>';
      }).catch(function(){ $('audStatus').innerHTML = '<span class="s">Site check will be in the report (the live checker is not reachable right now).</span>'; });
    } else { $('cmsg').innerHTML = html; }
    if (current && current.matched) {
      var fb = document.createElement('div'); fb.className = 'snapshot'; fb.innerHTML = '<span class="spin"></span>reading the pages the engines cite for this question…'; $('cmsg').appendChild(fb);
      fetch(API+'/presence?q='+encodeURIComponent(current.query || current.text || '')+'&business='+encodeURIComponent(row.business || '')+'&website='+encodeURIComponent(row.website || '')).then(function(r){ return r.json(); }).then(function(p){
        if (!p || !p.pages) { fb.remove(); return; }
        var fix = (p.fix_first || []).map(function(f){ return '<li><b>'+esc(f.host)+'</b> <span class="s">cited '+f.weight+'x</span> — '+esc(f.action)+'</li>'; }).join('');
        fb.innerHTML = '<b>Where the engines read for this question:</b> '+esc(row.business)+' is on '+p.present_on+' of '+p.checked+' pages they cite · Google Maps: '+(p.google_maps_rank ? 'listed #'+p.google_maps_rank : 'not in the recorded list')+'.'+(fix ? '<div class="s" style="margin-top:.4rem">Fix first</div><ol class="steps">'+fix+'</ol>' : '<div class="ok">Present on every page we could read.</div>');
      }).catch(function(){ fb.remove(); });
    }
  }
})();
