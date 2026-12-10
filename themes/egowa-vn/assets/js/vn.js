/* egowa-vn: 설정(시간대·효과·날씨·대사 속도), 타이틀 대사, 글 목록 검색, 글 읽기 도우미 */
(() => {
  const $ = (q, r = document) => r.querySelector(q), $$ = (q, r = document) => [...r.querySelectorAll(q)];
  const root = document.documentElement, body = document.body, view = body.dataset.view;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const toast = t => { const e = $('#toast'); if (!e) return; e.textContent = t; e.classList.add('on'); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove('on'), 2000); };
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- settings ---------- */
  const S = window.__vn.S;
  const save = () => { try { localStorage.setItem('egowa-vn', JSON.stringify(S)); } catch (e) {} };
  const curTime = window.__vn.curTime;
  const SPEED = { slow: 55, mid: 28, fast: 12, instant: 0 };

  function loadCg() {
    const t = root.dataset.time;
    $$('.cg[data-k="' + t + '"] img[data-src]').forEach(im => {
      if (im.dataset.srcset) im.srcset = im.dataset.srcset;
      im.src = im.dataset.src; im.removeAttribute('data-src');
    });
  }
  function applySettings() {
    root.dataset.time = curTime();
    root.classList.toggle('fx-on', S.fx === 'on');
    $$('.seg').forEach(g => $$('button', g).forEach(b => b.setAttribute('aria-pressed', S[g.dataset.opt] === b.dataset.v)));
    loadCg(); fx.reset();
  }

  /* ---------- effects canvas (빛 입자, 꽃잎, 비) ---------- */
  const fx = (() => {
    const cv = $('#fx'); if (!cv || view === 'post') return { reset() {} };
    const cx = cv.getContext('2d'); let W = 0, H = 0, P = [], raf = 0;
    const size = () => { const dpr = Math.min(devicePixelRatio || 1, 2); W = cv.clientWidth; H = cv.clientHeight; cv.width = W * dpr; cv.height = H * dpr; cx.setTransform(dpr, 0, 0, dpr, 0, 0); };
    const mk = (w, init) => {
      const r = Math.random;
      if (w === 'rain') return { x: r() * W * 1.2, y: init ? r() * H : -20, l: 10 + r() * 18, v: 9 + r() * 7, a: .15 + r() * .25 };
      if (w === 'petal') return { x: r() * W, y: init ? r() * H : -12, s: 4 + r() * 5, v: .5 + r() * .9, dx: .3 + r() * .8, rot: r() * 6.3, vr: (r() - .5) * .05, ph: r() * 6.3 };
      return { x: r() * W, y: init ? r() * H : H + 10, s: 1 + r() * 2.6, v: .15 + r() * .35, ph: r() * 6.3, a: .3 + r() * .5 };
    };
    const N = () => ({ rain: Math.round(W / 9), petal: Math.round(W / 45), light: Math.round(W / 28) }[S.wx] || 0);
    function reset() { cancelAnimationFrame(raf); size(); cx.clearRect(0, 0, W, H); P = []; if (S.fx !== 'on' || S.wx === 'none' || reduce) return; for (let i = 0; i < N(); i++) P.push(mk(S.wx, true)); loop(); }
    function loop() {
      cx.clearRect(0, 0, W, H); const t = performance.now() / 1000, w = S.wx, tm = root.dataset.time, night = tm === 'night';
      for (let i = 0; i < P.length; i++) {
        const p = P[i];
        if (w === 'rain') { p.x -= p.v * .18; p.y += p.v; cx.strokeStyle = night ? `rgba(170,200,255,${p.a})` : `rgba(255,255,255,${p.a + .1})`; cx.lineWidth = 1; cx.beginPath(); cx.moveTo(p.x, p.y); cx.lineTo(p.x - p.l * .18, p.y + p.l); cx.stroke(); if (p.y > H) P[i] = mk(w); }
        else if (w === 'petal') { p.y += p.v; p.x += p.dx + Math.sin(t + p.ph) * .4; p.rot += p.vr; cx.save(); cx.translate(p.x, p.y); cx.rotate(p.rot); cx.scale(1, .55 + .45 * Math.sin(t * 2 + p.ph)); cx.fillStyle = night ? 'rgba(255,205,225,.55)' : 'rgba(255,196,214,.85)'; cx.beginPath(); cx.ellipse(0, 0, p.s, p.s * .62, 0, 0, 6.29); cx.fill(); cx.restore(); if (p.y > H + 12 || p.x > W + 12) P[i] = mk(w); }
        else { p.y -= p.v; p.x += Math.sin(t * .6 + p.ph) * .25; const a = p.a * (.6 + .4 * Math.sin(t * 1.7 + p.ph)); const g = cx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.s * 4); const c = night ? '190,220,255' : tm === 'dusk' ? '255,225,180' : '255,255,255'; g.addColorStop(0, `rgba(${c},${a})`); g.addColorStop(1, `rgba(${c},0)`); cx.fillStyle = g; cx.beginPath(); cx.arc(p.x, p.y, p.s * 4, 0, 6.29); cx.fill(); if (p.y < -10) P[i] = mk(w); }
      }
      raf = requestAnimationFrame(loop);
    }
    new ResizeObserver(() => reset()).observe(cv);
    document.addEventListener('visibilitychange', () => { if (document.hidden) cancelAnimationFrame(raf); else reset(); });
    return { reset };
  })();

  /* ---------- settings dialog ---------- */
  const ov = $('#ov'); let lastFocus = null;
  const openCfg = () => { lastFocus = document.activeElement; ov.classList.add('on'); $('#cfgx').focus(); };
  const closeCfg = () => { ov.classList.remove('on'); if (lastFocus) lastFocus.focus(); };
  document.addEventListener('click', e => {
    if (e.target === ov) return closeCfg();
    const t = e.target.closest('button'); if (!t) return;
    if (t.hasAttribute('data-cfg')) { e.stopPropagation(); return openCfg(); }
    if (t.id === 'cfgx') return closeCfg();
    const seg = t.closest('.seg');
    if (seg && t.dataset.v) { S[seg.dataset.opt] = t.dataset.v; save(); applySettings(); if (view === 'title') dlg.instant(); return; }
    if (t.hasAttribute('data-copy')) {
      const c = t.closest('.code').querySelector('pre code, pre').textContent.replace(/\n$/, '');
      navigator.clipboard.writeText(c).then(() => { t.textContent = '복사됨'; setTimeout(() => t.textContent = '복사', 1500); }, () => toast('복사가 막혔어요. 직접 선택해 주세요'));
    }
  });
  document.addEventListener('keydown', e => {
    if (!ov.classList.contains('on')) return;
    if (e.key === 'Escape') return closeCfg();
    if (e.key === 'Tab') { const f = $$('button', ov); const i = f.indexOf(document.activeElement); if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); } }
  });
  setInterval(() => { if (S.time === 'auto' && root.dataset.time !== curTime()) applySettings(); }, 60000);

  /* ---------- title screen dialogue ---------- */
  const dlg = (() => {
    const data = $('#vn-lines'); if (!data) return { instant() {} };
    const L = JSON.parse(data.textContent), greet = L.greet, lines = () => L.lines.map((l, i) => i === 0 ? { ...l, t: greet[root.dataset.time] + ' ' + l.t } : l);
    const sprite = $('#sprite img'), faces = L.faces;
    Object.values(faces).forEach(u => { const i = new Image(); i.src = u; });
    const cur = { i: 0, typing: false, timer: 0, auto: false, autoT: 0 };
    const say = $('#say'), nxt = $('#nxt'), ch = $('#choices');
    const face = f => { const u = faces[f] || faces.default; if (sprite && !sprite.src.endsWith(u)) { sprite.style.opacity = .2; sprite.src = u; requestAnimationFrame(() => sprite.style.opacity = 1); } };
    function show(i, speed = SPEED[S.speed]) {
      const all = lines(); cur.i = i; const l = all[i]; if (!l) return;
      face(l.f); ch.hidden = true; nxt.hidden = false; clearInterval(cur.timer);
      const finish = () => {
        clearInterval(cur.timer); cur.typing = false; say.innerHTML = l.t;
        if (l.last) { nxt.hidden = true; ch.hidden = false; }
        clearTimeout(cur.autoT); if (cur.auto && !l.last) cur.autoT = setTimeout(advance, 2200);
      };
      if (!speed || reduce) return finish();
      const tmp = document.createElement('div'); tmp.innerHTML = l.t; const plain = tmp.textContent;
      let n = 0; cur.typing = true; say.textContent = '';
      cur.timer = setInterval(() => { n++; say.textContent = plain.slice(0, n); if (n >= plain.length) finish(); }, speed);
    }
    function advance() { if (cur.typing) return show(cur.i, 0); const all = lines(); if (all[cur.i].last) return; show(Math.min(cur.i + 1, all.length - 1)); }
    const box = $('#box');
    box.addEventListener('click', e => { if (e.target.closest('button,a')) return; advance(); });
    box.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target === box) { e.preventDefault(); advance(); } });
    $('#auto').addEventListener('click', e => { cur.auto = !cur.auto; e.currentTarget.setAttribute('aria-pressed', cur.auto); clearTimeout(cur.autoT); if (cur.auto && !cur.typing) cur.autoT = setTimeout(advance, 800); });
    $('#skip').addEventListener('click', () => show(lines().length - 1, 0));
    show(0);
    return { instant: () => show(cur.i, 0) };
  })();

  /* ---------- post list: search + tag filter ---------- */
  const slots = $('#slots');
  if (slots) {
    const q = $('#q'), say = $('#listsay'), items = $$('.slot', slots), empty = $('#empty');
    let tag = decodeURIComponent(location.hash.slice(1)) || '';
    const chips = $$('#chips .chip');
    if (tag && !chips.some(c => c.dataset.tag === tag)) tag = '';
    function render() {
      const s = (q ? q.value : '').trim().toLowerCase(); let n = 0;
      items.forEach(it => { const tags = JSON.parse(it.dataset.tags || '[]'); const ok = (!tag || tags.includes(tag)) && (!s || it.dataset.q.toLowerCase().includes(s)); it.hidden = !ok; if (ok) n++; });
      chips.forEach(c => c.setAttribute('aria-pressed', (c.dataset.tag || '') === tag));
      empty.hidden = n > 0;
      if (say) say.textContent = s ? `"${s}"로 찾은 기록이 ${n}개예요.` : tag ? `#${tag} 기록만 모았어요. ${n}개예요.` : say.dataset.def;
    }
    chips.forEach(c => c.addEventListener('click', e => { if (c.dataset.tag === undefined) return; e.preventDefault(); tag = c.dataset.tag; history.replaceState(null, '', tag ? '#' + encodeURIComponent(tag) : location.pathname); render(); }));
    if (q) q.addEventListener('input', render);
    render();
  }

  /* ---------- post: reading progress + toc highlight ---------- */
  if (view === 'post') {
    const prog = $('#prog'), heads = $$('.prose h2[id], .prose h3[id], .prose h1[id]'), links = $$('.toc a');
    const onScroll = () => {
      const d = root; prog.style.width = (d.scrollTop / Math.max(1, d.scrollHeight - innerHeight) * 100).toFixed(1) + '%';
      let on = null; for (const h of heads) { if (h.getBoundingClientRect().top < 140) on = h.id; else break; }
      links.forEach(a => a.classList.toggle('on', decodeURIComponent(a.hash.slice(1)) === on));
    };
    addEventListener('scroll', onScroll, { passive: true }); onScroll();
  }

  applySettings();
})();
