// team.js - the Team panel: who is here, what do they want, and how do friends join. The same panel opens from 2D and 3D.
const ROLE = { owner: 'Owner', editor: 'Editor', reviewer: 'Reviewer', viewer: 'Viewer' };
const ASK = { asked: ['Waiting for the owner', 'wait'], queued: ['Up next', 'wait'], working: ['Working', 'busy'], interrupted: ['Interrupted', 'bad'], done: ['Done', 'ok'], blocked: ['Needs a look', 'bad'],
  declined: ['Not now', 'off'], cancelled: ['Cancelled', 'off'], stopped: ['Stopped', 'bad'] };
const uid = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2, 12)).replace(/-/g, '');
const ago = t => { const s = Math.max(0, Date.now() / 1000 - t); return s < 60 ? 'just now' : s < 3600 ? `${s / 60 | 0} min ago` : s < 86400 ? `${s / 3600 | 0} h ago` : `${s / 86400 | 0} d ago`; };
const left = t => { const s = t - Date.now() / 1000; return s < 3600 ? `${Math.max(1, s / 60 | 0)} min left` : `${s / 3600 | 0} h left`; };

export function createTeam(root, { esc, toast, askYes, agents, demo, me, onChange, myFloor = () => null, onVisit, onMeet }) {
  const shareFocus = () => { try { return localStorage.getItem('village-share-focus') !== '0'; } catch { return true; } };
  let st = null, loading = false, again = false;
  root.innerHTML = '<div data-s="top"></div><div data-s="pair"></div><div data-s="start"></div><div data-s="people"></div><div data-s="reviewsHead"></div><div data-s="reviews" class="tmlist"></div><div data-s="ask"></div><div data-s="asks"></div><div data-s="mine"></div><div data-s="mineForm"></div><div data-s="invite"></div><div data-s="open"></div><div data-s="recent"></div><div data-s="more"></div>';
  const S = n => root.querySelector(`[data-s=${n}]`);
  const q = (n, s) => S(n).querySelector(s);

  // a part is only redrawn when it changed. Text you are typing, open details and the scroll position stay
  const last = {}, notes = {};
  function fill(el, html) {
    const act = document.activeElement, key = el.contains(act) ? act.dataset.key : null, sel = key && 'selectionStart' in act ? [act.selectionStart, act.selectionEnd] : null;
    const open = [...el.querySelectorAll('details[open][data-key]')].map(d => d.dataset.key), box = root.parentElement?.closest('.pbody'), top = box?.scrollTop;
    el.innerHTML = html;
    for (const k of open) { const d = el.querySelector(`details[data-key="${CSS.escape(k)}"]`); if (d) { d.open = true; if (d.dataset.diff) showDiff(d); } }
    if (key) { const n = el.querySelector(`[data-key="${CSS.escape(key)}"]`); n?.focus({ preventScroll: true }); if (sel && n) try { n.setSelectionRange(...sel); } catch {} }
    if (box) box.scrollTop = top;
  }
  function put(n, html) { if (last[n] === html) return; last[n] = html; fill(S(n), html); }
  function cards(n, list, html) {   // one box per card, so an open preview doesn't reload when another card changes
    const el = S(n), want = new Set(list.map(x => 'c-' + x.name));
    for (const c of [...el.children]) if (!want.has(c.dataset.card)) { delete last[c.dataset.card]; c.remove(); }
    list.forEach((x, i) => { const id = 'c-' + x.name, h = html(x); let c = [...el.children].find(y => y.dataset.card === id);
      if (!c) { c = document.createElement('div'); c.dataset.card = id; c.className = 'tmcard'; }
      if (el.children[i] !== c) el.insertBefore(c, el.children[i] || null);
      if (last[id] !== h) { last[id] = h; fill(c, h); } });
  }

  async function load() {   // one request at a time; news that arrives meanwhile means one more round
    again = true;
    if (loading) return;
    loading = true;
    while (again) {
      again = false;
      try {
        if (demo()) st = demoTeam();
        else { const r = await fetch('/team/state'); if (!r.ok) throw Error(r.status); st = await r.json(); }
        paint(); onChange(st);
      } catch (e) { console.warn('team state', e); }
    }
    loading = false;
  }
  const pending = new Map();      // sent, but no answer came back: ask what happened before anyone presses again
  async function call(body) {
    const r = await fetch('/team/do', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return [r.ok, await r.json()];
  }
  async function act(action, payload = {}, btn) {
    if (demo()) { toast('Demo: on your PC this works with real people', 'plan'); return null; }
    if (!['synced', 'syncing', 'connecting'].includes(syncNow)) { toast('You\'re offline. Wait until it says Synced, then press again.', 'blk'); return null; }
    if (btn) btn.disabled = true;
    const request = uid();
    try {
      const [ok, d] = await call({ request, action, payload, game: st?.game_id });
      if (!ok || !d.ok) { toast(d.error || 'That didn\'t work.', 'err'); load(); return null; }
      return d;
    } catch { pending.set(request, action); toast('The connection dropped while sending. Checking what happened…', 'blk'); return null; }
    finally { if (btn) btn.disabled = false; }
  }
  async function reconnected() {
    for (const [request, action] of [...pending]) {
      try {
        const [ok, d] = await call({ request, action, check: true }); if (!ok) continue;
        pending.delete(request);
        const what = { ask: 'Your request', comment: 'Your comment', vote: 'Your vote', decide: 'Your decision', install: 'The install' }[action] || 'Your last change';
        toast(d.outcome?.ok ? `${what} did arrive.` : d.outcome ? `${what}: ${d.outcome.error || 'still running'}` : `${what} didn't arrive. Nothing happened, you can send it again.`, d.outcome?.ok ? 'plan' : 'blk');
      } catch {}
    }
    load();
  }
  let syncNow = 'connecting', syncLabel = 'Connecting…';
  function sync(state, label) { syncNow = state; syncLabel = label; if (st) top(); }

  function top() {
    const here = st.on ? st.members.filter(m => m.online) : [], pcs = new Set(here.flatMap(m => m.sessions.map(s => s.device))).size, bad = !['synced', 'syncing', 'connecting'].includes(syncNow);
    put('top', st.on ? `<p class="tmhead"><b>${esc(st.game)}</b><span>${here.length} ${here.length === 1 ? 'person' : 'people'} · ${pcs} computer${pcs === 1 ? '' : 's'}${st.runners?.length ? ` · ${st.runners.filter(r => r.online).length} running helpers` : ''}</span></p>
      <p class="tmhead tmstate"><span class="tmst ${bad ? 'bad' : 'ok'}">${bad ? '⚠️' : '✓'} ${esc(syncLabel)}</span><span>Game version ${st.revision || 1} · ${esc(st.studio?.text || '')}</span></p>` : '');
  }
  function paint() {
    const on = st.on, owner = st.me.role === 'owner';
    top();
    put('pair', st.pair ? `<div class="tmcard hot" role="alert"><b>${esc(st.pair.device)} wants to join as you</b><p>Allow it only if that computer shows this number:</p><div class="tmcode">${esc(st.pair.code)}</div>
      <div class="row"><button class="ghost sm" data-pair="0">No</button><button class="gold sm grow" data-pair="1">Allow this computer</button></div></div>` : '');
    if (!on) start(); else S('start').innerHTML = last.start = '';
    put('people', on ? people(owner) : '');
    put('reviewsHead', on ? `<h3 class="sect">Reviews</h3>${st.reviews.length ? '' : '<p class="dim">Previews and proposed changes show up here.</p>'}` : '');
    cards('reviews', on ? st.reviews : [], x => (x.kind === 'change' ? change(x, owner) : review(x, owner)));
    put('mine', on ? computers(owner) : '');
    forms(on, owner);
    put('asks', on ? asks(owner) : '');
    put('open', on && owner ? invites() : '');
    put('recent', on && st.recent?.length ? `<details data-key="recent"><summary>What happened lately</summary>${st.recent.map(e => `<p class="small"><b>${esc(e.name || 'Someone')}</b> ${esc(e.text)} <span class="dim">${ago(e.at)}</span></p>`).join('')}</details>` : '');
  }
  function start() {
    if (last.start === 'on') return;
    last.start = 'on';
    S('start').innerHTML = `<h3 class="sect">Build together</h3>
      <p>Up to ${st.limit} people on one game. Each friend opens a link in their browser: no install, no password, and they only see this game.</p>
      <form class="tmform"><label>Your name<input name="name" maxlength="24" required value="${esc(st.owner_name || me.name || '')}"></label>
      <label>Web address of your village<input name="url" type="url" placeholder="https://village.example.com" value="${esc(st.public_url || '')}"></label>
      <p class="dim small">Friends reach your PC through this address. To try it out, start share.bat and paste the https link it shows. You can add it later.</p>
      <button class="gold" type="submit">Share ${esc(st.game)}</button></form>`;
    q('start', 'form').onsubmit = async e => {
      e.preventDefault(); const f = new FormData(e.target), b = e.target.querySelector('button');
      if (demo()) { toast('Demo: on your PC this starts sharing', 'plan'); return; }
      b.disabled = true;
      try {
        const r = await fetch('/team/share', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: f.get('name'), url: f.get('url'), color: me.color, device: 'Host PC' }) });
        const d = await r.json(); if (!r.ok) throw Error(d.error);
        location.reload();
      } catch (er) { toast(er.message, 'err'); b.disabled = false; }
    };
  }
  function people(owner) {
    return `<h3 class="sect">People</h3><ul class="tmlist">${st.members.map(m => {
      const s = m.sessions[0], look = agents().find(a => a.id === s?.focus), place = !m.online ? 'Offline' : (s?.view === '3d' ? (s.floor ? `Floor ${s.floor}` : 'In the 3D view') : 'In the 2D view') + (look && m.id !== st.me.id ? `, looking at ${look.name}` : ''), mine = m.id === st.me.id;
      return `<li class="tmcard"><div class="tmrow"><span class="pp" style="background:${esc(m.color)}" aria-hidden="true">${esc(m.name[0]?.toUpperCase())}</span>
        <div class="grow"><b>${esc(m.name)}${mine ? ' (you)' : ''}</b><small class="dim">${ROLE[m.role]} · <span class="dot ${m.online ? 'ok' : ''}"></span>${esc(place)}</small></div>
        ${!mine && s?.floor ? `<button class="ghost sm" data-key="vi${m.id}" data-visit="${s.floor}">Visit floor ${s.floor}</button>` : ''}${!mine && m.online && myFloor() ? `<button class="ghost sm" data-key="me${m.id}" data-meet="${m.id}">Ask to come here</button>` : ''}
        ${owner && m.role !== 'owner' ? `<button class="ghost sm" data-key="rm${m.id}" data-remove="${m.id}">Remove</button>` : ''}</div>
        ${owner && m.role !== 'owner' ? `<div class="row tmset"><label>Role<select data-key="ro${m.id}" data-role="${m.id}">${['viewer', 'reviewer', 'editor'].map(r => `<option value="${r}" ${r === m.role ? 'selected' : ''}>${ROLE[r]}</option>`).join('')}</select></label>
          ${m.role === 'editor' ? `<label>Jobs on your plan<select data-key="hj${m.id}" data-jobs="${m.id}">${[0, 3, 10, 25].concat([0, 3, 10, 25].includes(m.host_jobs) ? [] : [m.host_jobs]).map(n => `<option value="${n}" ${n === m.host_jobs ? 'selected' : ''}>${n ? n + ' a day' : 'Ask me first'}</option>`).join('')}</select></label>` : ''}</div>` : ''}
        ${m.devices.length ? `<details data-key="dv${m.id}"><summary>${m.devices.length} device${m.devices.length === 1 ? '' : 's'}</summary>${m.devices.map(d => `<div class="tmrow"><span class="dot ${d.online ? 'ok' : ''}"></span><span class="grow">${esc(d.name)}${d.this ? ' (this one)' : ''}</span>
          <button class="ghost sm" data-key="so${d.id}" data-out="${d.id}">Sign out</button></div>`).join('')}</details>` : ''}</li>`; }).join('')}</ul>
      ${st.members.length === 1 && owner ? '<p class="dim">You\'re the only one here. Invite someone below.</p>' : ''}`;
  }
  const say = x => {   // comments, votes and the text box: the same on every card
    const mine = x.votes.find(v => v.member === st.me.id)?.vote, n = notes[x.name] || (notes[x.name] = { text: '', rev: x.rev }), owner = st.me.role === 'owner', k = esc(x.name);
    const good = x.votes.filter(v => v.vote === 'good'), change = x.votes.filter(v => v.vote === 'change'), names = l => l.map(v => esc(v.name)).join(', ');
    return { seen: `${good.length ? `<p class="small">👍 ${names(good)}</p>` : ''}${change.length ? `<p class="small">✏️ ${names(change)}</p>` : ''}
      ${x.comments.length ? `<details data-key="com${k}" open><summary>${x.comments.length} comment${x.comments.length === 1 ? '' : 's'}</summary>${x.comments.map(c => `<p class="tmtext small"><b>${esc(c.name)}</b>${c.rev !== x.rev ? ` <span class="dim">(on version ${c.rev})</span>` : ''} ${esc(c.text)}</p>`).join('')}</details>` : ''}`,
    box: st.me.role === 'viewer' ? '' : `${n.text && n.rev !== x.rev ? `<p class="tmst wait">A newer version is ready. Your text was written for version ${n.rev}.</p>` : ''}
      <textarea rows="2" maxlength="2000" data-key="txt${k}" data-note="${k}" aria-label="Your comment" placeholder="${owner && x.state === 'review' ? 'Comment, or what should change' : 'Write a comment'}">${esc(n.text)}</textarea>`,
    buttons: st.me.role === 'viewer' ? '' : `<button class="ghost sm" data-key="cm${k}" data-say="${k}">Comment</button>${x.state === 'review' && !owner ? `<button class="ghost sm" aria-pressed="${mine === 'good'}" data-key="vg${k}" data-vote="good" data-of="${k}">👍 Looks good</button><button class="ghost sm" aria-pressed="${mine === 'change'}" data-key="vc${k}" data-vote="change" data-of="${k}">✏️ Needs work</button>` : ''}` };
  };
  function change(x, owner) {   // code from a friend's computer: a proposal until the owner adds it
    const k = esc(x.name), a = agents().find(g => g.id === x.author), s = say(x), mine = x.owner_id === st.me.id, open = x.added === 'open', clash = x.conflicts.length;
    const label = x.added === 'added' ? ['In the game', 'ok'] : x.added === 'taken back' ? ['Taken back', 'off'] : x.state === 'changes' ? ['Changes wanted', 'bad'] : clash ? ['Conflict', 'bad'] : ['To review', 'wait'];
    return `<div class="tmrow"><div class="grow"><b>${esc(x.title)}</b><small class="dim">Version ${x.rev} · ${esc(x.by)} with ${esc(a ? `${a.emoji} ${a.name}` : x.author)} · ${ago(x.created)}</small></div><span class="tmst ${label[1]}">${label[0]}</span></div>
      ${x.summary ? `<p class="tmtext">${esc(x.summary)}</p>` : ''}
      <ul class="tmfiles">${x.files.map(f => `<li><code>${esc(f.path)}</code> <span class="dim">${f.kind}</span>${x.conflicts.includes(f.path) ? ' <span class="tmst bad">changed in the game since</span>' : ''}</li>`).join('')}</ul>
      ${x.checks.map(([n, ok, why]) => `<p class="small">${ok ? '✅' : ok === null ? '•' : '⚠️'} ${ok === null ? esc(why) : esc(n)}${ok === false ? `<br><code class="tmtext">${esc(why)}</code>` : ''}</p>`).join('')}
      ${st.me.role !== 'viewer' ? `<details data-key="dif${k}" data-diff="${k}" data-rev="${x.rev}"><summary>${clash ? 'Compare both versions' : 'See what changes'}</summary><div class="tmdiff"></div></details>` : ''}
      ${clash ? `<p><b>${esc(x.last?.who || 'Someone')}</b> ${esc(x.last?.what || 'changed the game')} while this was being made. Nothing was overwritten: both versions are kept.</p>` : ''}
      ${x.state === 'changes' ? `<p>${esc(x.decided_by)} wants changes: “${esc(x.note)}”</p>` : ''}${s.seen}${s.box}<div class="row">${s.buttons}
      ${open && x.state !== 'approved' && clash && (mine || owner) ? `<button class="ghost sm" data-key="mg${k}" data-merge="${k}">Combine both</button>` : ''}
      ${open && mine && (clash || x.state === 'changes') ? `<button class="${owner ? 'ghost' : 'gold'} sm" data-key="rd${k}" data-redo="${k}">New version on my plan</button>` : ''}
      ${open && x.state === 'review' && owner ? `<button class="ghost sm" data-key="cn${k}" data-cno="${k}">Ask for changes</button>${clash ? '' : `<button class="gold sm grow" data-key="ad${k}" data-add="${k}">Add to the game</button>`}` : ''}
      ${x.added === 'added' && owner ? `<button class="ghost sm" data-key="tb${k}" data-back="${k}">↩️ Take back</button>` : ''}</div>
      ${x.added === 'added' ? '<p class="dim small">The files are in the game folder. Rojo brings them into Studio; test them there before you publish.</p>' : ''}`;
  }
  async function showDiff(det) {
    const el = det.querySelector('.tmdiff'); if (el.dataset.of === det.dataset.rev + st.revision) return;
    el.textContent = 'Loading…';
    try {
      const r = await fetch(`/team/change/${det.dataset.diff}/${det.dataset.rev}`), d = await r.json(); if (!r.ok) throw Error(d.error);
      const paint = t => esc(t).split('\n').map(l => `<span class="${l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : l[0] === '@' ? 'at' : ''}">${l || ' '}</span>`).join('');
      el.innerHTML = d.files.map(f => `<p><code>${esc(f.path)}</code></p>${f.since !== undefined ? '<p class="small dim">Changed in the game since:</p><pre tabindex="0">' + paint(f.since) + '</pre><p class="small dim">This proposal:</p>' : ''}<pre tabindex="0">${paint(f.diff) || 'No text difference'}</pre>`).join('');
      el.dataset.of = det.dataset.rev + st.revision;
    } catch (e) { el.textContent = e.message; }
  }
  root.addEventListener('toggle', e => { if (e.target.dataset?.diff && e.target.open) showDiff(e.target); }, true);
  const RUN = { ready: ['Ready', 'ok'], working: ['Working', 'busy'], paused: ['Paused', 'wait'], offline: ['Offline', 'off'] };
  function computers(owner) {
    const list = st.runners || [], names = r => r.roles.map(id => agents().find(a => a.id === id)?.name || id).join(', ');
    if (!list.length && !['editor', 'owner'].includes(st.me.role)) return '';
    return `<h3 class="sect">Computers that run helpers</h3>${list.length ? `<ul class="tmlist">${list.map(r => { const mine = r.member === st.me.id, [t, c] = RUN[r.state] || RUN.offline;
      return `<li class="tmcard"><div class="tmrow"><div class="grow"><b>${esc(r.name)}</b><small class="dim">${mine ? 'Yours' : esc(r.member_name) + '\'s'} · ${esc(names(r))}</small></div><span class="tmst ${c}">${t}</span></div>
        ${mine ? `<p class="small dim">${r.today} of ${r.day} jobs used in the last 24 hours · up to $${r.usd} each · ${r.pool ? 'other editors may ask' : 'only you may ask'}</p>` : ''}
        ${mine || owner ? `<div class="row">${mine ? `<button class="ghost sm" data-key="rp${r.id}" data-rpause="${r.id}" data-on="${r.paused ? '' : 1}">${r.paused ? 'Resume' : 'Pause'}</button>` : ''}<button class="ghost sm" data-key="rx${r.id}" data-roff="${r.id}">Disconnect</button></div>` : ''}</li>`; }).join('')}</ul>` : '<p class="dim">Nobody connected a computer yet.</p>'}`;
  }
  function review(x, owner) {
    const a = agents().find(g => g.id === x.author), s = say(x);
    const label = { review: ['To review', 'wait'], approved: ['Approved', 'ok'], changes: ['Changes wanted', 'bad'] }[x.state], ins = x.install;
    const insText = !ins ? '' : { running: `${esc(ins.by)} is installing it in Studio…`, done: `Installed by ${esc(ins.by)}.`, failed: `The install didn't finish: ${esc(ins.result)}`, unsure: esc(ins.result) }[ins.state];
    return `<div class="tmrow"><div class="grow"><b>${esc(x.name.replace(/[-_]/g, ' '))}</b><small class="dim">Version ${x.rev} · by ${esc(a ? `${a.emoji} ${a.name}` : x.author)} · ${ago(x.created)}</small></div><span class="tmst ${label[1]}">${label[0]}</span></div>
      <details data-key="look${esc(x.name)}"><summary>Look at it</summary><iframe class="tmframe" title="Preview of ${esc(x.name)}" sandbox="allow-scripts" loading="lazy" src="${esc(x.url)}?v=${x.rev}"></iframe><a href="${esc(x.url)}" target="_blank" rel="noopener">Open in a new tab</a></details>
      ${x.state !== 'review' ? `<p>${esc(x.decided_by)} ${x.state === 'approved' ? 'approved this version' : `wants changes: “${esc(x.note)}”`}</p>` : ''}
      ${insText ? `<p>${insText}</p>` : ''}
      ${s.seen}${s.box}<div class="row">${s.buttons}
        ${x.state === 'review' && owner ? `<button class="ghost sm" data-key="rc${esc(x.name)}" data-decide="0" data-of="${esc(x.name)}">Ask for changes</button><button class="gold sm grow" data-key="ap${esc(x.name)}" data-decide="1" data-of="${esc(x.name)}">Approve</button>` : ''}</div>
      ${owner && x.state === 'approved' && x.installer && (!ins || ins.state === 'failed') ? `<div class="row"><button class="gold sm grow" data-key="in${esc(x.name)}" data-install="${esc(x.name)}">Install in Studio</button></div><p class="dim small">Runs ${esc(x.files.find(f => f.endsWith('.lua')) || '')} once in the open place, on your plan.</p>` : ''}
      ${owner && ins?.state === 'unsure' ? `<div class="row"><button class="ghost sm" data-key="ir${esc(x.name)}" data-ireset="${esc(x.name)}">I looked: it's not installed</button></div>` : ''}`;
  }
  function forms(on, owner) {
    const kind = !on ? '' : st.me.role;
    if (last.forms === kind) { if (owner && on) addressLine(); return; }
    last.forms = kind;
    S('ask').innerHTML = on && ['editor', 'owner'].includes(st.me.role) ? `<h3 class="sect">Ask for work</h3><form class="tmform"><label>Helper<select name="agent">${agents().map(a => `<option value="${a.id}">${esc(a.emoji)} ${esc(a.name)}</option>`).join('')}</select></label>
      <label>What should they do?<textarea name="text" rows="3" maxlength="4000" required placeholder="e.g. Make a checkpoint flag for the harbor"></textarea></label>
      <label>Who runs it<select name="where"></select></label><details><summary>Files it will change (optional)</summary><label>One per line. Jobs that change the same files take turns.<textarea name="targets" rows="2" placeholder="src/client/ui/Shop.luau"></textarea></label></details><p class="dim small" id="tmPays"></p><button class="gold" type="submit">Send request</button></form>` : '';
    if (q('ask', 'form')) q('ask', 'form').onsubmit = async e => { e.preventDefault(); const f = new FormData(e.target);
      const d = await act('ask', { agent: f.get('agent'), text: f.get('text'), where: f.get('where'), targets: f.get('targets') }, e.target.querySelector('button')); if (d) { e.target.text.value = ''; toast(d.state === 'asked' ? 'Sent. The owner decides if it runs.' : 'Sent. It starts as soon as there is room.', 'plan'); } };
    if (q('ask', 'form')) q('ask', 'form').agent.onchange = q('ask', 'form').where.onchange = places;
    S('mineForm').innerHTML = on && ['editor', 'owner'].includes(st.me.role) ? `<details data-key="addrun"><summary>Use this or another computer of mine for my helpers</summary><form class="tmform" data-f="runner">
        <p class="small">Jobs you allow run there with your own Claude plan. They only see this game's text files in a throwaway folder, and what they make comes back as a proposal. It needs Python and Claude Code.</p>
        <fieldset class="tmroles"><legend>Which helpers</legend>${st.run_roles.map(id => { const a = agents().find(x => x.id === id); return a ? `<label class="tmcheck"><input type="checkbox" name="roles" value="${id}" ${id === 'scripter' ? 'checked' : ''}> ${esc(a.emoji)} ${esc(a.name)}</label>` : ''; }).join('')}</fieldset>
        <div class="row"><label>Jobs a day<select name="day"><option>3</option><option selected>10</option><option>30</option></select></label><label>At once<select name="slots"><option>1</option><option>2</option><option>3</option></select></label>
          <label>Most per job<select name="usd"><option value="1">$1</option><option value="2" selected>$2</option><option value="5">$5</option></select></label></div>
        <label class="tmcheck"><input type="checkbox" name="pool"> Other editors may use it too (on my plan)</label><button class="gold" type="submit">Make link for that computer</button></form><div id="tmRun"></div></details>` : '';
    const rf = q('mineForm', 'form');
    if (rf) rf.onsubmit = async e => { e.preventDefault(); const f = new FormData(rf), d = await act('runner_offer', { roles: f.getAll('roles'), day: +f.get('day'), slots: +f.get('slots'), usd: +f.get('usd'), pool: !!f.get('pool') }, rf.querySelector('button'));
      if (d) q('mineForm', '#tmRun').innerHTML = `<div class="tmcard hot"><p><b>1.</b> On that computer, download <a href="${esc(d.download)}">runner.py</a>.</p><p><b>2.</b> Open a terminal in the download folder and paste this within 15 minutes:</p>
        <textarea readonly rows="3" aria-label="Command">python runner.py "${esc(d.link)}"</textarea><button type="button" class="gold sm" data-copycmd="1">Copy command</button><p><b>3.</b> It shows the limits and asks you to type yes. Leave the window open.</p></div>`; };
    S('invite').innerHTML = on && owner ? `<h3 class="sect">Invite a friend</h3><form class="tmform" data-f="invite"><div class="row"><label class="grow">Name<input name="label" maxlength="24" placeholder="Sam" required></label>
        <label>Role<select name="role"><option value="viewer">Viewer</option><option value="reviewer">Reviewer</option><option value="editor">Editor</option></select></label>
        <label>Link works for<select name="hours"><option value="1">1 hour</option><option value="24" selected>1 day</option><option value="72">3 days</option><option value="168">1 week</option></select></label></div>
        <p class="dim small" id="tmRole">${esc(st.roles.viewer)}</p><button class="gold" type="submit">Make link</button></form><div id="tmLink"></div>` : '';
    const inv = q('invite', 'form');
    if (inv) {
      inv.role.onchange = () => { S('invite').querySelector('#tmRole').textContent = st.roles[inv.role.value]; };
      inv.onsubmit = async e => { e.preventDefault(); const f = new FormData(inv), d = await act('invite', { label: f.get('label'), role: f.get('role'), hours: +f.get('hours') }, inv.querySelector('button'));
        if (d) { showLink(q('invite', '#tmLink'), d, `Send this to ${f.get('label')}. It works once, and you won't see it again.`); inv.label.value = ''; } };
    }
    S('more').innerHTML = on ? `<h3 class="sect">This project</h3>${owner ? `<form class="tmform" data-f="addr"><label>Web address friends open<input name="url" type="url" placeholder="https://village.example.com" value="${esc(st.public_url)}"></label>
        <div class="row"><button class="ghost sm" type="submit">Save</button><button class="ghost sm" type="button" data-test="1">Test it</button></div><div id="tmTest" role="status"></div></form>` : ''}
      <label class="tmcheck"><input type="checkbox" data-share="1" ${shareFocus() ? 'checked' : ''}> Show the others which helper I'm looking at</label>
      <button class="ghost" data-addpc="1">Add another computer of mine</button><div id="tmPc"></div>${owner ? '<button class="ghost danger" data-solo="1">Make solo again</button>' : ''}` : '';
    const ad = q('more', 'form');
    if (ad) ad.onsubmit = async e => { e.preventDefault(); if (await act('address', { url: ad.url.value }, ad.querySelector('button'))) toast('Address saved', 'plan'); };
    if (owner && on) addressLine();
    const pay = root.querySelector('#tmPays'); if (pay) pay.textContent = '';
  }
  function places() {   // who pays is always visible before you send
    const f = q('ask', 'form'); if (!f) return;
    const aid = f.agent.value, was = f.where.value, me_ = st.me.id, seen = new Set(), opt = [];
    for (const r of st.runners || []) if (r.roles.includes(aid) && (r.member === me_ || r.pool) && !seen.has(r.member)) { seen.add(r.member);
      opt.push([`run:${r.member}`, `${r.member === me_ ? 'My' : r.member_name + '\'s'} computer, on ${r.member === me_ ? 'my' : 'their'} plan${r.online ? '' : ' (offline now)'}`]); }
    opt.push(['host', st.me.role === 'owner' ? 'The helpers here, on my plan' : 'The host\'s helpers, on the owner\'s plan']);
    const html = opt.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('');
    if (f.where.dataset.html !== html) { f.where.innerHTML = html; f.where.dataset.html = html; f.where.value = opt.some(o => o[0] === was) ? was : opt[0][0]; }
    const pay = q('ask', '#tmPays'), v = f.where.value;
    pay.textContent = v !== 'host' ? 'The result comes back as a proposal to review. It never moves to someone else\'s plan.' : st.me.role === 'owner' ? 'Runs right away, straight in the game.'
      : st.host_jobs_left ? `Runs on the owner's plan. ${st.host_jobs_left} left today without asking.` : 'The owner sees this first and decides if it runs on their plan.';
  }
  function addressLine() {
    const b = q('invite', 'button[type=submit]'), no = !st.public_url && !demo();
    if (b) { b.disabled = no; b.textContent = no ? 'Set the web address first (below)' : 'Make link'; }
  }
  function showLink(el, d, text) {
    el.innerHTML = `<div class="tmcard hot"><p>${esc(text)}</p><input readonly value="${esc(d.link)}" aria-label="Link">${d.qr ? `<img class="tmqr" src="${esc(d.qr)}" alt="The same link as a QR code">` : ''}
      <div class="row"><button type="button" class="gold sm grow" data-copy="1">Copy link</button><button type="button" class="ghost sm" data-hide="1">Hide</button></div></div>`;
    el.querySelector('[data-copy]').onclick = async e => { const i = el.querySelector('input'); try { await navigator.clipboard.writeText(i.value); } catch { i.select(); document.execCommand('copy'); } e.target.textContent = 'Copied'; };
    el.querySelector('[data-hide]').onclick = () => { el.innerHTML = ''; };
  }
  function asks(owner) {
    places();
    if (!st.asks.length) return '';
    const name = id => { const a = agents().find(x => x.id === id); return a ? `${a.emoji} ${a.name}` : id; };
    const row = a => { const [t, c] = ASK[a.state] || [a.state, 'off'], mine = a.member === st.me.id;
      return `<li class="tmcard"><div class="tmrow"><span class="pp" style="background:${esc(a.color)}" aria-hidden="true">${esc(a.name[0]?.toUpperCase())}</span><div class="grow"><b>${esc(name(a.agent))}</b><small class="dim">${esc(a.name)} · ${ago(a.created)}${a.payer.startsWith('run:') ? ` · on ${a.payer.slice(4) === st.me.id ? 'your' : esc((st.members.find(m => m.id === a.payer.slice(4)) || {}).name || 'their') + '\'s'} plan` : a.payer ? ' · on the host\'s plan' : ''}</small></div><span class="tmst ${c}">${t}</span></div>
        <p class="tmtext">${esc(a.text)}</p>${a.result ? `<p class="dim small">${esc(a.result)}</p>` : ''}${a.reason ? `<p class="dim small">${esc(a.reason)}</p>` : ''}
        ${owner && a.state === 'asked' ? `<div class="row"><button class="ghost sm" data-key="no${a.id}" data-no="${a.id}">Not now</button><button class="gold sm grow" data-key="ok${a.id}" data-ok="${a.id}">Run it on my plan</button></div>`
          : mine && ['interrupted', 'blocked'].includes(a.state) && a.payer.startsWith('run:') ? `<div class="row"><button class="ghost sm" data-key="ca${a.id}" data-cancel="${a.id}">Drop it</button><button class="gold sm grow" data-key="ag${a.id}" data-again="${a.id}">Run it again on my plan</button></div>`
          : (mine || owner) && a.payer.startsWith('run:') && a.state === 'working' ? `<div class="row"><button class="ghost sm" data-key="ca${a.id}" data-cancel="${a.id}">Stop</button></div>`
          : mine && ['asked', 'queued'].includes(a.state) ? `<div class="row"><button class="ghost sm" data-key="ca${a.id}" data-cancel="${a.id}">Cancel</button></div>` : ''}</li>`; };
    const open = st.asks.filter(a => ['asked', 'queued', 'working', 'interrupted'].includes(a.state)), old = st.asks.filter(a => !open.includes(a));
    return `<h3 class="sect">Requests</h3>${open.length ? `<ul class="tmlist">${open.map(row).join('')}</ul>` : '<p class="dim">Nothing waiting.</p>'}${old.length ? `<details data-key="old"><summary>${old.length} finished</summary><ul class="tmlist">${old.slice(0, 20).map(row).join('')}</ul></details>` : ''}`;
  }
  function invites() {
    if (!st.invites.length) return '';
    const t = { pending: 'Not opened yet', joined: 'Joined', expired: 'Ran out', revoked: 'Cancelled' };
    return `<ul class="tmlist">${st.invites.slice(0, 8).map(i => `<li class="tmrow"><div class="grow"><b>${esc(i.label)}</b><small class="dim">${ROLE[i.role]} · ${i.state === 'pending' ? left(i.expires) : t[i.state]}</small></div>
      ${i.state === 'pending' ? `<button class="ghost sm" data-key="rv${i.id}" data-revoke="${i.id}">Cancel link</button>` : ''}</li>`).join('')}</ul>`;
  }

  root.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return; const d = b.dataset, card = st?.reviews?.find(x => x.name === (d.say || d.of || d.install || d.ireset || d.add || d.back || d.merge || d.redo || d.cno));
    if (card) {
      const n = notes[card.name] || { text: '' }, text = n.text.trim(), clear = () => { notes[card.name] = { text: '', rev: card.rev }; delete last['c-' + card.name]; load(); };
      if (d.say) { if (!text) return b.closest('.tmcard').querySelector('textarea').focus(); if (await act('comment', { name: card.name, rev: card.rev, text }, b)) clear(); }
      else if (d.vote) act('vote', { name: card.name, rev: card.rev, vote: b.getAttribute('aria-pressed') === 'true' ? '' : d.vote }, b);
      else if (d.decide === '1') act('decide', { name: card.name, rev: card.rev, ok: true }, b);
      else if (d.decide === '0') { if (!text) { toast('Write what should change first.', 'blk'); return b.closest('.tmcard').querySelector('textarea').focus(); } if (await act('decide', { name: card.name, rev: card.rev, ok: false, note: text }, b)) clear(); }
      else if (d.install) askYes(`Install ${card.name.replace(/[-_]/g, ' ')}?`, `Version ${card.rev} runs once in the Roblox Studio place that is open on the host PC. Make sure the right place is open.`, 'Install', () => act('install', { name: card.name, rev: card.rev }, b));
      else if (d.add) { const r = await act('change_add', { name: card.name, rev: card.rev }, b); if (r) toast(`Added. The game is now version ${r.revision}.`, 'plan'); }
      else if (d.back) askYes('Take this change back?', `${card.files.map(f => f.path).join(', ')} go${card.files.length === 1 ? 'es' : ''} back to how they were. If someone changed them again since, nothing is touched.`, 'Take back', () => act('change_undo', { name: card.name, rev: card.rev }, b));
      else if (d.merge) { if (await act('change_combine', { name: card.name, rev: card.rev }, b)) toast('Combined into a new version. Review it again.', 'plan'); }
      else if (d.redo) { if (await act('change_redo', { name: card.name, rev: card.rev }, b)) toast('On its way. The new version shows up here.', 'plan'); }
      else if (d.cno) { if (!text) { toast('Write what should change first.', 'blk'); return b.closest('.tmcard').querySelector('textarea').focus(); } if (await act('change_no', { name: card.name, rev: card.rev, note: text }, b)) clear(); }
      else if (d.ireset) act('install_reset', { name: card.name, rev: card.rev }, b);
      return;
    }
    if (d.visit) onVisit(+d.visit);
    else if (d.meet) onMeet(d.meet);
    else if (d.pair !== undefined) act('pair_answer', { id: st.pair.id, ok: d.pair === '1' }, b);
    else if (d.ok) act('ask_answer', { id: d.ok, ok: true }, b);
    else if (d.no) act('ask_answer', { id: d.no, ok: false }, b);
    else if (d.again) act('ask_again', { id: d.again }, b);
    else if (d.rpause) act('runner_pause', { id: d.rpause, on: !!d.on }, b);
    else if (d.roff) askYes('Disconnect this computer?', 'A job running on it stops and counts as interrupted. You can connect it again with a new link.', 'Disconnect', () => act('runner_off', { id: d.roff }, b));
    else if (d.copycmd) { const t = b.parentElement.querySelector('textarea'); try { await navigator.clipboard.writeText(t.value); } catch { t.select(); document.execCommand('copy'); } b.textContent = 'Copied'; }
    else if (d.cancel) act('ask_cancel', { id: d.cancel }, b);
    else if (d.revoke) act('invite_revoke', { id: d.revoke }, b);
    else if (d.remove) { const m = st.members.find(x => x.id === d.remove); askYes(`Remove ${m.name}?`, 'They lose access right away on every device, and requests that haven\'t started are stopped. Finished work stays.', 'Remove', () => act('remove', { member: d.remove }, b)); }
    else if (d.out) act('sign_out', { device: d.out }, b);
    else if (d.addpc) { const r = await act('pair_start', {}, b); if (r) showLink(q('more', '#tmPc'), r, 'Open this on your other computer within 10 minutes, then allow it here.'); }
    else if (d.test) { const el = q('more', '#tmTest'); el.innerHTML = '<p class="dim small">Testing…</p>'; const r = await act('address_test', {}, b);
      el.innerHTML = r ? r.rows.map(([n, ok, why]) => `<p class="small">${ok ? '✅' : '⚠️'} ${esc(n)}${why ? `<br><span class="dim">${esc(why)}</span>` : ''}</p>`).join('') : ''; }
    else if (d.solo) { const l = st.leaving, who = l.people.length ? `${l.people.join(', ')} lose${l.people.length === 1 ? 's' : ''} access now.` : 'Nobody else is in the project.';
      askYes('Make this project solo again?', `${who} ${l.invites ? `${l.invites} open link${l.invites === 1 ? ' stops' : 's stop'} working. ` : ''}${l.asks ? `${l.asks} open request${l.asks === 1 ? ' is' : 's are'} stopped if not started yet. ` : ''}Finished work, history and your own computers stay.`, 'Make solo', async () => { if (await act('solo', {}, b)) location.reload(); }); }
  });
  root.addEventListener('input', e => { const n = e.target.dataset.note; if (n) { const c = st.reviews.find(x => x.name === n), old = notes[n]; notes[n] = { text: e.target.value, rev: old?.text ? old.rev : c?.rev }; } });
  root.addEventListener('change', e => { const d = e.target.dataset; if (d.share) { try { localStorage.setItem('village-share-focus', e.target.checked ? '1' : '0'); } catch {} onChange(st); return; } if (d.role) act('role', { member: d.role, role: e.target.value }); else if (d.jobs) act('host_jobs', { member: d.jobs, n: +e.target.value }); });

  return { load, act, sync, reconnected, shareFocus, state: () => st, waiting: () => (!st?.on ? 0 : (st.pair ? 1 : 0) + (st.me.role === 'owner' ? st.asks.filter(a => a.state === 'asked').length : 0)) };
}

