// directory.js - the elevator buttons and "Find a helper" are the same list: floors, who works there, who is there now
import { FLOORS, floorOf, staffOf } from './floors.js';

export function createDirectory({ esc, agents, working, people, here, go, visit, openCard, landing }) {
  const el = document.createElement('div');
  el.id = 'dirModal'; el.className = 'hidden'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', 'dirTitle');
  el.innerHTML = `<div class="dirbox"><div class="dirhead"><h2 id="dirTitle"></h2><button type="button" class="x" data-x="1" aria-label="Close">✕</button></div>
    <input type="search" id="dirFind" placeholder="Search a helper, floor or person" aria-label="Search a helper, floor or person" autocomplete="off"><div class="dirlist"></div>
    <button type="button" class="ghost" data-land="1">Stuck? Go back to the elevator</button></div>`;
  document.body.append(el);
  const list = el.querySelector('.dirlist'), find = el.querySelector('#dirFind'); let back = null, picked = '', lift = false;
  function paint() {
    const q = find.value.trim().toLowerCase(), now = here(), all = agents(), ids = all.map(a => a.id), folk = people();
    const rows = FLOORS.map(f => {
      const staff = staffOf(f, ids).map(id => all.find(a => a.id === id)), there = folk.filter(u => u.floor === f.n), hit = !q || f.name.toLowerCase().includes(q) || String(f.n) === q;
      const show = staff.filter(a => hit || a.name.toLowerCase().includes(q) || there.some(u => u.name.toLowerCase().includes(q)));
      if (!hit && !show.length) return '';
      const n = staff.filter(a => working(a.id)).length, you = f.n === now, info = [you ? 'You are here' : '', n ? `${n} working` : '', there.length ? there.map(u => u.name).join(', ') + (there.length === 1 ? ' is here' : ' are here') : ''].filter(Boolean).join(' · ');
      return `<section style="--c:${f.color}"><button type="button" class="dirfloor" data-floor="${f.n}" ${you && lift ? 'aria-current="true"' : ''}><b>${f.n}</b><span>${esc(f.name)}<small>${esc(info || 'Quiet')}</small></span></button>
        <div class="dirstaff">${show.map(a => picked === a.id ? `<span class="dirpick"><b>${esc(a.emoji)} ${esc(a.name)}</b><button type="button" data-desk="${a.id}">Go to desk</button><button type="button" data-card="${a.id}">Open card</button></span>`
          : `<button type="button" class="dirh" data-pick="${a.id}">${esc(a.emoji)} ${esc(a.name)}${working(a.id) ? ' <i class="dirdot" aria-label="working"></i>' : ''}</button>`).join('')}</div></section>`;
    }).filter(Boolean);
    list.innerHTML = rows.join('') || '<p class="dim">Nobody by that name.</p>';
  }
  function open(asLift) {
    back = document.activeElement; lift = asLift; picked = ''; find.value = '';
    el.querySelector('#dirTitle').textContent = asLift ? 'Elevator' : 'Find a helper'; el.querySelector('[data-land]').classList.toggle('hidden', !here());
    el.classList.remove('hidden'); paint();
    if (asLift || matchMedia('(pointer: coarse)').matches) (list.querySelector('[aria-current]') || list.querySelector('.dirfloor'))?.focus(); else find.focus();
  }
  function close() { if (el.classList.contains('hidden')) return; el.classList.add('hidden'); if (back?.isConnected) back.focus?.({ preventScroll: true }); }
  find.oninput = () => { picked = ''; paint(); };
  el.addEventListener('click', e => {
    if (e.target === el) return close(); const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    if (d.x) close(); else if (d.land) { close(); landing(); }
    else if (d.floor) { close(); go(+d.floor); } else if (d.pick) { picked = d.pick; paint(); list.querySelector('[data-desk]')?.focus(); }
    else if (d.desk) { close(); visit(floorOf(d.desk).n, d.desk); } else if (d.card) { close(); openCard(d.card); }
  });
  el.addEventListener('keydown', e => {
    if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); close(); return; }
    const all = [...el.querySelectorAll('button:not(.hidden), input')].filter(x => x.getClientRects().length), i = all.indexOf(document.activeElement);
    if (e.key === 'Tab') { e.preventDefault(); all[(i + (e.shiftKey ? -1 : 1) + all.length) % all.length]?.focus(); }
    else if (['ArrowDown', 'ArrowUp'].includes(e.key) && document.activeElement?.classList.contains('dirfloor')) { e.preventDefault(); const f = [...list.querySelectorAll('.dirfloor')], k = f.indexOf(document.activeElement); f[(k + (e.key === 'ArrowDown' ? 1 : -1) + f.length) % f.length].focus(); }
    else if (/^[1-6]$/.test(e.key) && document.activeElement !== find) { close(); go(+e.key); }
  });
  return { open, close, isOpen: () => !el.classList.contains('hidden'), refresh: () => { if (!el.classList.contains('hidden') && !el.contains(document.activeElement?.closest('.dirpick'))) paint(); } };
}
