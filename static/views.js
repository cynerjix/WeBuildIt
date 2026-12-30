// views.js - one "world" for the rest of the app, drawn as a flat 2D canvas or as the 3D village.
// Both views get the same calls. What happened so far is remembered here, so switching replays it.
// three.js (1.3 MB) is only downloaded when the 3D village is opened.
import { createView2d } from './view2d.js';

const KEY = 'village-view';
const saved = () => { try { return localStorage.getItem(KEY); } catch { return null; } };

// phones, small machines and browsers without a graphics card start in 2D
function pickView() {
  const s = saved();
  if (s === '2d' || s === '3d') return s;
  if (innerWidth < 900 || matchMedia('(pointer: coarse)').matches || matchMedia('(prefers-reduced-motion: reduce)').matches) return '2d';
  if ((navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4) return '2d';
  try {
    const gl = document.createElement('canvas').getContext('webgl2', { failIfMajorPerformanceCaveat: true });
    if (!gl) return '2d';
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    const name = info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : '';
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return /swiftshader|llvmpipe|software|basic render/i.test(name) ? '2d' : '3d';
  } catch { return '2d'; }
}

export function createViews({ canvas, flat, opts3d, opts2d, toast, onChange }) {
  const v = {};                         // '2d' / '3d' -> the view, once it was opened
  let kind = null, cur = null, agents = null, others = [], night = false, covered = false, hidden = false;
  const working = {}, results = {};
  let busy = null;

  async function make(want) {
    if (v[want]) return v[want];
    if (want === '2d') v['2d'] = createView2d(flat, opts2d);
    else {
      const { createWorld } = await import('./world.js');
      v['3d'] = createWorld(canvas, { ...opts3d, onSlow: () => {
        if (saved() || kind !== '3d' || v['3d'].isExploring()) return;   // you picked 3D yourself: leave it alone
        use('2d', false); toast('3D is slow on this machine, so you\'re in the 2D view now. The 3D office is still in the menu.', 'plan');
      } });
    }
    return v[want];
  }
  function replay(w) {
    if (agents && !w.built) { w.build(agents); w.built = true; }
    for (const [id, a] of Object.entries(working)) w.setWorking(id, ...a);
    for (const [id, t] of Object.entries(results)) w.setResult?.(id, t);
    w.setNight(night, true);
    w.setOthers(others);
  }
  function sync() {   // only the view you can see runs, and not while something covers it
    for (const [k, w] of Object.entries(v)) { const show = k === kind && !hidden; w.pause(!show); if (show) w.freeze?.(covered); }
  }
  async function use(want, remember = true) {
    while (busy) await busy;
    if (want === kind) return true;
    let done; busy = new Promise(r => done = r);
    try {
      const w = await make(want);
      replay(w);
      kind = want; cur = w;
      if (remember) try { localStorage.setItem(KEY, want); } catch {}
      document.body.classList.toggle('flat', want === '2d');
      sync(); onChange?.(want);
      return true;
    } catch (e) {
      console.error('Could not open the', want, 'view', e);
      if (want === '3d') toast('The 3D office can\'t start on this device. Staying in 2D.', 'warn');
      return false;
    } finally { busy = null; done(); }
  }
  const pass = (name, back) => (...a) => (cur?.[name] ? cur[name](...a) : back);

  return {
    kind: () => kind, use,
    init: async () => { const w = pickView(); document.body.classList.toggle('flat', w === '2d'); if (!await use(w, false)) await use('2d', false); },
    build: list => { agents = list; for (const w of Object.values(v)) replay(w); },
    setWorking: (id, ...a) => { working[id] = a; cur?.setWorking(id, ...a); },
    setResult: (id, t) => { results[id] = t; cur?.setResult?.(id, t); },
    setOthers: list => { others = list; cur?.setOthers(list); },
    setNight: (on, instant) => { night = on; cur?.setNight(on, instant); },
    pause: on => { hidden = !!on; sync(); },          // the 3D Library took over the screen
    cover: on => { if (covered !== !!on) { covered = !!on; sync(); } },   // a panel hides the view
    addArc: pass('addArc'), say: pass('say'), focus: pass('focus'), focusIsle: pass('focusIsle'), stopRotate: pass('stopRotate'),
    start: () => {}, startExplore: pass('startExplore'), stopExplore: pass('stopExplore'), isExploring: pass('isExploring', false),
    ride: pass('ride', false), floor: pass('floor', null), act: pass('act'), landing: pass('landing'), quality: pass('quality', 'auto'), info: pass('info', null), warp: pass('warp', false),
    setJoy: pass('setJoy'), jump: pass('jump'), nearest: pass('nearest', null), canWalk: pass('canWalk', false),
  };
}
