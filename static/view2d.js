// view2d.js - the 2D view: helpers are cards on a dotted canvas, curved wires show who hands work to whom.
// Plain DOM + SVG and no draw loop: when nothing happens, nothing is redrawn.
const W = 214, H = 116, GX = 62, GY = 20;
const COLS = [['scout', 'planner', 'librarian'], ['director'], ['scripter', 'ui', 'modeler', 'gamepass', 'economy'],
              ['artist', 'vfx', 'sound', 'cinematic'], ['critic', 'bugtester', 'playtester', 'security']];
const FEEDS = { scout: 'planner', librarian: 'planner', planner: 'director' };   // everyone else gets work from the Director
const NS = 'http://www.w3.org/2000/svg';
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const clean = s => String(s || '').replace(/^\s*\[[^\]]*\]\s*/, '').replace(/^DONE:\s*/, '').replace(/[*`#]/g, '').replace(/\s+/g, ' ').trim();

export function createView2d(host, { onAgentClick, onCursor, insets }) {
  host.innerHTML = `<div class="fplane"><svg class="wires" aria-hidden="true"></svg></div>
    <div class="fzoom" role="group" aria-label="Canvas zoom"><button type="button" data-z="in" aria-label="Zoom in">+</button>
      <button type="button" data-z="out" aria-label="Zoom out">−</button><button type="button" data-z="fit" aria-label="Show every helper">
      <svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button></div>`;
  const plane = host.querySelector('.fplane'), svg = host.querySelector('.wires');
  const nodes = {}, wires = {}, cursors = {};
  let cam = { x: 0, y: 0, k: 1 }, tall = null, moved = false, box = { w: 0, h: 0 }, on = false, company = false;

  const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };
  function apply() {
    plane.style.transform = `translate(${cam.x.toFixed(1)}px,${cam.y.toFixed(1)}px) scale(${cam.k.toFixed(4)})`;
    const g = 26 * cam.k * (cam.k < 0.6 ? 2 : 1);
    host.style.backgroundSize = `${g}px ${g}px`; host.style.backgroundPosition = `${cam.x}px ${cam.y}px`;
  }

  // ---------- places ----------
  function layout() {
    tall = innerWidth < 700;
    const known = new Set(COLS.flat()), extra = Object.keys(nodes).filter(id => !known.has(id));
    const put = (id, x, y) => { const n = nodes[id]; if (!n) return; n.x = x; n.y = y; n.el.style.transform = `translate(${x}px,${y}px)`; };
    if (tall) {   // phone: Planner and Director on top, then two columns you scroll through
      const rest = [...COLS[0].filter(i => i !== 'planner'), ...COLS.slice(2).flat(), ...extra].filter(id => nodes[id]);
      const w = W + 22;
      put('planner', 0, 0); put('director', w, 0);
      rest.forEach((id, i) => put(id, (i % 2) * w, (1 + (i >> 1)) * (H + 26)));
      box = { w: W * 2 + 22, h: (1 + Math.ceil(rest.length / 2)) * (H + 26) - 26 };
    } else {
      const cols = COLS.map((c, i) => [...c, ...(i === 2 ? extra : [])].filter(id => nodes[id]));
      const most = Math.max(...cols.map(c => c.length)), full = most * (H + GY) - GY;
      cols.forEach((c, i) => c.forEach((id, j) => put(id, i * (W + GX), (full - (c.length * (H + GY) - GY)) / 2 + j * (H + GY))));
      box = { w: cols.length * (W + GX) - GX, h: full };
    }
    for (const w of Object.values(wires)) route(w);
  }
  function route(w) {
    const a = nodes[w.a], b = nodes[w.b];
    let p;
    if (tall || Math.abs(a.x - b.x) < W) {   // above / below each other
      const down = b.y >= a.y, x1 = a.x + W / 2, y1 = a.y + (down ? H : 0), x2 = b.x + W / 2, y2 = b.y + (down ? 0 : H);
      const d = Math.max(26, Math.abs(y2 - y1) / 2) * (down ? 1 : -1);
      p = `M${x1} ${y1}C${x1} ${y1 + d} ${x2} ${y2 - d} ${x2} ${y2}`;
      if (a.y === b.y) p = `M${a.x < b.x ? a.x + W : a.x} ${a.y + H / 2}L${a.x < b.x ? b.x : b.x + W} ${b.y + H / 2}`;
    } else {
      const right = b.x > a.x, x1 = a.x + (right ? W : 0), y1 = a.y + H / 2, x2 = b.x + (right ? 0 : W), y2 = b.y + H / 2;
      const d = Math.max(34, Math.min(120, Math.abs(x2 - x1) / 2)) * (right ? 1 : -1);
      p = `M${x1} ${y1}C${x1 + d} ${y1} ${x2 - d} ${y2} ${x2} ${y2}`;
    }
    w.path.setAttribute('d', p);
  }
  function wire(a, b, always) {
    const key = `${a}>${b}`;
    if (wires[key]) return wires[key];
    const path = document.createElementNS(NS, 'path');
    svg.append(path);
    const w = wires[key] = { a, b, path, always, off: 0 };
    route(w);
    return w;
  }

  // ---------- camera ----------
  const room = () => { const i = insets(); return { l: i.left, t: i.top, w: Math.max(120, innerWidth - i.left - i.right), h: Math.max(120, innerHeight - i.top - i.bottom) }; };
  function fit(all) {
    const r = room();
    if (tall) { const k = all ? Math.min(r.w / box.w, r.h / box.h) : r.w / box.w; cam = { k, x: r.l + (r.w - box.w * k) / 2, y: r.t }; }
    else { const k = clamp(Math.min(r.w / box.w, r.h / box.h), 0.3, 1.15); cam = { k, x: r.l + (r.w - box.w * k) / 2, y: r.t + (r.h - box.h * k) / 2 }; }
    moved = false; apply();
  }
  function hold() {   // never lose the cards: some of them always stay on screen
    cam.x = clamp(cam.x, 80 - box.w * cam.k, innerWidth - 80); cam.y = clamp(cam.y, 120 - box.h * cam.k, innerHeight - 120);
  }
  function zoom(f, cx = innerWidth / 2, cy = innerHeight / 2) {
    const k = clamp(cam.k * f, 0.25, 2.2), r = k / cam.k;
    cam = { k, x: cx - (cx - cam.x) * r, y: cy - (cy - cam.y) * r }; moved = true; hold(); apply();
  }
  function show(id) {   // slide just far enough that this card isn't hidden
    const n = nodes[id]; if (!n) return;
    const r = room(), x = cam.x + n.x * cam.k, y = cam.y + n.y * cam.k, w = W * cam.k, h = H * cam.k;
    const dx = x < r.l ? r.l - x : x + w > r.l + r.w ? r.l + r.w - x - w : 0, dy = y < r.t ? r.t - y : y + h > r.t + r.h ? r.t + r.h - y - h : 0;
    if (dx || dy) { cam.x += dx; cam.y += dy; moved = true; apply(); }
  }

  // drag to move, two fingers or the wheel to zoom, a tap opens the helper
  const pts = new Map(); let start = null, dragged = false;
  host.addEventListener('pointerdown', e => {
    if (e.button || e.target.closest('.fzoom')) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size === 1) { start = { x: e.clientX, y: e.clientY }; dragged = false; }
  });
  host.addEventListener('pointermove', e => {
    if (company && e.pointerType === 'mouse') cursorOut(e);
    const p = pts.get(e.pointerId); if (!p) return;
    const was = [...pts.values()].map(q => ({ ...q }));
    p.x = e.clientX; p.y = e.clientY;
    if (!dragged && Math.hypot(e.clientX - start.x, e.clientY - start.y) < 6 && pts.size === 1) return;
    if (!dragged) { dragged = true; host.classList.add('grab'); try { host.setPointerCapture(e.pointerId); } catch {} }
    const now = [...pts.values()], mid = a => ({ x: a.reduce((s, q) => s + q.x, 0) / a.length, y: a.reduce((s, q) => s + q.y, 0) / a.length });
    const a = mid(was), b = mid(now);
    cam.x += b.x - a.x; cam.y += b.y - a.y; moved = true;
    if (pts.size === 2) { const d = q => Math.hypot(q[0].x - q[1].x, q[0].y - q[1].y); zoom(d(now) / Math.max(1, d(was)), b.x, b.y); }
    hold(); apply();
  });
  const up = e => { pts.delete(e.pointerId); if (!pts.size) host.classList.remove('grab'); };
  host.addEventListener('pointerup', up); host.addEventListener('pointercancel', up);
  host.addEventListener('click', e => { if (dragged) { e.stopPropagation(); e.preventDefault(); dragged = false; } }, true);
  host.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(-clamp(e.deltaY, -120, 120) * 0.0022), e.clientX, e.clientY); }, { passive: false });
  host.querySelector('.fzoom').onclick = e => { const z = e.target.closest('button')?.dataset.z; if (z === 'fit') fit(true); else if (z) zoom(z === 'in' ? 1.2 : 1 / 1.2); };
  host.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const step = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
    if (step) { cam.x += step[0]; cam.y += step[1]; moved = true; hold(); apply(); }
    else if (e.key === '+' || e.key === '=') zoom(1.2); else if (e.key === '-') zoom(1 / 1.2); else if (e.key === '0') fit(true); else return;
    e.preventDefault();
  });
  addEventListener('resize', () => { if (!on) return; if (tall !== innerWidth < 700) { layout(); fit(); } else if (!moved) fit(); else { hold(); apply(); } });

  // ---------- helpers ----------
  function build(agents) {
    for (const a of agents) {
      const el = document.createElement('button');
      el.type = 'button'; el.className = 'node'; el.dataset.id = a.id; el.style.setProperty('--c', a.color);
      el.innerHTML = '<span class="nhead"><i class="nic" aria-hidden="true"></i><b></b><em class="nst">Idle</em></span><span class="ntask">No task right now</span><span class="nres"></span>';
      el.querySelector('.nic').textContent = a.emoji; el.querySelector('b').textContent = a.name;
      el.onclick = () => onAgentClick(a.id);
      el.onfocus = () => { if (el.matches(':focus-visible')) show(a.id); };
      plane.append(el);
      nodes[a.id] = { el, st: el.querySelector('.nst'), task: el.querySelector('.ntask'), res: el.querySelector('.nres'), x: 0, y: 0 };
    }
    layout();
    for (const id of Object.keys(nodes)) { const from = FEEDS[id] ? id : 'director', to = FEEDS[id] || id; if (from !== to && nodes[from] && nodes[to]) wire(from, to, true); }
    fit();
  }
  function setWorking(id, working, task, status) {
    const n = nodes[id]; if (!n) return;
    const st = working ? 'working' : status === 'waiting' ? 'waiting' : 'idle';
    if (n.el.dataset.st !== st) n.el.dataset.st = st;
    set(n.st, { working: 'Working', waiting: 'Waiting', idle: 'Idle' }[st]);
    set(n.task, (st !== 'idle' && clean(task)) || 'No task right now');
  }
  function setResult(id, text) {
    const n = nodes[id], t = clean(text).slice(0, 160); if (!n || !t) return;
    set(n.res, t); n.res.title = t;
  }
  function addArc(from, to) {
    if (from === to || !nodes[from] || !nodes[to]) return;
    const back = !wires[`${from}>${to}`] && wires[`${to}>${from}`], w = back || wire(from, to);
    w.path.classList.toggle('back', !!back);
    svg.append(w.path);                       // on top of the quiet ones
    void w.path.getBoundingClientRect(); w.path.classList.add('on');
    nodes[to].el.classList.add('got');
    clearTimeout(w.off);
    w.off = setTimeout(() => {
      w.path.classList.remove('on'); nodes[to].el.classList.remove('got');
      if (!w.always) w.off = setTimeout(() => { w.path.remove(); delete wires[`${w.a}>${w.b}`]; }, 500);
    }, 2600);
  }

  // ---------- other people ----------
  let sentAt = 0;
  function cursorOut(e) {
    const t = performance.now(); if (t - sentAt < 100) return; sentAt = t;
    onCursor({ flat: [Math.round((e.clientX - cam.x) / cam.k), Math.round((e.clientY - cam.y) / cam.k)] });
  }
  host.addEventListener('pointerleave', () => { if (company) onCursor(null); });
  function setOthers(list) {
    company = list.length > 0;
    const seen = new Set();
    const at = {};      // who is looking at which card (from 2D or from its desk in 3D)
    for (const u of list) if (u.focus && nodes[u.focus]) (at[u.focus] ||= []).push(u);
    for (const [id, n] of Object.entries(nodes)) {
      const who = at[id] || [], key = who.map(u => u.name + u.color + (u.view || '') + (u.floor || '')).join('|');
      if ((n.hereKey || '') === key) continue;
      n.hereKey = key; n.here?.remove(); n.here = null;
      if (!who.length) { n.el.removeAttribute('aria-description'); continue; }
      n.here = document.createElement('span'); n.here.className = 'nhere';
      for (const u of who.slice(0, 3)) { const i = document.createElement('i'); i.style.setProperty('--c', u.color); i.textContent = u.name[0]?.toUpperCase() || '?'; n.here.append(i); }
      n.here.title = who.map(u => `${u.name} is here${u.view === '3d' ? ` in 3D${u.floor ? `, floor ${u.floor}` : ''}` : ''}`).join('\n');
      n.el.setAttribute('aria-description', n.here.title); n.el.append(n.here);
    }
    for (const u of list) {
      if (!u.pos?.flat) continue;      // someone walking in 3D shows on the cards and in Team, not as a cursor
      seen.add(u.id);
      let c = cursors[u.id];
      if (!c) {
        c = cursors[u.id] = document.createElement('div'); c.className = 'fcur';
        c.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 1l12 6-5 2-2 5z"/></svg><span></span>';
        c.style.setProperty('--c', u.color || '#888'); plane.append(c);
      }
      set(c.lastChild, u.name);
      c.style.transform = `translate(${Math.round(u.pos.flat[0])}px,${Math.round(u.pos.flat[1])}px)`;
    }
    for (const id of Object.keys(cursors)) if (!seen.has(id)) { cursors[id].remove(); delete cursors[id]; }
  }

  return { build, addArc, setWorking, setResult, setOthers, say: () => {}, setNight: () => {},
    focus: show, focusIsle: () => {}, stopRotate: () => {}, isExploring: () => false,
    pause: off => { const was = on; on = !off; host.classList.toggle('hidden', !on); if (on && !was && plane.childElementCount > 1 && !moved) { layout(); fit(); } },
    camera: () => ({ ...cam }) };
}
