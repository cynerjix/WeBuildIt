// world.js - the 3D office: a six-floor building seen from the street, and one floor at a time to walk around in.
// Cheap on purpose: every room is one mesh with its shading painted into the corners (no lights, no shadows, no glow passes),
// only the floor you're on exists, and a picture is only drawn when something changed.
import * as THREE from 'three';
import { FLOORS, floorAt, floorOf, staffOf } from './floors.js';

const ROOM = { w: 36, d: 22, h: 5.6 };                 // one floor: x -18..18, z -11..11
const LIFT = { x: 6, z: -ROOM.d / 2, w: 4.4 };          // same place on every floor
const LANDING = { x: LIFT.x, z: LIFT.z + 3.2 };
const DESKS = [[-12.5, -4.2], [-4.5, -4.2], [14, -4.4], [-12.5, 5.6], [14, 5.6], [-4.5, 5.6]];   // left row, right row, then the rest
const small = () => innerWidth < 700;
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const hex = c => parseInt(String(c).replace('#', ''), 16) || 0x888888;

// ---------- boxes, painted and packed into one mesh ----------
const FACES = [   // normal, four corners, light on this side
  [[0, 1, 0], [[-1, 1, 1], [1, 1, 1], [1, 1, -1], [-1, 1, -1]], 1], [[0, 0, 1], [[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], 0.88],
  [[1, 0, 0], [[1, -1, 1], [1, -1, -1], [1, 1, -1], [1, 1, 1]], 0.78], [[-1, 0, 0], [[-1, -1, -1], [-1, -1, 1], [-1, 1, 1], [-1, 1, -1]], 0.7],
  [[0, 0, -1], [[1, -1, -1], [-1, -1, -1], [-1, 1, -1], [1, 1, -1]], 0.64], [[0, -1, 0], [[-1, -1, -1], [1, -1, -1], [1, -1, 1], [-1, -1, 1]], 0.5]];
class Pack {
  constructor() { this.p = []; this.c = []; this.i = []; this.m = new THREE.Matrix4(); this.stack = []; }
  at(x, y, z, ry, fn, s = 1) { this.stack.push(this.m.clone()); this.m.multiply(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), ry || 0), new THREE.Vector3(s, s, s))); fn(this); this.m = this.stack.pop(); return this; }
  quad(corners, color, shade) {
    const n = this.p.length / 3, col = new THREE.Color(color), v = new THREE.Vector3();
    corners.forEach((q, k) => { v.set(...q).applyMatrix4(this.m); this.p.push(v.x, v.y, v.z); const s = Array.isArray(shade) ? shade[k] : shade; this.c.push(col.r * s, col.g * s, col.b * s); });
    this.i.push(n, n + 1, n + 2, n, n + 2, n + 3); return this;
  }
  /** box with its bottom at y. foot = how dark it gets near the ground */
  box(x, y, z, w, h, d, color, foot = 0.86) {
    for (const [, cs, light] of FACES) {
      if (light === 0.5 && y < 0.02) continue;      // nobody sees the underside of something on the floor
      this.quad(cs.map(([a, b, c]) => [x + a * w / 2, y + (b + 1) / 2 * h, z + c * d / 2]), color, cs.map(([, b]) => light * (b < 0 ? foot : 1)));
    }
    return this;
  }
  mesh(mat) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3)); g.setIndex(this.i);
    return new THREE.Mesh(g, mat);
  }
}

