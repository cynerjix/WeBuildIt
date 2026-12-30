// overview.js - today's numbers as cards: jobs, tokens, cost, blocked tasks, plan, next event, activity heat grid.
// Only real numbers: from the run log (/activity) and the state the page already has. Nothing to show = it says so.
const big = n => n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e4 ? Math.round(n / 1e3) + 'K' : n.toLocaleString();
const money = n => '$' + (n && n < 0.1 ? n.toFixed(3) : n.toFixed(2));

export function createOverview(root, { esc, load, state, go }) {
  let open = false, data = null, failed = false, timer = 0, last = '';

  const card = (cls, title, body, link) => `<section class="ov ${cls}"><h2>${title}</h2>${body}${link ? `<button type="button" class="ovgo" data-go="${link[0]}">${link[1]}</button>` : ''}</section>`;
  function versus(now, was, word) {
    if (!was) return `<p class="ovsub">No ${word} yesterday</p>`;
    return `<p class="ovsub">${was === now ? 'Same as' : `${word === 'spending' ? money(was) : big(was)}`} yesterday</p>`;
  }
  function tokens(t) {
    const s = t.split, all = s.input + s.cache_write + s.cache_read + s.output;
    if (!t.tokens) return `<p class="ovbig">0</p><p class="ovsub">${t.jobs + t.failed ? 'Today\'s jobs reported no token counts' : 'Counts after the first job today'}</p>`;
    if (!all) return `<p class="ovbig">${big(t.tokens)}</p><p class="ovsub">These jobs ran before the split was logged</p>`;
    const kinds = [['cache_read', 'Reused'], ['cache_write', 'Saved for reuse'], ['input', 'New'], ['output', 'Written']];
    return `<p class="ovbig">${big(t.tokens)}</p><div class="ovbar" aria-hidden="true">${kinds.map(([k]) => s[k] ? `<i class="${k}" style="flex:${s[k]}"></i>` : '').join('')}</div>
      <ul class="ovkey">${kinds.map(([k, n]) => `<li><i class="${k}"></i>${n} <b>${big(s[k])}</b></li>`).join('')}</ul>`;
  }
  function planCard({ plan, board }) {
    if (!plan) return '<p class="ovmid">No plan yet</p><p class="ovsub">Tell the Planner what you want to build.</p>';
    const st = t => board.find(b => b.id === t.board)?.status, done = plan.tasks.filter(t => st(t) === 'done').length, n = plan.tasks.length;
    const phases = Math.max(...plan.tasks.map(t => t.phase), 1);
    const head = { pending: 'Waiting for your OK', running: `Phase ${plan.phase || 1} of ${phases}`, done: 'Finished', blocked: `Stopped in phase ${plan.phase || 1}`, interrupted: 'Paused', rejected: 'Being rewritten' }[plan.status] || plan.status;
    return `<p class="ovmid">${esc(head)}</p><div class="ovprog" role="progressbar" aria-label="Plan tasks done" aria-valuemin="0" aria-valuemax="${n}" aria-valuenow="${done}"><i style="transform:scaleX(${n ? done / n : 0})"></i></div>
      <p class="ovsub">${done} of ${n} tasks done</p><p class="ovtext">${esc(String(plan.summary || '').replace(/[*`#]/g, '').replace(/^([\s\S]{0,170})\s[\s\S]*$/, (all, cut) => all.length > 170 ? cut + '…' : all))}</p>`;
  }
  function eventCard(events) {
    const now = Date.now() / 1000, next = events.filter(e => e.end > now).sort((a, b) => a.start - b.start)[0];
    if (!next) return '<p class="ovmid">Nothing scheduled</p><p class="ovsub">Weekend boosts and holiday themes go here.</p>';
    const t = x => new Date(x * 1000).toLocaleString([], { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
    return `<p class="ovmid">${esc(next.name)}</p><p class="ovsub">${next.start <= now ? `On now, ends ${esc(t(next.end))}` : `Starts ${esc(t(next.start))}`}</p>`;
  }
  function heat({ days, heat: h }, agents) {
    const rows = agents.filter(a => h[a.id]?.some(Boolean)), quiet = agents.length - rows.length;
    if (!rows.length) return '<p class="ovmid">No jobs in the last two weeks</p><p class="ovsub">Every finished job colours a square here.</p>';
    const max = Math.max(...rows.flatMap(a => h[a.id])), level = n => !n ? 0 : Math.max(1, Math.ceil(n / max * 4));
    const day = d => new Date(d + 'T12:00').toLocaleDateString([], { month: 'short', day: 'numeric' });
    return `<div class="ovheat"><table><thead><tr><th><span class="sr">Helper</span></th>${days.map((d, i) => `<th scope="col" title="${esc(day(d))}">${i === days.length - 1 ? 'Today' : new Date(d + 'T12:00').getDate()}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(a => `<tr><th scope="row">${esc(a.emoji)} ${esc(a.name)}</th>${h[a.id].map((n, i) => `<td class="l${level(n)}" title="${esc(a.name)}, ${esc(day(days[i]))}: ${n} job${n === 1 ? '' : 's'}"><span class="sr">${n}</span></td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="ovsub">${quiet ? `${quiet} other helper${quiet === 1 ? ' has' : 's have'} had no jobs in these 14 days. ` : ''}Busiest square: ${max} job${max === 1 ? '' : 's'}.</p>`;
  }
  function render() {
    if (!open) return;
    const s = state(), blocked = s.board.filter(b => b.status === 'blocked' || b.status === 'interrupted');
    let html = `<header><h1 tabindex="-1">Overview</h1><p>${esc(s.project)}, ${new Date().toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric' })}</p></header>`;
    if (failed) html += `<p class="ovnote" role="alert">The run log can't be read right now. <button type="button" class="ovgo" data-go="retry">Try again</button></p>`;
    const t = data?.today, y = data?.yesterday;
    html += '<div class="ovgrid">' +
      card('', 'Jobs done today', t ? `<p class="ovbig">${big(t.jobs)}</p>${versus(t.jobs, y.jobs, 'jobs')}${t.failed ? `<p class="ovbad">${t.failed} didn't finish</p>` : ''}` : '<p class="ovbig">–</p>') +
      card('tok', 'Tokens today', t ? tokens(t) : '<p class="ovbig">–</p>') +
      card('', 'Cost today', t ? `<p class="ovbig">${money(t.cost)}</p>${versus(t.cost, y.cost, 'spending')}` : '<p class="ovbig">–</p>') +
      card(blocked.length ? 'alert' : '', 'Blocked tasks', `<p class="ovbig">${blocked.length}</p><p class="ovsub">${blocked.length ? esc(blocked[0].title.slice(0, 80)) : 'Nothing is stuck'}</p>`, ['board', 'Open tasks']) +
      card('plan', 'Current plan', planCard(s), ['plan', s.plan?.status === 'pending' ? 'Review the plan' : 'Open plan']) +
      card('', 'Next event', eventCard(s.events), ['plan', 'Events']) +
      card('wide', 'Helper activity', data ? heat(data, s.agents) : `<p class="ovsub">${failed ? 'No data' : 'Loading…'}</p>`) + '</div>';
    if (html !== last) { const top = root.scrollTop; root.innerHTML = last = html; root.scrollTop = top; }
  }
  async function fetchIt() { try { data = await load(); failed = false; } catch { failed = true; } render(); }
  root.addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (!b) return; if (b.dataset.go === 'retry') fetchIt(); else go(b.dataset.go); });

  return {
    isOpen: () => open,
    open: () => { open = true; root.classList.remove('hidden'); document.body.classList.add('in-over'); render(); root.querySelector('h1').focus(); fetchIt(); },
    close: () => { open = false; root.classList.add('hidden'); document.body.classList.remove('in-over'); },
    changed: () => { if (open && !timer) timer = setTimeout(() => { timer = 0; fetchIt(); }, 1500); },   // a job ended: at most one read per 1.5 s
  };
}