function demoTeam() {   // made-up people for the demo
  const now = Date.now() / 1000, m = (id, name, color, role, view, online = true) => ({ id, name, color, role, host_jobs: 0, online, sessions: online ? [{ id, device: 'd' + id, view }] : [], devices: [{ id: 'd' + id, name: name + '\'s PC', online }] });
  return { on: true, demo: true, me: { id: 'neo', name: 'You', role: 'owner', device: 'dneo' }, game: 'Harbor Run', limit: 4, roles: { viewer: 'Can watch the board, reviews and people. Can\'t change anything.', reviewer: 'Can watch, comment and vote.', editor: 'Can ask helpers for work and comment.' },
    members: [m('neo', 'You', '#3b82f6', 'owner', '2d'), m('sam', 'Sam', '#10b981', 'editor', '3d'), m('maya', 'Maya', '#ec4899', 'editor', '2d'), m('jules', 'Jules', '#f59e0b', 'reviewer', '3d', false)],
    reviews: [], recent: [], runners: [], run_roles: ['scripter', 'ui', 'vfx', 'gamepass', 'sound', 'cinematic'], revision: 12, studio: { text: 'Studio ready' },
    asks: [{ id: 'a1', member: 'sam', name: 'Sam', color: '#10b981', agent: 'modeler', text: 'Make a checkpoint flag for the harbor', state: 'asked', created: now - 240, result: '', reason: '', payer: '' }],
    invites: [], public_url: 'https://village.example.com', leaving: { people: ['Sam', 'Maya', 'Jules'], invites: 0, asks: 1 }, pair: null };
}