// ---------- furniture ----------
const WOOD = 0xd9a15c, WOOD2 = 0xb87d3d, DARK = 0x2c3142, WHITE = 0xf1eee6, LEAF = 0x6cbf3f, GREY = 0xb9bcc6;
const plant = (p, x, z, s = 1) => p.at(x, 0, z, 0, q => { q.box(0, 0, 0, 0.9, 0.9, 0.9, WHITE).box(0, 0.9, 0, 0.18, 0.7, 0.18, 0x7a5230).box(0, 1.4, 0, 1.2, 0.8, 1.2, LEAF).box(0.35, 2.1, -0.2, 0.75, 0.6, 0.75, 0x82d24e).box(-0.45, 1.9, 0.3, 0.6, 0.6, 0.6, 0x5aa833); }, s);
const shelf = (p, x, z, ry, books) => p.at(x, 0, z, ry, q => {
  q.box(0, 0, 0, 3.4, 3.6, 0.8, WOOD2).box(0, 0.25, 0.12, 3.1, 0.95, 0.65, 0x6d4420).box(0, 1.35, 0.12, 3.1, 0.95, 0.65, 0x6d4420).box(0, 2.45, 0.12, 3.1, 0.95, 0.65, 0x6d4420);
  const cs = [0xe45b4f, 0x3f8ae0, 0xf0b93a, 0x4bb07a, 0x9a6fd6, 0xf1eee6];
  for (let r = 0; r < 3; r++) for (let i = 0; i < (books ? 9 : 2); i++) books ? q.box(-1.35 + i * 0.33, 0.25 + r * 1.1, 0.25, 0.24, 0.62 + (i * 7 + r) % 3 * 0.1, 0.5, cs[(i * 5 + r * 2) % 6]) : q.box(-0.8 + i * 1.55, 0.25 + r * 1.1, 0.25, 1.1, 0.7, 0.5, r === 1 ? GREY : WHITE);
});
const desk = (p, color) => {     // origin = middle of the desk, the person sits at +z and faces the visitor
  p.box(0, 0, 0, 3.6, 1.35, 1.5, WOOD).box(0, 1.35, 0, 3.8, 0.14, 1.7, 0xe8b878).box(-1.1, 0.25, -0.76, 1.1, 0.4, 0.04, WOOD2).box(-1.1, 0.8, -0.76, 1.1, 0.4, 0.04, WOOD2);
  p.box(0.3, 1.49, 0.1, 0.5, 0.1, 0.4, DARK).box(0.3, 1.55, 0.1, 0.14, 0.4, 0.12, DARK).box(0.3, 1.9, 0.12, 2, 1.15, 0.12, DARK).box(-1.35, 1.49, 0.2, 0.3, 0.32, 0.3, color);
  p.box(0, 0.1, 1.9, 0.9, 0.12, 0.9, DARK).box(0, 0.2, 1.9, 0.16, 0.6, 0.16, 0x555b6b).box(0, 0.8, 1.9, 0.95, 0.16, 0.95, 0x3a4052).box(0, 1, 2.35, 0.95, 1.1, 0.14, 0x3a4052);
};
const SKIN = [0xf2c49b, 0xd99e6c, 0xa86f43, 0xf6d3b3, 0x7d4f2e], HAIR = [0x3a2618, 0x5b3418, 0x1d1a1f, 0xb4552a, 0xd9a441, 0x59348f];
function look(id) { let h = 7; for (const c of String(id)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return { skin: SKIN[h % 5], hair: HAIR[(h >> 3) % 6], long: h % 3 === 0, cans: h % 4 === 1, glasses: h % 5 === 2 }; }
function torso(p, shirt, l, legs) {   // blocky person, about 2.3 high
  if (legs) p.box(-0.24, 0, 0, 0.42, 0.8, 0.46, 0x2f3550).box(0.24, 0, 0, 0.42, 0.8, 0.46, 0x2f3550);
  p.box(0, 0.78, 0, 1, 0.86, 0.56, shirt, 0.92).box(0, 1.6, 0.02, 0.4, 0.1, 0.36, l.skin).box(0, 1.66, 0, 0.86, 0.8, 0.82, l.skin, 0.95).box(0, 2.3, -0.03, 0.96, 0.26, 0.94, l.hair).box(0, 1.85, -0.4, 0.96, 0.6, 0.18, l.hair);
  p.box(-0.45, 2, -0.05, 0.1, 0.4, 0.7, l.hair).box(0.45, 2, -0.05, 0.1, 0.4, 0.7, l.hair).box(-0.2, 1.98, 0.415, 0.11, 0.15, 0.02, 0x20222e).box(0.2, 1.98, 0.415, 0.11, 0.15, 0.02, 0x20222e);
  if (l.long) p.box(0, 1.35, -0.42, 0.9, 0.6, 0.16, l.hair);
  if (l.cans) p.box(-0.54, 1.9, 0, 0.14, 0.4, 0.4, DARK).box(0.54, 1.9, 0, 0.14, 0.4, 0.4, DARK).box(0, 2.54, 0, 1.1, 0.1, 0.2, DARK);
  if (l.glasses) p.box(-0.2, 1.94, 0.42, 0.28, 0.24, 0.03, DARK).box(0.2, 1.94, 0.42, 0.28, 0.24, 0.03, DARK);
}
const LAND = {   // one landmark of each kind. Origin on the floor; +z looks at the visitor
  roadmap: (p, g) => { p.box(0, 1, 0, 7.4, 3.2, 0.2, WOOD2); g.box(0, 1.2, 0.08, 7, 2.8, 0.12, 0xf7f4ea); [[-2.6, 3, 0xf5c451], [-1, 3.2, 0x7cc47a], [0.8, 2.8, 0x6da8ee], [2.5, 3.1, 0xf08d80], [-1.8, 1.8, 0x9b7be8], [0.2, 1.7, 0xf5c451], [2, 1.8, 0x7cc47a]].forEach(([x, y, c]) => g.box(x, y, 0.16, 0.9, 0.6, 0.06, c)); },
  conference: p => { p.box(0, 0, 0, 6.4, 1.25, 0.5, WOOD2).box(0, 1.25, 0, 8, 0.2, 2.8, WOOD); for (const x of [-2.8, 0, 2.8]) for (const z of [-2.3, 2.3]) p.box(x, 0.7, z, 1.1, 0.2, 1, WHITE).box(x, 0, z, 0.2, 0.7, 0.2, 0x555b6b).box(x, 0.9, z + Math.sign(z) * 0.45, 1.1, 1.1, 0.16, WHITE); },
  prices: (p, g) => { p.box(0, 0.6, 0, 5.4, 3.7, 0.25, DARK).box(0, 0, 0, 0.4, 0.6, 0.4, DARK); g.box(0, 0.85, 0.1, 5, 3.2, 0.12, 0x173c46); [0.5, 0.9, 0.8, 1.4, 1.9, 2.4].forEach((h, i) => g.box(-1.9 + i * 0.76, 1.05, 0.18, 0.5, h, 0.06, 0x5fe0c0)); },
  bench: (p, g) => { p.box(0, 0, 0, 5.4, 1.3, 1.5, GREY).box(0, 1.3, 0, 5.6, 0.14, 1.7, WHITE).box(-1.6, 1.44, 0, 1.3, 0.9, 0.9, DARK).box(1.8, 1.44, 0, 0.7, 0.7, 0.7, 0xe45b4f); g.box(-1.6, 1.6, 0.44, 1.05, 0.6, 0.06, 0x7ee0a0); g.box(0.3, 1.46, 0.1, 1.2, 0.05, 0.8, 0xf5c451); },
  screen: (p, g) => { p.box(0, 0.9, 0, 7, 3.5, 0.2, DARK); g.box(0, 1.15, 0.08, 6.6, 3, 0.12, 0x394b8f); g.box(-1.6, 1.9, 0.16, 1.4, 1.4, 0.05, 0x9ec1ff); g.box(1.3, 2.6, 0.16, 2.4, 0.3, 0.05, 0xdce8ff); g.box(1, 2, 0.16, 1.8, 0.3, 0.05, 0xaec6ff); for (const x of [-2.2, 0, 2.2]) p.box(x, 0, 3, 1.8, 0.7, 1.2, 0x5d4699).box(x, 0.7, 3.5, 1.8, 0.7, 0.3, 0x5d4699); },
  stage: (p, g) => { p.box(0, 0, 0, 7, 0.45, 4, WOOD2).box(-3.3, 0.45, -1.7, 0.3, 4, 0.3, DARK).box(3.3, 0.45, -1.7, 0.3, 4, 0.3, DARK).box(0, 4.2, -1.7, 6.9, 0.3, 0.3, DARK); g.box(0, 0.9, -1.75, 5.8, 3, 0.08, 0xffd7a8); p.box(0, 0.45, 0.2, 1.6, 0.8, 1.6, WHITE); g.box(0, 1.25, 0.2, 0.8, 0.8, 0.8, 0xffe27a); },
  table: (p, g) => { p.box(0, 0, 0, 5, 1.1, 2.8, WOOD2).box(0, 1.1, 0, 5.4, 0.15, 3.2, WOOD).box(0, 1.25, 0, 4.4, 0.25, 2.4, 0x7cc47a).box(-1.2, 1.5, 0.2, 0.9, 1.1, 0.9, GREY).box(-1.2, 2.6, 0.2, 1.1, 0.2, 1.1, 0x8d909c).box(1.2, 1.5, -0.3, 0.25, 0.7, 0.25, 0x7a5230).box(1.2, 2.1, -0.3, 1, 0.8, 1, LEAF); g.box(0.2, 1.5, 0.8, 1.4, 0.06, 0.4, 0x6dc7f0); },
  reception: (p, g) => { p.box(0, 0, 0, 7, 1.5, 1.2, WHITE).box(0, 1.5, 0, 7.4, 0.16, 1.5, WOOD).box(-2.4, 1.66, 0, 0.5, 0.7, 0.5, LEAF).box(1.6, 1.66, 0.1, 1.1, 0.75, 0.1, DARK); g.box(0, 0.6, 0.62, 3.2, 0.45, 0.04, 0x5fe0c0); },
  books: p => { shelf(p, -3.6, 0, 0, true); shelf(p, 0, 0, 0, true); shelf(p, 3.6, 0, 0, true); },
};
// where each floor's landmarks stand: [x, z, turn, half width, half depth, how far in front you stand]
const PLACE = {
  6: [[-8.5, -10.7, 0, 3.9, 0.4, 2], [-8, 5.4, 0, 4.4, 3, 1.4]], 5: [[-8.5, -10.6, 0, 2.9, 0.5, 2]], 4: [[-3.8, 9.2, Math.PI, 3, 1, 1.8], [-8.5, -10.7, 0, 3.7, 0.4, 4.8]],
  3: [[-8.5, -8.8, 0, 3.7, 2.2, 1.6]], 2: [[-9, 1.6, 0, 2.9, 1.8, 1.6]], 1: [[-8, 0.6, 0, 3.8, 0.9, 1.6], [-9, -10.4, 0, 5.4, 0.6, 1.8]],
};
const SEATS = {   // desks that fit around those landmarks
  6: [[-13, -2.6], [14, -4.4]], 5: [[-12.5, -3.4], [14, -4.4]], 4: [[-13.6, 3.4], [14, -4.4], [14, 5], [-6, 2.6]], 3: [[-13, 2.4], [-5, 2.4], [14, -4.4], [14, 5]], 2: [[-13, -5.6], [-4.6, -5.6], [14, -4.4]], 1: [[14, -4.4], [14, 4.6]],
};
const seat = (n, i) => (SEATS[n] || [])[i] || DESKS.find(d => !(SEATS[n] || []).slice(0, i).some(s => Math.hypot(s[0] - d[0], s[1] - d[1]) < 5)) || [-4 + (i % 4) * 2, 8.4];

export function createWorld(canvas, opts) {
  const { onAgentClick, onNear, onPlayerMove, onSlow, onSpot, onLift } = opts;
  const labels = opts.labels;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !small(), powerPreference: 'low-power' });
  renderer.info.autoReset = true;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(42, 1, 0.3, 260);
  const paint = new THREE.MeshBasicMaterial({ vertexColors: true }), glow = new THREE.MeshBasicMaterial({ vertexColors: true });
  const veil = new THREE.MeshBasicMaterial({ color: 0x1a1430, transparent: true, opacity: 0.16, depthWrite: false });      // soft spots under furniture
  const DAY = { sky: new THREE.Color(0xbfe3f5), k: new THREE.Color(1, 1, 1) }, NIGHT = { sky: new THREE.Color(0x141a36), k: new THREE.Color(0.5, 0.54, 0.78) };

  let agents = [], where = null;        // where: null = the building from outside, 1..6 = on that floor
  const state = {};                     // helper -> { working, task }
  let room = null, tower = null, others = [], night = false;
  const people = {};                    // teammates on this floor

  // ---------- drawing only when needed ----------
  let raf = 0, nap = 0, paused = false, frozen = false, dirty = true, last = 0, slowN = 0, drawn = 0, quality = 'auto', ratio = 0;
  try { quality = localStorage.getItem('village-quality') || 'auto'; } catch {}
  function need() { dirty = true; if (nap) { clearTimeout(nap); nap = 0; } if (!raf && !paused && !frozen) { last = performance.now(); raf = requestAnimationFrame(frame); } }
  function setRatio(r) { ratio = r; renderer.setPixelRatio(r); renderer.setSize(innerWidth, innerHeight, false); }
  const bestRatio = () => (quality === 'low' ? Math.min(devicePixelRatio, 0.8) : quality === 'high' ? Math.min(devicePixelRatio, 2) : Math.min(devicePixelRatio, small() ? 1.4 : 1.6));

  // ---------- people ----------
  function person(shirt, l) {
    const g = new THREE.Group(), b = new Pack(); torso(b, shirt, l, false); const body = b.mesh(paint); g.add(body);
    const limb = (x, y, w, h, color, tip) => { const p = new Pack(); p.box(0, -h, 0, w, h, w + 0.04, color).box(0, -h - 0.14, 0, w, 0.16, w + 0.04, tip); const m = p.mesh(paint); m.position.set(x, y, 0); g.add(m); return m; };
    g.userData = { legL: limb(-0.24, 0.9, 0.42, 0.75, 0x2f3550, 0xf1eee6), legR: limb(0.24, 0.9, 0.42, 0.75, 0x2f3550, 0xf1eee6), armL: limb(-0.64, 1.58, 0.28, 0.6, shirt, l.skin), armR: limb(0.64, 1.58, 0.28, 0.6, shirt, l.skin) };
    return g;
  }
  const swing = (g, a) => { const u = g.userData; u.legL.rotation.x = a; u.legR.rotation.x = -a; u.armL.rotation.x = -a * 0.9; u.armR.rotation.x = a * 0.9; };
  function drop(obj) { scene.remove(obj); obj.traverse(o => o.geometry?.dispose()); }
  const tag = (cls, text) => { const t = document.createElement('div'); t.className = cls; t.textContent = text; labels.appendChild(t); return t; };

  // ---------- the building from outside ----------
  const FH = 4.6, FW = 27;       // a floor in the cut-open building
  function buildTower() {
    const p = new Pack(), g = new Pack(), top = FLOORS.length * FH, hits = [], seats = {};
    p.box(2, -0.6, 3, 90, 0.6, 26, 0xc9c4bb).box(2, -0.58, 13, 90, 0.6, 5, 0x6a7080);
    for (const [x, h, w] of [[-38, 26, 8], [-29, 17, 6], [33, 30, 8], [42, 20, 7], [-46, 14, 6], [25.5, 13, 5]]) p.box(x, 0, -22, w, h, 5, 0x9cc4dc, 1);
    for (const f of FLOORS) {
      const y = (f.n - 1) * FH, staff = staffOf(f, agents.map(a => a.id));
      p.box(0, y, -4.6, FW, FH, 0.3, f.wall, 0.9).box(-FW / 2, y, 0, 0.35, FH, 9, WHITE).box(1.6, y + FH - 0.32, 0.2, FW + 9.4, 0.36, 9.8, WOOD, 1).box(0, y, 0, FW, 0.06, 9, f.n === 1 ? 0xd7d3c9 : 0xcfcad8);
      p.box(-FW / 2 + 2.1, y + 0.9, -4.4, 2.6, 2.7, 0.1, 0xbfe6fa, 1);
      p.box(FW / 2 + 0.3, y, -3.4, 0.5, FH, 2.2, WOOD2).box(FW / 2 + 3.1, y, -3.4, 5.2, FH, 0.4, DARK).box(FW / 2 + 3.1, y + 0.05, -3.1, 2.7, 3.2, 0.2, 0xa9adb9).box(FW / 2 + 3.1, y + 0.05, -2.98, 0.07, 3.2, 0.04, 0x565b69);
      g.box(FW / 2 + 3.1, y + 3.5, -3.1, 0.7, 0.35, 0.1, 0x5fe0c0);
      for (let i = 0; i < 4; i++) g.box(-9 + i * 6, y + FH - 0.4, -1.5, 2.2, 0.08, 0.7, 0xfff3cf);
      p.at(0, y, 0, 0, q => { plant(q, -FW / 2 + 2, 2.6, 0.8); if (f.n % 2) shelf(q, 10.8, -3.9, 0, f.n === 1); else plant(q, 11.4, -2.6, 0.9); });
      staff.forEach((id, i) => {
        const a = agents.find(x => x.id === id), x = -7 + (i + 0.5) * (18 / Math.max(staff.length, 2));
        p.at(x, y, 1, 0, q => { q.box(0, 0, 0, 3, 1.1, 1.2, WOOD).box(0, 1.1, 0, 3.2, 0.12, 1.4, 0xe8b878).box(0.95, 1.22, 0, 1.3, 0.95, 0.12, DARK); q.at(-0.5, 0.42, -1.3, 0, r => torso(r, hex(a.color), look(id), true), 1.05); });
        seats[id] = new THREE.Vector3(x, y, 1);
      });
      const h = new THREE.Mesh(new THREE.BoxGeometry(FW + 6, FH, 9), new THREE.MeshBasicMaterial({ visible: false })); h.position.set(3, y + FH / 2, 0); h.userData.floor = f.n; hits.push(h);
    }
    p.box(3, top, 0, FW + 7, 0.6, 9.8, WHITE).box(-6, top + 0.6, -1, 5, 1, 2.5, WOOD2).box(-6, top + 1.6, -1, 4.6, 0.7, 2.2, LEAF).box(9, top + 0.6, -1, 3, 1.4, 2.4, GREY).box(15, top + 0.6, 0, 4.6, 1, 3, 0x8d94a5);
    p.box(FW / 2 + 5.9, 0, -2.6, 0.6, top, 3.8, WHITE).box(-FW / 2 - 0.2, 0, 4.4, 0.7, top, 0.7, WHITE).box(FW / 2 + 5.9, 0, 4.4, 0.8, top, 0.8, WHITE);
    for (const x of [-21, 26]) p.box(x, 0, 4, 1, 4, 1, 0x7a5230).box(x, 3.4, 4, 5, 3.4, 4.4, LEAF).box(x + 0.6, 6.4, 4, 3.2, 1.8, 3, 0x82d24e);
    g.box(-1, 0.1, 4.2, 5, 3, 0.12, 0xa8dcea); p.box(-1, 0, 4.3, 0.14, 3.1, 0.14, DARK).box(-3.5, 0, 4.3, 0.2, 3.2, 0.2, DARK).box(1.5, 0, 4.3, 0.2, 3.2, 0.2, DARK).box(-1, 3.1, 4.3, 5.3, 0.25, 0.3, DARK);
    const grp = new THREE.Group(); grp.add(p.mesh(paint), g.mesh(glow), ...hits);
    const ids = Object.keys(seats), sc = new THREE.InstancedMesh(new THREE.PlaneGeometry(1.12, 0.76), new THREE.MeshBasicMaterial(), ids.length), m4 = new THREE.Matrix4();
    ids.forEach((id, i) => { m4.setPosition(seats[id].x + 0.95, seats[id].y + 1.7, seats[id].z + 0.08); sc.setMatrixAt(i, m4); });
    grp.add(sc); scene.add(grp);
    tower = { grp, hits, seats, ids, sc, tags: {}, floors: FLOORS.map(f => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'fltag'; b.style.setProperty('--c', f.color); b.innerHTML = `<b>${f.n}</b> <span></span><em></em>`; b.querySelector('span').textContent = f.name; b.setAttribute('aria-label', `Floor ${f.n}, ${f.name}. Go there`);
      b.onclick = () => enter(f.n); labels.appendChild(b); return { f, el: b, pos: new THREE.Vector3(-FW / 2 - 0.4, (f.n - 1) * FH + FH / 2, 4.6) };
    }) };
  }
  const SCREEN_ON = new THREE.Color(0x8df3ff), SCREEN_OFF = new THREE.Color(0x3b4663);
  function paintWork() {
    if (tower) {
      tower.ids.forEach((id, i) => tower.sc.setColorAt(i, state[id]?.working ? SCREEN_ON : SCREEN_OFF)); if (tower.sc.instanceColor) tower.sc.instanceColor.needsUpdate = true;
      for (const t of tower.floors) { const n = staffOf(t.f, agents.map(a => a.id)).filter(id => state[id]?.working).length, here = others.filter(u => u.view === '3d' && u.floor === t.f.n);
        t.el.querySelector('em').textContent = [n ? `${n} working` : '', here.map(u => u.name).join(', ')].filter(Boolean).join(' · '); t.el.classList.toggle('busy', !!n); }
    }
    if (room) for (const s of room.staff) { const on = !!state[s.id]?.working; s.screen.material.color.copy(on ? SCREEN_ON : SCREEN_OFF); s.tag.classList.toggle('working', on); s.tag.querySelector('.sub').textContent = on ? state[s.id].task : '';
      if (!on) { s.arms.rotation.x = 0; } }
    need();
  }

  // ---------- one floor ----------
  function makeRoom(n) {
    const f = floorAt(n), p = new Pack(), g = new Pack(), v = new Pack(), W = ROOM.w / 2, D = ROOM.d / 2, H = ROOM.h, walls = [], spots = [], staff = [], hits = [];
    const wall = (x, z, hw, hd) => walls.push([x - hw, x + hw, z - hd, z + hd]);
    const under = (x, z, w, d) => v.quad([[x - w / 2, 0.03, z + d / 2], [x + w / 2, 0.03, z + d / 2], [x + w / 2, 0.03, z - d / 2], [x - w / 2, 0.03, z - d / 2]], 0xffffff, 1);
    // floor tiles, carpet and walls. Walls only have an inside, so the camera sees in from anywhere
    for (let i = 0; i < 9; i++) for (let j = 0; j < 6; j++) { const x = -W + i * 4, z = -D + j * (ROOM.d / 6), e = (a, b) => 0.84 + 0.16 * Math.min(1, Math.min(W - Math.abs(a), D - Math.abs(b)) / 4);
      const q = [[x, 0, z + ROOM.d / 6], [x + 4, 0, z + ROOM.d / 6], [x + 4, 0, z], [x, 0, z]]; p.quad(q, (i + j) % 2 ? 0xd8d4de : 0xd0ccd8, q.map(c => e(c[0], c[2]))); }
    p.quad([[LIFT.x - 1.9, 0.02, D], [LIFT.x + 1.9, 0.02, D], [LIFT.x + 1.9, 0.02, -D], [LIFT.x - 1.9, 0.02, -D]], hex(f.color), 0.92);
    for (const s of [-1.7, 1.7]) p.quad([[LIFT.x + s - 0.08, 0.03, D], [LIFT.x + s + 0.08, 0.03, D], [LIFT.x + s + 0.08, 0.03, -D], [LIFT.x + s - 0.08, 0.03, -D]], 0xffffff, 0.95);
    p.quad([[-W, 0, -D], [W, 0, -D], [W, H, -D], [-W, H, -D]], f.wall, [0.8, 0.8, 1, 1]);
    p.quad([[W, 0, -D], [W, 0, D], [W, H, D], [W, H, -D]], f.wall, [0.7, 0.7, 0.88, 0.88]);
    p.quad([[W, 0, D], [-W, 0, D], [-W, H, D], [W, H, D]], f.wall, [0.62, 0.62, 0.78, 0.78]);
    // window side: sky, a few blocks of city, frames
    p.quad([[-W, 0.9, D], [-W, 0.9, -D], [-W, H - 0.4, -D], [-W, H - 0.4, D]], 0xbfe6fa, [1, 1, 0.94, 0.94]);
    [[-8, 1.7], [-4.6, 2.6], [-1.8, 1.5], [1.6, 3], [5, 2], [8.4, 2.5]].forEach(([z, h]) => p.quad([[-W + 0.02, 0.9, z + 1.2], [-W + 0.02, 0.9, z - 1.2], [-W + 0.02, 0.9 + h, z - 1.2], [-W + 0.02, 0.9 + h, z + 1.2]], 0x93c0dc, 1));
    p.quad([[-W, 0, D], [-W, 0, -D], [-W, 0.9, -D], [-W, 0.9, D]], f.trim, 0.8); p.quad([[-W, H - 0.4, D], [-W, H - 0.4, -D], [-W, H, -D], [-W, H, D]], f.trim, 0.9);
    for (let z = -D; z <= D; z += ROOM.d / 5) p.box(-W + 0.1, 0, z, 0.25, H, 0.25, DARK, 1);
    p.box(-W + 0.1, 2.9, 0, 0.2, 0.18, ROOM.d, DARK, 1);
    // elevator
    p.box(LIFT.x, 0, -D + 0.15, LIFT.w + 2.6, H, 0.3, DARK).box(LIFT.x - LIFT.w / 2 - 1.1, 0, -D + 0.35, 0.5, H, 0.5, WOOD).box(LIFT.x + LIFT.w / 2 + 1.1, 0, -D + 0.35, 0.5, H, 0.5, WOOD);
    g.quad([[LIFT.x - LIFT.w / 2, 0.02, -D + 0.31], [LIFT.x + LIFT.w / 2, 0.02, -D + 0.31], [LIFT.x + LIFT.w / 2, 3.9, -D + 0.31], [LIFT.x - LIFT.w / 2, 3.9, -D + 0.31]], 0xfff0c9, [0.8, 0.8, 1, 1]);
    g.box(LIFT.x, 4.35, -D + 0.35, 0.9, 0.45, 0.1, 0x5fe0c0); g.box(LIFT.x + LIFT.w / 2 + 0.55, 1.7, -D + 0.35, 0.3, 0.6, 0.1, 0x5fe0c0);
    spots.push({ id: '@lift', label: 'Take the elevator', x: LIFT.x, z: LANDING.z - 1.2, r: 3 });
    // landmarks
    f.spots.forEach((s, i) => { const [x, z, ry, hw, hd, front] = PLACE[n][i]; p.at(x, 0, z, ry, q => g.at(x, 0, z, ry, h => LAND[s.kind](q, h))); wall(x, z, hw, hd); under(x, z, hw * 2 + 1, hd * 2 + 1);
      spots.push({ id: s.id, label: s.label, x, z: z + (ry ? -1 : 1) * (hd + front), r: 3.4 });
      const h = new THREE.Mesh(new THREE.BoxGeometry(hw * 2, 4, hd * 2 + 1), new THREE.MeshBasicMaterial({ visible: false })); h.position.set(x, 2, z); h.userData.spot = s; hits.push(h); });
    // helpers at their desks
    staffOf(f, agents.map(a => a.id)).forEach((id, i) => {
      const a = agents.find(x => x.id === id), [x, z] = seat(n, i), l = look(id);
      p.at(x, 0, z, Math.PI, q => { desk(q, hex(a.color)); }); wall(x, z, 2.1, 1); wall(x, z - 1.9, 0.7, 0.7); under(x, z - 0.6, 5, 4.4);
      const b = new Pack(); torso(b, hex(a.color), l, true); const body = b.mesh(paint); body.position.set(x, 0.1, z - 1.85);
      const ap = new Pack(); for (const s of [-0.62, 0.62]) ap.box(s, -0.14, 0.35, 0.26, 0.26, 0.8, hex(a.color)).box(s, -0.12, 0.82, 0.24, 0.22, 0.2, l.skin); const arms = ap.mesh(paint); arms.position.set(0, 1.36, 0); body.add(arms);
      const screen = new THREE.Mesh(new THREE.PlaneGeometry(1.8, 0.98), new THREE.MeshBasicMaterial()); screen.position.set(x - 0.3, 2.48, z - 0.19); screen.rotation.y = Math.PI;
      const back = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.14), screen.material); back.position.set(x - 0.3, 2.06, z - 0.03);      // the light you see from the front
      const h = new THREE.Mesh(new THREE.BoxGeometry(4.2, 3.4, 4), new THREE.MeshBasicMaterial({ visible: false })); h.position.set(x, 1.7, z - 0.8); h.userData.agent = id; hits.push(h);
      const t = tag('tag oftag', ''); t.innerHTML = '<span class="nm"></span><span class="sub"></span>'; t.querySelector('.nm').textContent = `${a.emoji} ${a.name}`; t.onclick = () => onAgentClick(id);
      staff.push({ id, body, arms, screen, back, tag: t, x, z, top: new THREE.Vector3(x, 3.1, z - 1.6), bubble: null });
      spots.push({ id, label: null, x, z: z + 2, r: 3.4 });
    });
    plant(p, 16.6, 9.6, 1.15); plant(p, 16.6, -9.6, 1.05); plant(p, 1.6, -9.9, 1); plant(p, -16.4, 9.6, 1.1); plant(p, 10.8, -9.9, 1);
    for (const [x, z] of [[16.6, 9.6], [16.6, -9.6], [1.6, -9.9], [-16.4, 9.6], [10.8, -9.9]]) wall(x, z, 0.6, 0.6);
    if (n !== 1) { shelf(p, 17.2, 0.6, -Math.PI / 2, n === 6); wall(17.2, 0.6, 0.6, 1.8); }
    const grp = new THREE.Group(), door = s => { const d = new Pack(); d.box(0, 0, 0, LIFT.w / 2, 3.9, 0.12, 0xb4b8c4, 0.9).box(-s * (LIFT.w / 4 - 0.05), 0, 0.07, 0.06, 3.9, 0.02, 0x5b6070); const m = d.mesh(paint); m.position.set(LIFT.x + s * LIFT.w / 4, 0.02, -D + 0.42); return m; };
    const doors = [door(-1), door(1)];
    grp.add(p.mesh(paint), g.mesh(glow), v.mesh(veil), ...doors, ...staff.flatMap(s => [s.body, s.screen, s.back]), ...hits);
    return { n, f, grp, walls, spots, staff, hits, doors };
  }
  const doorsTo = k => { room.doors[0].position.x = LIFT.x - LIFT.w / 4 - k * LIFT.w * 0.46; room.doors[1].position.x = LIFT.x + LIFT.w / 4 + k * LIFT.w * 0.46; room.doors[0].scale.x = room.doors[1].scale.x = 1 - k * 0.9; };
  function dropRoom(r) { if (!r) return; for (const s of r.staff) { s.tag.remove(); s.bubble?.remove(); s.screen.material.dispose(); } drop(r.grp); r.hits.forEach(h => h.material.dispose()); }
  function show(n) {     // builds the new floor first: if that fails, you simply stay where you are
    const next = makeRoom(n), old = room;
    dropRoom(old); room = next; scene.add(room.grp); doorsTo(0); where = n;
    if (tower) { tower.grp.visible = false; for (const t of tower.floors) t.el.style.display = 'none'; for (const t of Object.values(tower.tags)) t.remove(); tower.tags = {}; }
    for (const id of Object.keys(people)) leave(id);
    setOthers(others); paintWork();
  }
  function outside() { dropRoom(room); room = null; where = null; if (!tower) buildTower(); tower.grp.visible = true; for (const id of Object.keys(people)) leave(id); setOthers(others); paintWork(); view(); }

  // ---------- me ----------
  const me = { on: false, obj: null, x: 0, z: 0, y: 0, vy: 0, yaw: 0, step: 0, moving: false, tag: null, name: '', color: 0x3b82f6 };
  const cam = { yaw: 0, pitch: 0.42, dist: 9.5, x: 0, y: 0, z: 0, tx: 0, ty: 0, tz: 0, fresh: true };
  const keys = {}, joy = { x: 0, y: 0 };
  let near = null, riding = false, drag = null, sent = '';
  const typing = () => /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) || document.querySelector('[aria-modal=true]:not(.hidden)') || document.activeElement?.isContentEditable;
  const still = () => { for (const k in keys) keys[k] = false; joy.x = joy.y = 0; drag = null; };
  addEventListener('keydown', e => {
    if (!me.on || paused || typing() || e.ctrlKey || e.metaKey || e.altKey) return;
    if (/^(Key[WASD]|Arrow|Shift)/.test(e.code)) { keys[e.code] = true; if (e.code.startsWith('Arrow')) e.preventDefault(); need(); }
    if (e.code === 'Space' && document.activeElement?.tagName !== 'BUTTON') { jump(); e.preventDefault(); }
    if (e.code === 'KeyE' && near && !e.repeat) use(near.id);
  });
  addEventListener('keyup', e => { keys[e.code] = false; });
  addEventListener('blur', still); document.addEventListener('focusin', () => { if (typing()) still(); });
  const jump = () => { if (me.on && me.y === 0 && !riding) { me.vy = 8; need(); } };
  function use(id) { if (id === '@lift') onLift?.(); else if (id.startsWith('@')) onSpot?.(id); else onAgentClick(id); }

  function hitWall(x, z) {
    const r = 0.5; if (Math.abs(x) > ROOM.w / 2 - r - 0.2 || Math.abs(z) > ROOM.d / 2 - r - 0.3) return true;
    return room.walls.some(([a, b, c, d]) => x > a - r && x < b + r && z > c - r && z < d + r);
  }
  function free() {      // a clear spot by the doors, so people who arrive together don't stand inside each other
    const taken = Object.values(people).map(o => [o.tx, o.tz]);
    for (const [dx, dz] of [[0, 0], [-1.7, 0.6], [1.7, 0.6], [0, 2], [-1.7, 2.6], [1.7, 2.6], [0, 4], [-1.7, 4.6]]) if (!taken.some(([x, z]) => Math.hypot(LANDING.x + dx - x, LANDING.z + dz - z) < 1.2)) return [LANDING.x + dx, LANDING.z + dz];
    return [LANDING.x, LANDING.z];
  }
  function land(x, z) {
    if (x === undefined) [x, z] = free(); me.x = x; me.z = z; me.y = me.vy = 0; me.yaw = 0; cam.yaw = 0.62; cam.pitch = 0.46; cam.fresh = true; still(); need(); }
  function startExplore(name, color, floor) {
    me.name = name; me.color = color;
    if (me.obj) drop(me.obj); me.obj = person(color, look(name)); scene.add(me.obj);
    let n = floor; if (!floorAt(n)) try { n = +localStorage.getItem('village-floor'); } catch {}
    if (!floorAt(n)) n = 1;
    me.on = true; if (room?.n !== n) show(n); land(); cam.dist = small() ? 17 : 14.5;
    me.tag?.remove(); me.tag = tag('ptag me', name === 'You' ? 'You' : name + ' (you)'); saveFloor(n); opts.onFloor?.(n);
  }
  const saveFloor = n => { try { localStorage.setItem('village-floor', n); } catch {} };
  function stopExplore() { me.on = false; still(); if (me.obj) { drop(me.obj); me.obj = null; } me.tag?.remove(); me.tag = null; near = null; onNear(null); outside(); opts.onFloor?.(null); }
  const enter = n => (me.on ? ride(n) : opts.onEnter?.(n));
  const wait = ms => new Promise(r => setTimeout(r, ms));
  async function slide(from, to, ms) { const t0 = performance.now(); for (;;) { const k = Math.min(1, (performance.now() - t0) / ms); doorsTo(from + (to - from) * k); need(); if (k === 1) return; await wait(16); } }
  /** the elevator: doors, new floor, doors. Only moves you. A second call while it moves is ignored */
  async function ride(n, goTo) {
    if (riding || !me.on || !floorAt(n)) return false;
    if (n === room.n) { if (goTo) goDesk(goTo); return true; }
    riding = true; still(); near = null; onNear(null); const from = room.n, fast = calm();
    try {
      if (!fast) { await slide(0, 1, 220); me.x = LIFT.x; me.z = LIFT.z + 1.2; me.yaw = 0; await wait(120); await slide(1, 0, 220); canvas.classList.add('fade'); await wait(170); }
      if (!me.on) return false;
      show(n); land(); saveFloor(n); opts.onFloor?.(n);
      if (goTo) goDesk(goTo);
      canvas.classList.remove('fade');
      if (!fast) { await slide(0, 1, 260); await wait(260); await slide(1, 0, 260); }
      return true;
    } catch (e) { console.error('elevator', e); if (room?.n !== from && me.on) { try { show(from); } catch {} } land(); opts.onFloor?.(room?.n ?? from); return false; }
    finally { riding = false; canvas.classList.remove('fade'); need(); }
  }
  function goDesk(id) { const s = room.staff.find(x => x.id === id); if (!s) return; const z = [2.4, 1.7].map(k => s.z + k).find(k => !hitWall(s.x, k)); if (z === undefined) return land(); land(s.x, z); me.yaw = Math.PI; cam.yaw = s.x > 0 ? -0.5 : 0.5; cam.pitch = 0.4; }

  function walk(dt) {
    let ix = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0) + joy.x, iz = (keys.KeyS || keys.ArrowDown ? 1 : 0) - (keys.KeyW || keys.ArrowUp ? 1 : 0) + joy.y;
    if (riding) ix = iz = 0;
    const len = Math.hypot(ix, iz); if (len > 1) { ix /= len; iz /= len; }      // walking diagonally isn't faster
    const speed = (keys.ShiftLeft || keys.ShiftRight || Math.hypot(joy.x, joy.y) > 0.92 ? 10.5 : 6.2) * dt, sin = Math.sin(cam.yaw), cos = Math.cos(cam.yaw);
    const dx = (ix * cos + iz * sin) * speed, dz = (-ix * sin + iz * cos) * speed;
    if (!hitWall(me.x + dx, me.z)) me.x += dx; if (!hitWall(me.x, me.z + dz)) me.z += dz;
    me.moving = Math.hypot(dx, dz) > 0.0004;
    if (me.moving) { let d = Math.atan2(dx, dz) - me.yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); me.yaw += d * Math.min(1, dt * 13); me.step += dt * (speed / dt > 8 ? 14 : 10); }
    if (me.vy || me.y > 0) { me.vy -= 24 * dt; me.y += me.vy * dt; if (me.y <= 0) me.y = me.vy = 0; }
    const o = me.obj; o.position.set(me.x, me.y, me.z); o.rotation.y = me.yaw; swing(o, me.moving ? Math.sin(me.step) * 0.75 : 0);
    let best = null, bd = 9; for (const s of room.spots) { const d = Math.hypot(me.x - s.x, me.z - s.z); if (d < s.r && d < bd) { bd = d; best = s; } }
    if (best !== near && !riding) { near = best; onNear(best ? best.id : null, best?.label); for (const s of room.staff) s.tag.classList.toggle('near', best?.id === s.id); }
    const pos = { x: +me.x.toFixed(2), y: +me.y.toFixed(2), z: +me.z.toFixed(2), r: +me.yaw.toFixed(2), m: me.moving ? 1 : 0, f: room.n }, key = JSON.stringify(pos);
    if (key !== sent) { sent = key; onPlayerMove?.(pos); }
  }

  // ---------- camera ----------
  const orbit = { yaw: -0.24, pitch: 0.1, zoom: 1 };
  function view() {      // the whole building, whatever the window looks like
    const top = FLOORS.length * FH + 1.5, mid = top / 2, sideways = small() ? 1.5 : 4, head = opts.insets?.() || { top: 90, bottom: 100 }, free = Math.max(200, innerHeight - head.top - head.bottom);
    camera.fov = 26; camera.updateProjectionMatrix();      // from far away with a long lens: the floors stay straight
    const half = Math.tan(camera.fov * Math.PI / 360), far = Math.max((top / 2 + 0.8) / half * (innerHeight / free), (FW / 2 + 3 + sideways) / (half * camera.aspect)) * orbit.zoom + 5;
    camera.position.set(3 + Math.sin(orbit.yaw) * far, mid + Math.sin(orbit.pitch) * far, Math.cos(orbit.yaw) * far); camera.lookAt(small() ? 2.4 : 1, mid, 0);
    camera.setViewOffset(innerWidth, innerHeight, 0, (head.bottom - head.top) / 2, innerWidth, innerHeight); need();
  }
  function follow(dt) {
    const k = cam.fresh ? 1 : 1 - Math.exp(-dt * 9), px = me.x, py = me.y + 1.7, pz = me.z, cp = Math.cos(cam.pitch);
    // stay inside the room: close to a wall the camera comes nearer instead of going through it
    let d = cam.dist; const vx = Math.sin(cam.yaw) * cp, vz = Math.cos(cam.yaw) * cp, W = ROOM.w / 2 - 0.4, D = ROOM.d / 2 - 0.4;
    // (the right and front walls are only painted on the inside, so looking through them from outside is fine)
    if (vx > 0.01) d = Math.min(d, (W + 9 - px) / vx); if (vx < -0.01) d = Math.min(d, (-W - px) / vx); if (vz > 0.01) d = Math.min(d, (D + 9 - pz) / vz); if (vz < -0.01) d = Math.min(d, (-D - pz) / vz);
    const lift = Math.max(0, cam.dist - Math.max(d, 0)) * 0.32; d = Math.max(d, 2.6);
    const to = [px + vx * d, py + Math.sin(cam.pitch) * d + lift, pz + vz * d]; let far = 0;
    ['x', 'y', 'z'].forEach((a, i) => { far = Math.max(far, Math.abs(to[i] - cam[a])); cam[a] += (to[i] - cam[a]) * k; }); [px, py, pz].forEach((v, i) => { cam['t' + 'xyz'[i]] += (v - cam['t' + 'xyz'[i]]) * (cam.fresh ? 1 : 1 - Math.exp(-dt * 16)); });
    cam.fresh = false; if (camera.fov !== 50) { camera.fov = 50; camera.clearViewOffset(); camera.updateProjectionMatrix(); } camera.position.set(cam.x, cam.y, cam.z); camera.lookAt(cam.tx, cam.ty, cam.tz);
    return far > 0.012;
  }
  canvas.addEventListener('pointerdown', e => { drag = { x: e.clientX, y: e.clientY, far: 0, id: e.pointerId }; try { canvas.setPointerCapture(e.pointerId); } catch {} });
  canvas.addEventListener('pointermove', e => {
    if (!drag || e.pointerId !== drag.id) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.far += Math.abs(dx) + Math.abs(dy); drag.x = e.clientX; drag.y = e.clientY;
    if (me.on) { cam.yaw -= dx * 0.006; cam.pitch = THREE.MathUtils.clamp(cam.pitch + dy * 0.004, 0.08, 1.15); need(); }
    else { orbit.yaw = THREE.MathUtils.clamp(orbit.yaw - dx * 0.003, -0.75, 0.6); orbit.pitch = THREE.MathUtils.clamp(orbit.pitch + dy * 0.002, 0.02, 0.5); view(); }
  });
  const up = () => { if (drag) setTimeout(() => { drag = null; }); }; canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('wheel', e => { if (me.on) { cam.dist = THREE.MathUtils.clamp(cam.dist + e.deltaY * 0.01, 4, 21); need(); } else { orbit.zoom = THREE.MathUtils.clamp(orbit.zoom + e.deltaY * 0.0008, 0.55, 1.35); view(); } }, { passive: true });
  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  canvas.addEventListener('click', e => {
    if ((drag?.far || 0) > 8 || riding) return;
    mouse.set(e.clientX / innerWidth * 2 - 1, 1 - e.clientY / innerHeight * 2); ray.setFromCamera(mouse, camera);
    const h = ray.intersectObjects(room ? room.hits : tower ? tower.hits : [])[0]?.object.userData; if (!h) return;
    if (h.floor) enter(h.floor); else if (h.agent) onAgentClick(h.agent); else if (h.spot) use(h.spot.id);
  });

  // ---------- teammates: only the ones on this floor get a body ----------
  function leave(id) { const o = people[id]; if (!o) return; drop(o.obj); o.tag.remove(); delete people[id]; }
  function setOthers(list) {
    others = list; const here = new Set();
    for (const u of list) {
      if (!room || !u.pos || u.pos.flat || (u.pos.f || 0) !== room.n) continue;
      here.add(u.id); let o = people[u.id];
      if (!o) { o = people[u.id] = { obj: person(hex(u.color), look(u.name)), tag: tag('ptag', u.name), x: u.pos.x, z: u.pos.z, y: 0, r: u.pos.r || 0, step: 0 }; o.obj.position.set(o.x, 0, o.z); o.obj.rotation.y = o.r; scene.add(o.obj); }
      Object.assign(o, { tx: u.pos.x, ty: u.pos.y || 0, tz: u.pos.z, tr: u.pos.r || 0, m: u.pos.m });
    }
    for (const id of Object.keys(people)) if (!here.has(id)) leave(id);
    if (tower && !room) paintWork(); else need();
  }
  function moveOthers(dt) {
    let busy = false; const k = 1 - Math.exp(-dt * 10);
    for (const o of Object.values(people)) {
      const d = Math.hypot(o.tx - o.x, o.tz - o.z); if (d > 0.01 || o.m || Math.abs(o.ty - o.y) > 0.01) busy = true;
      o.x += (o.tx - o.x) * k; o.z += (o.tz - o.z) * k; o.y += (o.ty - o.y) * k; let t = o.tr - o.r; t = Math.atan2(Math.sin(t), Math.cos(t)); o.r += t * k;
      o.step += dt * 10; o.obj.position.set(o.x, o.y, o.z); o.obj.rotation.y = o.r; swing(o.obj, d > 0.05 ? Math.sin(o.step) * 0.75 : 0);
    }
    return busy;
  }

  // ---------- labels ----------
  const v = new THREE.Vector3(), spotAt = new WeakMap();
  function place(el, x, y, z, hide, mid = '-100%') {
    v.set(x, y, z).project(camera); const off = hide || v.z > 1, t = off ? 'none' : `translate(${((v.x + 1) / 2 * innerWidth).toFixed(1)}px,${((1 - v.y) / 2 * innerHeight).toFixed(1)}px) translate(-50%,${mid})`;
    if (spotAt.get(el) === t) return; spotAt.set(el, t); el.style.display = off ? 'none' : ''; if (!off) el.style.transform = t;
  }
  function names() {
    if (room) {
      for (const s of room.staff) { const far = me.on && Math.hypot(me.x - s.x, me.z - s.z) > 13; place(s.tag, s.top.x, s.top.y, s.top.z, far && !state[s.id]?.working); if (s.bubble) place(s.bubble, s.top.x, s.top.y + 0.75, s.top.z, false); }
      if (me.tag) place(me.tag, me.x, me.y + 2.85, me.z, false); for (const o of Object.values(people)) place(o.tag, o.x, o.y + 2.85, o.z, false);
    } else if (tower) {
      for (const t of tower.floors) { v.copy(t.pos).project(camera); const x = Math.max(small() ? 6 : 96, (v.x + 1) / 2 * innerWidth - (small() ? 0 : t.el.offsetWidth + 10)), y = (1 - v.y) / 2 * innerHeight, s = `translate(${x.toFixed(0)}px,${y.toFixed(0)}px) translate(0,-50%)`; if (spotAt.get(t.el) !== s) { spotAt.set(t.el, s); t.el.style.display = ''; t.el.style.transform = s; } }
    }
  }
  function say(id, text) {
    const s = room?.staff.find(x => x.id === id); if (!s) return;
    s.bubble?.remove(); const b = s.bubble = tag('bubble', text.length > 110 ? text.slice(0, 110) + '…' : text);
    setTimeout(() => { if (s.bubble === b) s.bubble = null; b.remove(); need(); }, 6000); need();
  }
  // work handed from one helper to another: a line in the building view, a word at the desk on a floor
  function addArc(from, to) {
    if (from === to) return;
    if (room) { const f = floorOf(to), a = agents.find(x => x.id === to); if (room.staff.some(s => s.id === from) && a) say(from, `→ ${a.name}${f.n === room.n ? '' : `, floor ${f.n}`}`); return; }
    const A = tower?.seats[from], B = tower?.seats[to]; if (!A || !B) return;
    const c = new THREE.QuadraticBezierCurve3(A.clone().add(new THREE.Vector3(0, 2, 1)), A.clone().lerp(B, 0.5).add(new THREE.Vector3(-3, 2, 9)), B.clone().add(new THREE.Vector3(0, 2, 1)));
    const m = new THREE.Mesh(new THREE.TubeGeometry(c, 20, 0.13, 5), new THREE.MeshBasicMaterial({ color: 0xffd45c })); scene.add(m); need();
    setTimeout(() => { scene.remove(m); m.geometry.dispose(); m.material.dispose(); need(); }, 2400);
  }

  // ---------- loop ----------
  function resize() { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); setRatio(ratio ? Math.min(ratio, bestRatio()) : bestRatio()); cam.fresh = true; if (!room) view(); need(); }
  addEventListener('resize', () => { if (!paused) resize(); });
  function frame(now) {
    raf = 0; if (paused || frozen) return;
    const typingNow = room && !calm() && room.staff.some(s => state[s.id]?.working);
    let dt = (now - last) / 1000;
    last = now; dirty = false; const slow = dt > 0.05 && dt < 1; dt = Math.min(Math.max(dt, 0), 0.05);
    let go = false;
    if (room) {
      if (me.on) { walk(dt); go = follow(dt) || me.moving || me.y > 0 || Object.values(keys).some(Boolean) || joy.x || joy.y; }
      go = moveOthers(dt) || go;
      if (typingNow) { const s = now / 1000; for (const t of room.staff) if (state[t.id]?.working) t.arms.rotation.x = Math.sin(s * 11 + t.x) * 0.07; }
    }
    names(); renderer.render(scene, camera); drawn++;
    // a slow machine gets a coarser picture first, and only then the hint to use 2D
    if (quality === 'auto' && go && (me.moving || riding)) { slowN = slow ? slowN + 1 : Math.max(0, slowN - 2); if (slowN > 25) { slowN = 0; if (ratio > 0.7) { setRatio(Math.max(0.6, ratio * 0.75)); dirty = true; } else if (!me.told) { me.told = true; onSlow?.(); } } }
    if (go || dirty) raf = requestAnimationFrame(frame);
    else if (typingNow) nap = setTimeout(() => { nap = 0; if (!raf && !paused && !frozen) { last = performance.now(); raf = requestAnimationFrame(frame); } }, 80);      // only hands on keyboards: a few pictures a second do
  }
  function setNight(on, instant) { night = on; const t = on ? NIGHT : DAY; scene.background = t.sky.clone(); paint.color.copy(t.k); need(); }
  setNight(false); resize();

  return {
    build(list) { agents = list; if (!tower) buildTower(); paintWork(); view(); },
    addArc, say, setNight, startExplore, stopExplore, setOthers,
    setWorking(id, on, task) { const s = state[id] || (state[id] = {}), t = String(task || ''); if (s.working === !!on && s.task === t) return; s.working = !!on; s.task = t; paintWork(); },
    pause(on) { paused = !!on; still(); canvas.style.visibility = labels.style.visibility = on ? 'hidden' : ''; if (on) { cancelAnimationFrame(raf); clearTimeout(nap); raf = nap = 0; } else { resize(); } },
    freeze(on) { frozen = !!on; still(); if (on) { cancelAnimationFrame(raf); clearTimeout(nap); raf = nap = 0; } else need(); },
    focus() {}, focusIsle() {}, stopRotate() {},
    isExploring: () => me.on, setJoy(x, y) { joy.x = x; joy.y = y; need(); }, jump, nearest: () => near?.id || null, act: use,
    floor: () => (me.on ? room.n : null), ride, landing: () => { if (me.on && !riding) land(); }, riding: () => riding,
    canWalk: (x, z) => !!room && !hitWall(x, z),
    quality: q => { if (q) { quality = q; try { localStorage.setItem('village-quality', q); } catch {} ratio = 0; resize(); } return quality; },
    // numbers for the tests and the benchmark
    info: () => ({ calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures, drawn, ratio, tags: labels.childElementCount, me: me.on ? { x: me.x, z: me.z, floor: room.n } : null, spots: room?.spots.map(s => ({ id: s.id, x: s.x, z: s.z })) || [], people: Object.keys(people).length }),
    warp(x, z) { if (me.on && !hitWall(x, z)) { me.x = x; me.z = z; cam.fresh = true; need(); return true; } return false; },
  };
}
