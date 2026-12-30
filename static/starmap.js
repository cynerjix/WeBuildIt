// starmap.js - the Library's "star map": every library entry is a star, every book a constellation around the
// house brain in the middle. Lines = real links between entries (bright) + a light thread joining each book's stars.
// Comets only fly when a helper really reads/writes an entry (kb_activity). Click a star to open its page.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const small = () => innerWidth < 700;

function dotTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'), gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,.85)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

// stars with per-star size + colour, soft round sprites, additive
function starMaterial(tex, pixel) {
  return new THREE.ShaderMaterial({
    uniforms: { map: { value: tex }, px: { value: pixel }, time: { value: 0 } },
    vertexShader: `attribute float size; attribute float pulse; attribute vec3 color; varying vec3 vC; varying float vP; uniform float px; uniform float time;
      void main(){ vC = color; vP = pulse; vec4 mv = modelViewMatrix * vec4(position,1.0);
        float s = size * (1.0 + pulse * 0.9 + 0.08 * sin(time * 2.0 + position.x));
        gl_PointSize = s * px * (90.0 / -mv.z); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `uniform sampler2D map; varying vec3 vC; varying float vP;
      void main(){ vec4 t = texture2D(map, gl_PointCoord); gl_FragColor = vec4(mix(vC, vec3(1.0), 0.35 + vP * 0.4), t.a); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
}

export function createStarMap(renderer, host, { onEntry, agentInfo }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x07041a);
  const camera = new THREE.PerspectiveCamera(58, 1, 0.5, 900);
  camera.position.set(0, 70, 150);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.minDistance = 20; controls.maxDistance = 320;
  controls.autoRotate = true; controls.autoRotateSpeed = 0.25;
  const tex = dotTexture(), px = Math.min(devicePixelRatio, 2);
  const disposables = [tex];
  const keep = o => { disposables.push(o.geometry, o.material); scene.add(o); return o; };

  // background dust + a faint nebula band
  {
    const n = small() ? 1500 : 4000, pos = new Float32Array(n * 3), col = new Float32Array(n * 3), size = new Float32Array(n), pulse = new Float32Array(n);
    const c = new THREE.Color();
    for (let i = 0; i < n; i++) {
      const r = 180 + Math.random() * 380, th = Math.random() * Math.PI * 2, ph = Math.acos(2 * Math.random() - 1);
      pos.set([r * Math.sin(ph) * Math.cos(th), r * Math.cos(ph) * 0.6, r * Math.sin(ph) * Math.sin(th)], i * 3);
      c.setHSL(0.68 + Math.random() * 0.15, 0.6, 0.55 + Math.random() * 0.3); col.set([c.r, c.g, c.b], i * 3);
      size[i] = 4 + Math.random() * 7;   // far away, so they need a big base size
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setAttribute('size', new THREE.BufferAttribute(size, 1)); g.setAttribute('pulse', new THREE.BufferAttribute(pulse, 1));
    keep(new THREE.Points(g, starMaterial(tex, px)));
  }
  // the house brain: a dark core with a glowing accretion ring
  const core = new THREE.Group(); scene.add(core);
  {
    const ball = new THREE.Mesh(new THREE.SphereGeometry(6, 32, 24), new THREE.MeshBasicMaterial({ color: 0x000000 }));
    disposables.push(ball.geometry, ball.material); core.add(ball);
    for (const [r1, r2, c, o] of [[7, 15, 0xc084fc, 0.55], [8, 22, 0xf0abfc, 0.25], [6.4, 7.6, 0xffffff, 0.9]]) {
      const ring = new THREE.Mesh(new THREE.RingGeometry(r1, r2, 96, 1), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }));
      ring.rotation.x = Math.PI / 2.3; disposables.push(ring.geometry, ring.material); core.add(ring);
    }
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, color: 0xa855f7, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
    halo.scale.set(46, 46, 1); disposables.push(halo.material); core.add(halo);
  }

  let composer = null;
  if (!small()) {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    composer.addPass(new UnrealBloomPass(new THREE.Vector2(256, 256), 0.9, 0.55, 0.15));
    composer.addPass(new OutputPass());
  }

  // ---------- the graph ----------
  let stars = null, lines = null, nodes = [], index = {}, labels = [], tagEls = [];
  const coreLabel = document.createElement('div'); coreLabel.className = 'startag core'; coreLabel.textContent = '🧠 The house brain'; host.appendChild(coreLabel);

  function clearGraph() {
    for (const o of [stars, lines]) if (o) { scene.remove(o); o.geometry.dispose(); o.material.dispose(); }
    stars = lines = null; labels.forEach(l => l.el.remove()); labels = [];
  }

  function setGraph({ nodes: ns = [], links = [] }, books = [], cats = []) {
    clearGraph();
    nodes = ns; index = {};
    const color = new THREE.Color(), catColor = id => (cats.find(c => c.id === id) || {}).color || '#c4b5fd';
    const byBook = {};
    ns.forEach((n, i) => { index[n.id] = i; (byBook[n.book_id] ||= []).push(i); });
    const bookIds = Object.keys(byBook).sort((a, b) => byBook[b].length - byBook[a].length);
    const centers = {};
    // books sit on a flattened spiral around the core (golden angle), bigger books closer in
    bookIds.forEach((b, k) => {
      const ang = k * 2.39996, rad = 38 + k * 7 + Math.sqrt(byBook[b].length) * 2;
      centers[b] = new THREE.Vector3(Math.cos(ang) * rad, (Math.random() - 0.5) * 26, Math.sin(ang) * rad);
    });
    const pos = new Float32Array(ns.length * 3), col = new Float32Array(ns.length * 3), size = new Float32Array(ns.length), pulse = new Float32Array(ns.length);
    const seg = [];
    for (const b of bookIds) {
      const list = byBook[b], c0 = centers[b], spread = 4 + Math.sqrt(list.length) * 2.4;
      list.forEach((i, j) => {
        const n = ns[i], u = Math.random() * Math.PI * 2, v = Math.acos(2 * Math.random() - 1), r = spread * Math.cbrt(Math.random());
        const p = new THREE.Vector3(r * Math.sin(v) * Math.cos(u), r * Math.cos(v) * 0.7, r * Math.sin(v) * Math.sin(u)).add(c0);
        if (j === 0) p.copy(c0);
        pos.set([p.x, p.y, p.z], i * 3);
        color.set(catColor(n.category)); if (n.status === 'outdated' || n.status === 'rejected') color.multiplyScalar(0.35);
        col.set([color.r, color.g, color.b], i * 3);
        size[i] = (j === 0 ? 7 : 3.6) + Math.min(n.uses || 0, 20) * 0.25 + (n.status === 'verified_live' ? 1.6 : 0);
        // a light thread to the nearest earlier star of the same book (makes the constellation shape)
        if (j > 0) {
          let best = list[0], bd = Infinity;
          for (let q = 0; q < j; q++) { const o = list[q], d = (pos[o * 3] - p.x) ** 2 + (pos[o * 3 + 1] - p.y) ** 2 + (pos[o * 3 + 2] - p.z) ** 2; if (d < bd) { bd = d; best = o; } }
          seg.push(i, best, 0);
        }
      });
      const bk = books.find(x => x.id === b);
      if (labels.length < 40) {
        const el = document.createElement('div'); el.className = 'startag'; el.innerHTML = `<b></b><small></small>`;
        el.querySelector('b').textContent = bk?.title || b; el.querySelector('small').textContent = `${list.length} ${list.length === 1 ? 'idea' : 'ideas'}`;
        host.appendChild(el); labels.push({ el, at: c0.clone().add(new THREE.Vector3(0, 4, 0)) });
      }
    }
    for (const l of links) if (l.a in index && l.b in index) seg.push(index[l.a], index[l.b], 1);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setAttribute('size', new THREE.BufferAttribute(size, 1)); g.setAttribute('pulse', new THREE.BufferAttribute(pulse, 1));
    stars = new THREE.Points(g, starMaterial(tex, px)); stars.frustumCulled = false; scene.add(stars);
    const lp = new Float32Array(seg.length / 3 * 6), lc = new Float32Array(seg.length / 3 * 6);
    for (let s = 0; s < seg.length; s += 3) {
      const [a, b, real] = [seg[s], seg[s + 1], seg[s + 2]], o = s / 3 * 6;
      lp.set([pos[a * 3], pos[a * 3 + 1], pos[a * 3 + 2], pos[b * 3], pos[b * 3 + 1], pos[b * 3 + 2]], o);
      const k = real ? 0.45 : 0.3;
      lc.set([col[a * 3] * k, col[a * 3 + 1] * k, col[a * 3 + 2] * k, col[b * 3] * k, col[b * 3 + 1] * k, col[b * 3 + 2] * k], o);
    }
    const lg = new THREE.BufferGeometry();
    lg.setAttribute('position', new THREE.BufferAttribute(lp, 3)); lg.setAttribute('color', new THREE.BufferAttribute(lc, 3));
    lines = new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    lines.frustumCulled = false; scene.add(lines);
  }

  // ---------- picking ----------
  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  ray.params.Points.threshold = 1.6;
  function pick(clientX, clientY) {
    if (!stars) return null;
    const r = renderer.domElement.getBoundingClientRect();
    mouse.set(((clientX - r.left) / r.width) * 2 - 1, -((clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    ray.params.Points.threshold = Math.max(1.2, camera.position.length() / 70);
    const hit = ray.intersectObject(stars, false)[0];
    return hit ? nodes[hit.index] : null;
  }

  // ---------- comets (real activity only) ----------
  const comets = [];
  const VERB = { read: 'is reading', search: 'is searching', retrieved: 'got knowledge from', add: 'added', update: 'updated', link: 'linked',
    merge: 'merged', remove: 'removed', applied: 'used', failed: 'reported a problem with', requested: 'asked to use', dup: 'found' };
  function activity(ev) {
    const info = agentInfo(ev.agent); if (!info) return;
    const i = ev.ref in index ? index[ev.ref] : -1;
    const P = stars?.geometry.attributes.position;
    const to = i >= 0 ? new THREE.Vector3(P.getX(i), P.getY(i), P.getZ(i)) : new THREE.Vector3();
    const from = new THREE.Vector3().randomDirection().multiplyScalar(140);
    const trailN = 18, tp = new Float32Array(trailN * 3), tc = new Float32Array(trailN * 3), ts = new Float32Array(trailN), tpu = new Float32Array(trailN);
    const c = new THREE.Color(info.color).lerp(new THREE.Color(0xffffff), 0.35);
    for (let k = 0; k < trailN; k++) { tp.set([from.x, from.y, from.z], k * 3); tc.set([c.r * (1 - k / trailN), c.g * (1 - k / trailN), c.b * (1 - k / trailN)], k * 3); ts[k] = 4.5 * (1 - k / trailN) + 0.5; }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(tp, 3)); g.setAttribute('color', new THREE.BufferAttribute(tc, 3));
    g.setAttribute('size', new THREE.BufferAttribute(ts, 1)); g.setAttribute('pulse', new THREE.BufferAttribute(tpu, 1));
    const pts = new THREE.Points(g, starMaterial(tex, px)); pts.frustumCulled = false; scene.add(pts);
    const el = document.createElement('div'); el.className = 'startag comet';
    el.textContent = `${info.emoji} ${info.name} ${VERB[ev.kind] || ev.kind}${ev.text ? ': ' + ev.text : ''}`; host.appendChild(el);
    if (comets.length >= 8) killComet(comets[0]);
    comets.push({ pts, el, from, to, star: i, t: 0, life: 0 });
  }
  function killComet(cm) { scene.remove(cm.pts); cm.pts.geometry.dispose(); cm.pts.material.dispose(); cm.el.remove(); comets.splice(comets.indexOf(cm), 1); }

  const v = new THREE.Vector3();
  function place(el, at, r) {
    v.copy(at).project(camera);
    if (v.z > 1 || Math.abs(v.x) > 1.1 || Math.abs(v.y) > 1.1) { el.style.display = 'none'; return; }
    el.style.display = ''; el.style.left = ((v.x + 1) / 2 * r.width) + 'px'; el.style.top = ((1 - v.y) / 2 * r.height) + 'px';
  }
  function update(dt, now) {
    controls.update();
    core.rotation.y += dt * 0.15;
    for (const m of [stars?.material]) if (m) m.uniforms.time.value = now;
    const pulse = stars?.geometry.attributes.pulse;
    if (pulse) { for (let i = 0; i < pulse.count; i++) if (pulse.array[i] > 0) pulse.array[i] = Math.max(0, pulse.array[i] - dt * 0.4); pulse.needsUpdate = true; }
    for (const cm of [...comets]) {
      cm.life += dt; cm.t = Math.min(1, cm.t + dt / 2.2);
      const e = 1 - (1 - cm.t) ** 3, P = cm.pts.geometry.attributes.position;
      for (let k = P.count - 1; k > 0; k--) P.setXYZ(k, P.getX(k - 1), P.getY(k - 1), P.getZ(k - 1));
      const head = cm.from.clone().lerp(cm.to, e).add(new THREE.Vector3(0, Math.sin(e * Math.PI) * 18, 0));
      P.setXYZ(0, head.x, head.y, head.z); P.needsUpdate = true;
      if (cm.t >= 1 && cm.star >= 0 && pulse && !cm.hit) { pulse.array[cm.star] = 1; cm.hit = true; }
      cm.headAt = head;
      if (cm.life > 7) killComet(cm);
    }
    const r = renderer.domElement.getBoundingClientRect();
    place(coreLabel, new THREE.Vector3(0, -9, 0), r);
    for (const l of labels) place(l.el, l.at, r);
    comets.forEach((cm, k) => { if (cm.headAt) { place(cm.el, cm.headAt, r); cm.el.style.marginTop = (k * 2) + 'px'; } });
    if (composer) composer.render(); else renderer.render(scene, camera);
  }
  function resize(w, h) { camera.aspect = w / h; camera.updateProjectionMatrix(); composer?.setSize(w, h); }
  function focusOn(id) {
    const i = index[id]; if (i === undefined || !stars) return;
    const P = stars.geometry.attributes.position, p = new THREE.Vector3(P.getX(i), P.getY(i), P.getZ(i));
    controls.target.copy(p); controls.autoRotate = false;
  }
  function dispose() {
    clearGraph(); [...comets].forEach(killComet); coreLabel.remove();
    core.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); });
    disposables.forEach(d => d?.dispose?.()); controls.dispose();
    composer?.dispose?.();
  }
  return { scene, camera, controls, setGraph, pick, activity, update, resize, dispose, focusOn, hasGraph: () => !!stars, count: () => nodes.length };
}
