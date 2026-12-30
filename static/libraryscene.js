// libraryscene.js - the Library interior: a separate low-poly scene with its own renderer.
// Built when you walk in, fully disposed when you leave (the village scene is paused meanwhile, never both at once).
// Every library book is a real book on the shelves; click it to open it. Helpers only appear when they really
// read or write the library (server "kb_activity" events).
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import { createStarMap } from './starmap.js';

const WOOD = 0x7a4426, WOOD_DARK = 0x4e2a17, WALL = 0xc98b5e, FLOOR = 0xb9784a, CARPET = 0xa8323a, GOLD = 0xf5c518;
const small = () => innerWidth < 700;

export function createLibraryScene(host, opts) {
  const { onBook, onBack, agentInfo, onEntry = () => {}, onNeedGraph = () => {} } = opts;
  let mode = 'room', star = null, graphData = null;
  let renderer, scene, camera, controls, raf = 0, bookMeshes = [], hovered = null, avatars = [], tip, labels = [];
  const listeners = [];
  const on = (el, ev, fn, o) => { el.addEventListener(ev, fn, o); listeners.push([el, ev, fn, o]); };
  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  const clock = new THREE.Clock();
  const shelfSlots = [];          // where books can stand: {pos, rotY, shelfId}
  const slotOfBook = {};          // bookId -> world position (for helpers walking to it)

  function mat(c, opt = {}) { return new THREE.MeshLambertMaterial({ color: c, flatShading: true, ...opt }); }
  function box(w, h, d, c, x, y, z, parent) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), typeof c === 'object' ? c : mat(c));
    m.position.set(x, y, z); m.castShadow = !small(); m.receiveShadow = !small(); (parent || scene).add(m); return m;
  }

  function buildRoom() {
    // floor planks + carpet
    for (let i = 0; i < 14; i++) box(30, 0.2, 2.2, i % 2 ? FLOOR : 0xae6e42, 0, -0.1, -14 + i * 2.2);
    box(6, 0.04, 24, CARPET, 0, 0.02, -2);
    box(4.6, 0.05, 23, 0xc9474f, 0, 0.04, -2);
    // walls: back wall with an arched doorway (like a grand library), side walls
    box(30, 12, 0.6, WALL, 0, 6, -15);
    box(0.6, 12, 30, WALL, -15, 6, 0);
    box(0.6, 12, 30, WALL, 15, 6, 0);
    const arch = new THREE.Mesh(new THREE.TorusGeometry(2.4, 0.35, 8, 24, Math.PI), mat(WOOD_DARK));
    arch.position.set(0, 5.4, -14.6); scene.add(arch);
    box(4.8, 5.4, 0.3, 0x2b1a12, 0, 2.7, -14.65);
    const archTop = new THREE.Mesh(new THREE.CircleGeometry(2.4, 24, 0, Math.PI), mat(0x2b1a12)); archTop.position.set(0, 5.4, -14.64); scene.add(archTop);
    for (const s of [-1, 1]) box(0.5, 5.4, 0.6, WOOD_DARK, s * 2.65, 2.7, -14.55);
    // ceiling with a warm skylight
    box(30, 0.4, 30, 0x8a4f2c, 0, 12, 0);
    const sky = new THREE.Mesh(new THREE.PlaneGeometry(12, 10), new THREE.MeshBasicMaterial({ color: 0xffd9a8 }));
    sky.rotation.x = Math.PI / 2; sky.position.set(0, 11.78, -3); scene.add(sky);
    // ladder against the left shelves
    const lad = new THREE.Group();
    for (const s of [-0.45, 0.45]) box(0.12, 9, 0.12, 0xd69a4a, s, 4.5, 0, lad);
    for (let i = 0; i < 12; i++) box(0.9, 0.08, 0.1, 0xd69a4a, 0, 0.6 + i * 0.7, 0, lad);
    lad.position.set(-12.6, 0, -11.5); lad.rotation.x = -0.18; lad.rotation.y = 0.6; scene.add(lad);
    // reading table with an open book and a lamp
    box(5, 0.25, 2.6, WOOD, 0, 2.2, 2);
    for (const [x, z] of [[-2.2, 0.9], [2.2, 0.9], [-2.2, 3.1], [2.2, 3.1]]) box(0.22, 2.1, 0.22, WOOD_DARK, x, 1.05, z);
    box(1.4, 0.08, 1, 0xfff7e6, -0.7, 2.37, 2).rotation.z = 0.08;
    box(1.4, 0.08, 1, 0xfff7e6, 0.7, 2.37, 2).rotation.z = -0.08;
    lamp(1.8, 2.35, 1.6);
    // the Librarian's desk by the arch
    box(3.4, 1.4, 1.4, WOOD, -4.6, 0.7, -10.5);
    box(3.6, 0.15, 1.6, WOOD_DARK, -4.6, 1.45, -10.5);
    lamp(-5.8, 1.55, -10.6);
  }

  function lamp(x, y, z) {
    box(0.08, 0.9, 0.08, 0x2b2b2b, x, y + 0.45, z);
    const shade = new THREE.Mesh(new THREE.ConeGeometry(0.45, 0.45, 10, 1, true), new THREE.MeshBasicMaterial({ color: 0xffd27a, side: THREE.DoubleSide }));
    shade.position.set(x, y + 1.05, z); scene.add(shade);
    const l = new THREE.PointLight(0xffc27a, 1.6, 9, 1.6); l.position.set(x, y + 0.9, z); scene.add(l);
  }

  // a shelf unit: dark frame, 5 boards. Adds book slots.
  function shelfUnit(x, z, rotY, width = 5.2, shelfId = '') {
    const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY; scene.add(g);
    box(width + 0.4, 9.4, 1.2, WOOD_DARK, 0, 4.7, -0.15, g);
    box(width, 9, 1.0, 0x3a1f10, 0, 4.7, 0, g);
    for (let i = 0; i < 5; i++) {
      box(width, 0.16, 1.05, WOOD, 0, 0.5 + i * 1.8, 0.05, g);
      for (let k = 0; k < Math.floor(width / 0.42); k++) {
        const local = new THREE.Vector3(-width / 2 + 0.3 + k * 0.42, 0.58 + i * 1.8, 0.15);
        shelfSlots.push({ group: g, local, shelfId, row: i });
      }
    }
    return g;
  }

  function buildShelves() {
    const units = [];
    for (const x of [-10.5, -5.4]) units.push(shelfUnit(x, -14.1, 0, 5, 'back'));
    for (const x of [5.4, 10.5]) units.push(shelfUnit(x, -14.1, 0, 5, 'back'));
    for (const z of [-9, -3.6, 1.8]) units.push(shelfUnit(-14.1, z, Math.PI / 2, 5, 'left'));
    for (const z of [-9, -3.6, 1.8]) units.push(shelfUnit(14.1, z, -Math.PI / 2, 5, 'right'));
    return units;
  }

  function placeBooks(books) {
    // clear old books (real + filler) so re-stocking never piles up meshes
    for (const b of bookMeshes) { b.parent.remove(b); b.geometry.dispose(); b.material.dispose(); }
    if (bookMeshes.filler) { scene.remove(bookMeshes.filler); bookMeshes.filler.geometry.dispose(); bookMeshes.filler.material.dispose(); }
    bookMeshes = [];
    labels.forEach(l => l.el.remove()); labels = [];
    // real library books first (sorted: topics, researched games, your games), filler books after
    const order = { category: 0, research: 1, game: 2 };
    const list = [...books].sort((a, b) => (order[a.kind] ?? 3) - (order[b.kind] ?? 3) || a.title.localeCompare(b.title));
    let slot = 0;
    for (const b of list) {
      const s = shelfSlots[slot]; if (!s) break;
      const thick = 0.34, h = Math.min(1.55, 0.95 + Math.min(b.n || 0, 30) * 0.02);
      const m = new THREE.Mesh(new THREE.BoxGeometry(thick, h, 0.8), mat(new THREE.Color(b.color || '#888'), { emissive: 0x000000 }));
      m.position.copy(s.local).add(new THREE.Vector3(0, h / 2, 0));
      m.userData = { book: b.id, title: b.title, n: b.n || 0 };
      s.group.add(m); bookMeshes.push(m);
      // a gold band so real books stand out from filler
      const band = new THREE.Mesh(new THREE.BoxGeometry(thick + 0.02, 0.07, 0.82), mat(GOLD)); band.position.y = h * 0.3; m.add(band);
      s.group.updateMatrixWorld();
      slotOfBook[b.id] = m.getWorldPosition(new THREE.Vector3());
      slot += 1;
    }
    // filler books (one instanced mesh, cheap): spines in muted colours
    const rest = shelfSlots.slice(slot);
    const geo = new THREE.BoxGeometry(0.3, 1, 0.7);
    const filler = new THREE.InstancedMesh(geo, mat(0xffffff), rest.length * 1);
    const pal = [0x6b2d2d, 0x2d4a6b, 0x3d5a2d, 0x6b5a2d, 0x4a2d6b, 0x7a3e1d, 0x2d6b66];
    const dummy = new THREE.Object3D(), col = new THREE.Color();
    rest.forEach((s, i) => {
      const h = 0.75 + ((i * 37) % 7) * 0.08;
      s.group.updateMatrixWorld();
      dummy.position.copy(s.local).add(new THREE.Vector3(0, h / 2, 0)).applyMatrix4(s.group.matrixWorld);
      dummy.rotation.set(0, s.group.rotation.y, (i % 11 === 0) ? 0.12 : 0);
      dummy.scale.set(1, h, 1); dummy.updateMatrix();
      filler.setMatrixAt(i, dummy.matrix); filler.setColorAt(i, col.setHex(pal[(i * 5) % pal.length]));
    });
    filler.userData.filler = true;
    scene.add(filler);
    bookMeshes.filler = filler;
  }

  function person(color, label) {
    const g = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.52, 1.5, 10), mat(color)); body.position.y = 0.95; g.add(body);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.42, 12, 10), mat(0xf2c7a0)); head.position.y = 2.05; g.add(head);
    const el = document.createElement('div'); el.className = 'libtag'; el.textContent = label; host.appendChild(el);
    const anchor = new THREE.Object3D(); anchor.position.y = 2.9; g.add(anchor);
    labels.push({ el, anchor });
    scene.add(g);
    return { g, el, anchor };
  }

  function open(books) {
    if (renderer) { placeBooks(books); return; }
    renderer = new THREE.WebGLRenderer({ antialias: !small(), powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(devicePixelRatio, small() ? 1.25 : 2));
    renderer.shadowMap.enabled = !small();
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.domElement.className = 'libcanvas';
    renderer.domElement.setAttribute('aria-label', 'The Library: click a book to open it');
    host.prepend(renderer.domElement);
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x2a160c);
    scene.fog = new THREE.Fog(0x2a160c, 30, 60);
    camera = new THREE.PerspectiveCamera(52, 1, 0.1, 120);
    camera.position.set(0, 8.5, 16);
    controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 4, -6); controls.enableDamping = true;
    controls.minDistance = 6; controls.maxDistance = 24;
    controls.minPolarAngle = 0.55; controls.maxPolarAngle = 1.45;
    controls.minAzimuthAngle = -1.0; controls.maxAzimuthAngle = 1.0;
    controls.enablePan = false;
    scene.add(new THREE.HemisphereLight(0xffe2bd, 0x5a2e18, 1.15));
    const key = new THREE.DirectionalLight(0xffe0b0, 1.6); key.position.set(4, 18, 6); key.castShadow = !small();
    Object.assign(key.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, far: 40 });
    scene.add(key);
    buildRoom(); buildShelves(); placeBooks(books);
    const lib = agentInfo('librarian');
    const librarian = person(lib.color, `${lib.emoji} ${lib.name}`);
    librarian.g.position.set(-4.6, 0, -12.1);
    tip = document.createElement('div'); tip.className = 'libtip hidden'; host.appendChild(tip);
    on(renderer.domElement, 'pointermove', e => pick(e, false));
    on(renderer.domElement, 'click', e => pick(e, true));
    on(window, 'resize', resize);
    on(window, 'keydown', e => { if (e.key === 'Escape') onBack(); });
    resize();
    clock.start();
    loop();
  }

  function pick(e, click) {
    const r = renderer.domElement.getBoundingClientRect();
    if (mode === 'stars') {
      const n = star?.pick(e.clientX, e.clientY);
      renderer.domElement.style.cursor = n ? 'pointer' : '';
      if (n) { tip.textContent = n.title; tip.style.left = (e.clientX - r.left + 14) + 'px'; tip.style.top = (e.clientY - r.top + 10) + 'px'; tip.classList.remove('hidden');
        if (click) { star.focusOn(n.id); onEntry(n.id); } }
      else tip.classList.add('hidden');
      return;
    }
    mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObjects(bookMeshes, false)[0];
    const m = hit?.object;
    if (hovered && hovered !== m) { hovered.material.emissive.setHex(0); hovered.position.z = hovered.userData.z0 ?? hovered.position.z; }
    hovered = m || null;
    renderer.domElement.style.cursor = m ? 'pointer' : '';
    if (m) {
      m.material.emissive.setHex(0x3a2a00);
      if (m.userData.z0 === undefined) m.userData.z0 = m.position.z;
      m.position.z = m.userData.z0 + 0.25;   // the book slides out a little
      tip.textContent = `${m.userData.title} · ${m.userData.n} entries`;
      tip.style.left = (e.clientX - r.left + 14) + 'px'; tip.style.top = (e.clientY - r.top + 10) + 'px';
      tip.classList.remove('hidden');
      if (click) onBook(m.userData.book);
    } else tip.classList.add('hidden');
  }

  function resize() {
    if (!renderer) return;
    const w = host.clientWidth || innerWidth, h = host.clientHeight || innerHeight;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); star?.resize(w, h);
  }

  const v = new THREE.Vector3();
  function loop() {
    raf = requestAnimationFrame(loop);
    const dt = Math.min(clock.getDelta(), 0.05), now = performance.now() / 1000;
    if (mode === 'stars' && star) { labels.forEach(l => { l.el.style.display = 'none'; }); star.update(dt, now); return; }
    controls.update();
    for (const a of [...avatars]) {
      const to = a.target.clone().setY(0), p = a.p.g.position;
      const d = to.clone().sub(p);
      if (d.length() > 0.2) { p.addScaledVector(d.normalize(), Math.min(4.5 * dt, d.length())); a.p.g.lookAt(to.x, 0, to.z); a.p.g.position.y = Math.abs(Math.sin(now * 9)) * 0.12; }
      else a.p.g.position.y = 0;
      if (now > a.until) { a.p.g.parent?.remove(a.p.g); a.p.el.remove(); labels = labels.filter(l => l !== a.label); avatars = avatars.filter(x => x !== a); }
    }
    const r = renderer.domElement.getBoundingClientRect();
    for (const l of labels) {
      l.anchor.getWorldPosition(v); v.project(camera);
      l.el.style.display = v.z > 1 ? 'none' : '';
      l.el.style.left = ((v.x + 1) / 2 * r.width) + 'px'; l.el.style.top = ((1 - v.y) / 2 * r.height) + 'px';
    }
    renderer.render(scene, camera);
  }

  // a helper walks in when it really uses the library
  const VERB = { read: '📖 reading', search: '🔎 searching', retrieved: '📚 got its knowledge', add: '✍️ adding', update: '✏️ updating',
    link: '🔗 linking', merge: '🧹 merging', remove: '🗑️ removing', applied: '✅ used it', failed: '⚠️ reported', requested: '⚙️ asked to use', dup: '📖 found it already here' };
  function activity(ev) {
    if (!renderer || !ev.agent || String(ev.agent).startsWith('user:')) return;
    if (mode === 'stars') { star?.activity(ev); return; }
    const info = agentInfo(ev.agent); if (!info) return;
    if (avatars.length >= 6) { const old = avatars.shift(); old.p.g.parent?.remove(old.p.g); old.p.el.remove(); labels = labels.filter(l => l !== old.label); }
    const p = person(info.color, `${info.emoji} ${VERB[ev.kind] || ev.kind}`);
    p.g.position.set(-1 + Math.random() * 2, 0, 13);
    const target = (ev.book && slotOfBook[ev.book]) ? slotOfBook[ev.book].clone().add(new THREE.Vector3(0, 0, 2.2))
      : ['read', 'search', 'retrieved'].includes(ev.kind) ? new THREE.Vector3(-1.5 + Math.random() * 3, 0, 4.4)
        : new THREE.Vector3(-3 + Math.random() * 2, 0, -8.6);
    avatars.push({ p, target, until: performance.now() / 1000 + 9, label: labels[labels.length - 1] });
  }

  function setMode(m) {
    if (!renderer || m === mode) return mode;
    mode = m;
    if (m === 'stars') {
      controls.enabled = false;
      star = createStarMap(renderer, host, { onEntry, agentInfo });
      resize();
      if (graphData) star.setGraph(...graphData);
      onNeedGraph();   // always refresh: the library may have changed since the last look
    } else {
      star?.dispose(); star = null; controls.enabled = true; tip.classList.add('hidden');
    }
    return mode;
  }
  function setGraph(g, books, cats) { graphData = [g, books, cats]; star?.setGraph(g, books, cats); }

  function close() {
    star?.dispose(); star = null; mode = 'room';
    cancelAnimationFrame(raf); raf = 0;
    for (const [el, ev, fn, o] of listeners) el.removeEventListener(ev, fn, o);
    listeners.length = 0;
    labels.forEach(l => l.el.remove()); labels = []; avatars = []; tip?.remove();
    if (scene) scene.traverse(o => { o.geometry?.dispose(); (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => m?.dispose?.()); });
    controls?.dispose(); renderer?.dispose(); renderer?.domElement.remove();
    renderer = scene = camera = controls = null; bookMeshes = []; shelfSlots.length = 0;
    for (const k of Object.keys(slotOfBook)) delete slotOfBook[k];
  }

  return { open, close, activity, setMode, setGraph, mode: () => mode, starCount: () => star?.count() || 0,
    setBooks: books => renderer && placeBooks(books), isOpen: () => !!renderer };
}
