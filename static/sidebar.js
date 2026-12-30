// sidebar.js - menu of the 2D view: folds down to icons, becomes a bottom bar on phones.
// Every item presses the button that already exists in the top bar, so both views do exactly the same.
const P = {   // small line icons, drawn for this app
  home: '<rect x="3" y="4" width="7" height="6" rx="2"/><rect x="14" y="14" width="7" height="6" rx="2"/><path d="M10 7h3a4 4 0 0 1 4 4v3"/>',
  team: '<circle cx="9" cy="8" r="3.500"/><path d="M2.500 20c.5-4 3-6 6.500-6s6 2 6.500 6M16 5a3.500 3.500 0 0 1 0 6.500M18 14.500c2 .8 3.200 2.600 3.500 5.500"/>',
  overview: '<rect x="3" y="3" width="8" height="10" rx="2"/><rect x="3" y="16" width="8" height="5" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="11" width="7" height="10" rx="2"/>',
  plan: '<path d="M5 6h14M5 12h9M5 18h6"/><path d="M15 17l2 2 4-5"/>',
  board: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 9h8M8 13h8M8 17h4"/>',
  create: '<path d="M4 20l11-11M14 5l1-2 1 2 2 1-2 1-1 2-1-2-2-1zM19 12l.7-1.5.8 1.5 1.5.7-1.5.8-.8 1.5-.7-1.5-1.5-.8z"/>',
  assets: '<path d="M12 15V4M8 8l4-4 4 4M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
  knowledge: '<path d="M4 5a2 2 0 0 1 2-2h5v18H6a2 2 0 0 1-2-2zM20 5a2 2 0 0 0-2-2h-5v18h5a2 2 0 0 0 2-2z"/>',
  library: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
  research: '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5M8.5 11h5M11 8.5v5"/>',
  feed: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  night: '<path d="M20 14a8 8 0 1 1-10-10 6.5 6.5 0 0 0 10 10z"/>',
  autopilot: '<rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 8V4M9 13v2M15 13v2M2 12v4M22 12v4"/>',
  handoff: '<path d="M4 7a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM12 10v5M9.500 12.500L12 15l2.500-2.500"/>',
  setup: '<circle cx="8" cy="7" r="2.500"/><circle cx="16" cy="17" r="2.500"/><path d="M10.500 7H20M4 7h1.500M4 17h9.500M18.500 17H20"/>',
  guide: '<path d="M12 3c4 2 6 6 5 11l-2 3H9l-2-3C6 9 8 5 12 3z"/><circle cx="12" cy="10" r="1.800"/><path d="M9 17l-2 4M15 17l2 4M7 13l-3 3M17 13l3 3"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.500 9.500a2.500 2.500 0 1 1 3.500 2.300c-.7.400-1 .8-1 1.700M12 16.500v.1"/>',
  view3d: '<path d="M3 18l5-8 4 5 3-4 6 7zM16 7.500a1.500 1.500 0 1 0 0-3 1.500 1.500 0 0 0 0 3z"/>',
  fold: '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16M16 9l-3 3 3 3"/>',
  more: '<path d="M5 7h14M5 12h14M5 17h14"/>',
};
const icon = n => `<svg viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;
const ITEMS = [   // [id, label, the real button, its badge]
  ['home', 'Helpers'], ['overview', 'Overview'], ['team', 'Team', '.nb[data-panel=team]', 'teamBadge'], null,
  ['plan', 'Plan', '.nb[data-panel=plan]', 'planBadge'], ['board', 'Tasks', '.nb[data-panel=board]', 'boardBadge'],
  ['create', 'Create', '.nb[data-panel=create]', 'createBadge'], ['assets', 'Needs you', '.nb[data-panel=assets]', 'assetBadge'], null,
  ['knowledge', 'Knowledge', '.nb[data-panel=knowledge]', 'kbBadge'], ['library', 'Asset library', '.nb[data-panel=library]'],
  ['research', 'Game research', '#dashBtn'], ['feed', 'Activity', '.nb[data-panel=feed]'], null,
  ['night', 'Night shift', '#nightBtn'], ['autopilot', 'Autopilot', '#autoPilot'], ['handoff', 'Import design', '#handoffBtn'],
  ['guide', 'First game', '#guideBtn'], ['setup', 'Setup', '.nb[data-panel=setup]', 'setupBadge'], ['help', 'Help', '#helpBtn'], ['view3d', '3D office'],
];
const ON_PHONE = ['home', 'team', 'overview', 'plan', 'board'];

export function createSidebar(root, { onGo }) {
  const q = s => document.querySelector(s);
  root.innerHTML = `<div class="sblist">${ITEMS.map(i => i ? `<button type="button" class="sb${ON_PHONE.includes(i[0]) ? ' main' : ''}" data-go="${i[0]}" title="${i[1]}">${icon(i[0])}<span>${i[1]}</span><i class="sbn hidden"></i></button>`
    : '<hr>').join('')}</div><button type="button" class="sb fold" aria-expanded="false">${icon('fold')}${icon('more')}<span>Fold menu</span><i class="sbn dot hidden"></i></button>`;
  const btn = id => root.querySelector(`[data-go=${id}]`), fold = root.querySelector('.fold');
  const phone = () => innerWidth < 700;
  let wide = false, where = 'home';
  try { wide = localStorage.getItem('village-side') === 'wide'; } catch {}

  function paint() {
    const open = phone() ? root.classList.contains('sheet') : wide;
    root.classList.toggle('wide', wide && !phone());
    document.body.classList.toggle('side-wide', wide && !phone());
    fold.setAttribute('aria-expanded', String(open));
    fold.setAttribute('aria-label', phone() ? (open ? 'Close menu' : 'More') : open ? 'Fold menu' : 'Unfold menu');
    fold.title = fold.getAttribute('aria-label');
    fold.querySelector('span').textContent = phone() ? 'More' : 'Fold menu';
  }
  function closeSheet() { if (root.classList.contains('sheet')) { root.classList.remove('sheet'); paint(); } }
  fold.onclick = () => {
    if (phone()) root.classList.toggle('sheet');
    else { wide = !wide; try { localStorage.setItem('village-side', wide ? 'wide' : 'slim'); } catch {} }
    paint(); dispatchEvent(new Event('resize'));   // the canvas makes room
  };
  root.addEventListener('click', e => {
    const b = e.target.closest('[data-go]'); if (!b) return;
    const it = ITEMS.find(i => i && i[0] === b.dataset.go);
    closeSheet();
    onGo(it[0], it[2] ? () => q(it[2]).click() : null);
  });
  addEventListener('keydown', e => { if (e.key === 'Escape' && root.classList.contains('sheet')) { closeSheet(); fold.focus(); e.stopImmediatePropagation(); } }, true);
  document.addEventListener('pointerdown', e => { if (!root.contains(e.target)) closeSheet(); });
  addEventListener('resize', () => { if (!phone()) root.classList.remove('sheet'); paint(); });

  // badges and on/off copy the real buttons, only when those change
  function mirror() {
    for (const it of ITEMS) {
      if (!it) continue;
      const src = it[3] && document.getElementById(it[3]), b = btn(it[0]), n = b.querySelector('.sbn');
      if (src) {
        const show = !src.classList.contains('hidden'), t = src.textContent;
        n.classList.toggle('hidden', !show); if (n.textContent !== t) n.textContent = t;
      }
      if (it[0] === 'night' || it[0] === 'autopilot') { const on = q(it[2]).classList.contains('on'); b.classList.toggle('lit', on); b.setAttribute('aria-pressed', String(on)); }
    }
    fold.querySelector('.dot').classList.toggle('hidden', !ITEMS.some(i => i && !ON_PHONE.includes(i[0]) && !btn(i[0]).querySelector('.sbn').classList.contains('hidden')));
  }
  const eyes = new MutationObserver(mirror);
  for (const it of ITEMS) if (it) for (const el of [it[3] && document.getElementById(it[3]), /night|autopilot/.test(it[0]) && q(it[2])])
    if (el) eyes.observe(el, { attributes: true, attributeFilter: ['class'], childList: true, characterData: true, subtree: true });
  mirror(); paint();

  return { active: id => {
    if (!btn(id)) id = 'home';
    if (id === where && btn(id).classList.contains('on')) return;
    where = id;
    root.querySelectorAll('[data-go]').forEach(b => { const on = b.dataset.go === id; b.classList.toggle('on', on); if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
  }, target: id => btn(id) };
}
