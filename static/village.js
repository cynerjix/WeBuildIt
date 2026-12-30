// Roblox Agent Village - all the UI around the two views (2D canvas: view2d.js, 3D office: world.js)
import { createViews } from './views.js';
import { createSidebar } from './sidebar.js';
import { createOverview } from './overview.js';
import { createDirectory } from './directory.js';
import { FLOORS, floorAt, floorOf } from './floors.js';
import { createTeam } from './team.js';
import { createDashboard } from './dashboard.js';
import { createGuide } from './guide.js';
import { demoState, demoSkills, demoSocket, demoMemory, demoKb, demoKbVisits } from './demo.js';

let agents = [], stats = {}, history = {}, mission = null, skillLib = {}, board = [], plan = null, setup = {}, assets = [];
const drafts = new Map();
function draftFor(id) {
  if (!drafts.has(id)) drafts.set(id, { text: '', files: [], attempt: null });
  return drafts.get(id);
}
function rememberDraft() {
  if (selected) draftFor(selected).text = $('cInput').value;
}
let engines = {};
let usageState = null;
// ---- game tabs: one tab per game, each with its own files, plan, tasks and chats
let games = [];
function renderGames() {
  const list = games.length ? games : [{ slug: 'main', name: $('projName').textContent, active: true, plan: '', open: 0 }];
  const pill = g => `<button type="button" class="gtab ${g.active ? 'on' : ''}" data-slug="${esc(g.slug)}" title="${esc(g.name)}${g.plan ? ' · plan ' + esc(g.plan) : ''}${g.open ? ' · ' + g.open + ' open tasks' : ''}">
    <span>${esc(g.name)}</span>${g.open ? `<i>${g.open}</i>` : ''}</button>`;
  const add = me.role === 'viewer' ? '' : '<button type="button" class="gtab add" data-new="1" title="Start a new game">＋ New game</button>';
  $('gameTabs').innerHTML = list.map(pill).join('') + add;
  $('gameMenu').innerHTML = '<b class="gmhead">Your games</b>' + list.map(pill).join('') + add;
  $('gameTabs').classList.toggle('single', list.length < 2 && me.role === 'viewer');
  document.querySelectorAll('#gameTabs .gtab, #gameMenu .gtab').forEach(b => b.onclick = () => {
    $('gameMenu').classList.add('hidden'); $('gameMenuBtn').setAttribute('aria-expanded', 'false');
    if (b.dataset.new) return openNewGame();
    const g = list.find(x => x.slug === b.dataset.slug);
    if (!g || g.active) return;
    if (!editorOnly()) return;
    if (DEMO) { toast('Demo: on your PC every tab is its own game with its own plan, tasks and chats', 'plan'); return; }
    toast(`Switching to ${g.name}…`, 'plan');
    send({ type: 'game_switch', slug: g.slug });
  });
}
function openNewGame() {
  if (!editorOnly()) return;
  $('ngName').value = ''; $('ngPitch').value = '';
  $('newGameModal').classList.remove('hidden'); setTimeout(() => $('ngName').focus(), 50);
}

function renderUsage() {
  if (DEMO && !usageState) usageState = { plan: { window: '5-hour', status: 'allowed', used: 38, resets_at: Date.now() / 1000 + 2.5 * 3600 }, jobs: 12, claude_jobs: 12, codex_jobs: 0, spent: 1.85, limit_hit: null };
  const u = usageState; const el = $('usageBar'); if (!u || !el) return;
  const p = u.plan, at = t => new Date(t * 1000).toLocaleTimeString([], { weekday: t * 1000 - Date.now() > 20 * 3600e3 ? 'short' : undefined, hour: 'numeric', minute: '2-digit' });
  let pct = null, text, state = 'ok';
  if ((p && p.status === 'rejected') || (u.limit_hit && u.limit_hit.engine !== 'codex')) {
    pct = 100; state = 'full';
    text = p && p.resets_at ? `Claude limit reached · back at ${at(p.resets_at)}` : 'Claude limit reached · waiting for it to reset';
  } else if (p) {
    pct = p.used;
    if (p.status === 'allowed_warning') state = 'warn';
    else if (pct != null && pct >= 80) state = 'warn';
    const reset = p.resets_at ? ` · resets ${at(p.resets_at)}` : '';
    text = pct != null ? `Claude ${pct | 0}% used (${p.window})${reset}` : (state === 'warn' ? `Claude: close to your ${p.window} limit${reset}` : `Claude: under your limit ✓${reset}`);
  } else text = u.claude_jobs ? 'Claude: under your limit ✓' : 'Claude usage shows after the first job';
  el.classList.toggle('nolimit', pct == null);
  el.classList.toggle('warn', state === 'warn');
  el.classList.toggle('full', state === 'full');
  $('usageFill').style.width = (pct ?? 0) + '%';
  $('usageText').textContent = text;
  el.title = [`${u.jobs} helper jobs today` + (u.codex_jobs ? ` (${u.codex_jobs} on ChatGPT/Codex)` : ''),
    u.limit_hit ? `Last limit message: ${u.limit_hit.text}` : '',
    'This is your real Claude plan limit, as Claude reports it to the village.'].filter(Boolean).join('\n');
}
let verifyState = { items: [], running: false, t: 0 };
let updateState = {};
let prefs = { auto_upload: false };
let questions = [], askI = 0;
let checks = null;
let studioGate = { ok: null, reason: '', waiting: [] };
let previews = [], debates = [], night = { on: false }, interrupted = { tasks: [], plan: false, night: false };
let feed = [];
let DEMO = false, ws = null;
let selected = null, tab = 'overview', panel = null;
const $ = id => document.getElementById(id);
const byId = id => agents.find(a => a.id === id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = s => esc(s).replace(/```\w*\n([\s\S]*?)```/g, '<pre>$1</pre>').replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
const ago = t => { const s = Math.max(0, Date.now() / 1000 - t | 0); return s < 60 ? s + 's' : s < 3600 ? (s / 60 | 0) + 'm' : (s / 3600 | 0) + 'h'; };

// ============ the 2D canvas or the 3D office (views.js) ============
let me = { name: '', color: '#3b82f6', role: 'editor', id: '' };
let lastPosSent = 0;
window.__world = null;
const world = window.__world = createViews({ canvas: $('scene'), flat: $('flat'), toast: (...a) => toast(...a), onChange: () => viewChanged(),
  opts2d: {
    onAgentClick: id => openCard(id), onCursor: pos => send({ type: 'pos', pos }),
    insets: () => {   // the part of the screen that menus don't cover
      const phone = innerWidth < 700, side = phone ? 0 : $('side').offsetWidth + 12, head = $('top').getBoundingClientRect().bottom;
      return { left: side + (phone ? 14 : 22), right: phone ? 14 : 66, top: Math.max(head, $('gameTabs').getBoundingClientRect().bottom) + 14, bottom: phone ? 84 : 22 };
    },
  },
  opts3d: {
  labels: $('labels'),
  insets: () => ({ top: Math.max($('top').getBoundingClientRect().bottom, $('gameTabs').getBoundingClientRect().bottom) + 8, bottom: innerHeight - ($('dockBar').getBoundingClientRect().top || innerHeight - 90) + 8 }),
  onAgentClick: id => openCard(id),
  onNear: (id, label) => {      // a helper at a desk, the elevator, or something on the floor you can open
    const a = id && byId(id), text = a && !label ? `talk to ${esc(a.emoji)} <b>${esc(a.name)}</b>` : label ? `<b>${esc(label[0].toLowerCase() + label.slice(1))}</b>` : '';
    $('talkHint').classList.toggle('hidden', !text);
    if (text) $('talkHint').innerHTML = matchMedia('(pointer: coarse)').matches ? `Tap ${id === '@lift' ? '🛗' : a ? '💬' : '👆'} to ${text}` : `Press <kbd>E</kbd> to ${text}`;
    $('talkBtn').classList.toggle('hidden', !text);
    if (text) { $('talkBtn').textContent = id === '@lift' ? '🛗' : a ? '💬' : '👆'; $('talkBtn').setAttribute('aria-label', a && !label ? `Talk to ${a.name}` : label); }
  },
  onLift: () => directory.open(true),
  onSpot: id => ({ '@plan': () => openPanel('plan', true), '@team': () => openPanel('team', true), '@tasks': () => openPanel('board', true), '@reviews': () => openPanel(team.state()?.on ? 'team' : 'assets', true),
    '@directory': () => directory.open(false), '@library': () => { if (me.guest) { toast('The Knowledge Library is private to the host.', 'plan'); return; } setExplore(false); openPanel('knowledge', true); } })[id]?.(),
  onEnter: n => setExplore(true, n),
  onFloor: n => { const f = floorAt(n); $('floorChip').innerHTML = f ? `<b style="background:${f.color}">${f.n}</b> ${esc(f.name)}` : ''; tellHere(); directory.refresh(); if (team.state()?.on) team.load(); },
  onPlayerMove: pos => {
    const now = performance.now();
    if (now - lastPosSent > 100) { lastPosSent = now; send({ type: 'pos', pos }); }
  },
  },
});
const addArc = (f, t, c) => world.addArc(f, t, c);
const say = (id, t) => world.say(id, t);

// ============ UI ============
function toast(text, kind = '') {
  const t = document.createElement('div');
  t.className = 'toast ' + kind; t.textContent = text;
  $('toasts').appendChild(t);
  setTimeout(() => t.remove(), 4200);
  while ($('toasts').children.length > 3) $('toasts').firstChild.remove();
}
function ticker(text) { $('tickerText').textContent = text; }
function addFeed(agent, kind, text) {
  feed.push({ agent, kind, text, t: Date.now() / 1000 });
  if (feed.length > 400) feed.shift();
  if (panel === 'feed') renderFeed();
}

function renderHud() {
  directory.refresh();
  let tasks = 0, tools = 0, cost = 0, perf = 0, working = 0;
  for (const [id, s] of Object.entries(stats)) {
    tasks += s.tasks; tools += s.tools; cost += s.cost; perf += s.perf;
    if (s.status === 'working') working++;
    world.setWorking(id, s.status === 'working', s.current, s.status);
    const chip = $('dock-' + id);
    if (chip) { chip.classList.toggle('working', s.status === 'working'); chip.classList.toggle('waiting', s.status === 'waiting'); chip.querySelector('small').textContent = s.status === 'working' ? 'working' + (s.queue ? ` +${s.queue}` : '') : (s.queue ? `${s.queue} queued` : 'idle'); }
  }
  $('sTasks').textContent = tasks; $('sTools').textContent = tools; $('sWorking').textContent = working;
  $('sCost').textContent = '$' + cost.toFixed(2);
  $('sPerf').textContent = Math.round(perf / Math.max(1, Object.keys(stats).length));
  if (selected) renderCard();
}
setInterval(() => {
  if (!mission) return;
  let left = Math.max(0, Math.floor(mission.deadline - Date.now() / 1000));
  const d = Math.floor(left / 86400); left %= 86400;
  const p = n => String(n).padStart(2, '0');
  const t = !d && !left ? 'time up' : d ? `${d}d ${left / 3600 | 0}h left` : `${left / 3600 | 0}h ${p(left % 3600 / 60 | 0)}m left`;
  if ($('mTime').textContent !== t) $('mTime').textContent = t;   // same text = don't touch the page
}, 1000);

function buildDock() {
  $('dockRow').innerHTML = agents.map(a => `<button class="chip-agent" id="dock-${esc(a.id)}" data-id="${esc(a.id)}" aria-label="${esc(a.name)}" data-tip="${esc(a.name)}">
    <span class="av" style="--c:${esc(a.color)}">${esc(a.emoji)}</span><span class="cname">${esc(a.name)} <i class="eng" id="eng-${esc(a.id)}"></i><small>idle</small></span><i class="dot"></i></button>`).join('');
  renderEngines();
  $('dockRow').querySelectorAll('.chip-agent').forEach(b => {
    b.onclick = () => { openCard(b.dataset.id); if ($('dock').classList.contains('all')) $('teamBtn').click(); };
    if (['planner', 'director'].includes(b.dataset.id)) b.classList.add('pin');
  });
  if (!$('teamBtn')) {
    $('dockBar').insertAdjacentHTML('beforeend', `<button class="teambtn" id="teamBtn" aria-expanded="false" title="Show every helper"><span>👥</span><em>All ${agents.length} helpers</em></button>`);
    $('teamBtn').onclick = () => { const all = $('dock').classList.toggle('all'); $('teamBtn').setAttribute('aria-expanded', String(all));
      document.body.classList.toggle('dock-all', all);   // showing everyone also shows every name
      $('teamBtn').querySelector('em').textContent = all ? 'Fewer' : `All ${agents.length} helpers`; };
  }
  $('feedFilter').innerHTML = '<option value="">Everyone</option>' + agents.map(a => `<option value="${esc(a.id)}">${esc(a.emoji)} ${esc(a.name)}</option>`).join('');
}

// ---- panels ----
const PANEL_TITLES = { team: '👥 Team', knowledge: '📚 Knowledge library', plan: '🧭 Plan', board: '📋 Tasks', library: '📦 Library', create: '🪄 Create', assets: '🎨 Asset requests', feed: '📡 Activity', setup: '🔌 Setup' };
function openPanel(name, force = false) {
  if (panel === name) { if (!force) closePanel(); else renderPlan(); return; }
  panel = name;
  $('panel').classList.remove('hidden');
  $('panelTitle').textContent = PANEL_TITLES[name];
  document.querySelectorAll('[data-p]').forEach(s => s.classList.toggle('hidden', s.dataset.p !== name));
  document.querySelectorAll('.nb').forEach(b => b.classList.toggle('on', b.dataset.panel === name));
  if (innerWidth < 900) closeCard();
  ({ plan: () => { renderPlan(); renderEvents(); renderDebates(); }, board: renderBoard, knowledge: () => { $('kbBadge').classList.add('hidden'); kbOpen(); }, library: openLibrary, create: renderCreate, assets: renderAssets, team: () => team.load(), feed: renderFeed, setup: () => { renderSetup(); renderVerify(); renderUpdate(); renderChecks(); askChecks(); } })[name]();
  if (name === 'assets') loadParts();
  syncOverlay(); markNav();
}
function syncOverlay() { document.body.classList.toggle('overlay-open', !!panel || !$('card').classList.contains('hidden')); }
function closePanel() { panel = null; setTimeout(() => { syncOverlay(); markNav(); }); $('panel').classList.add('hidden'); document.querySelectorAll('.nb').forEach(b => b.classList.remove('on')); }
document.querySelectorAll('.nb[data-panel]').forEach(b => b.onclick = () => { closeMore(); openPanel(b.dataset.panel); });
// ---- ☰ More: everything that isn't Plan or Knowledge lives here, so the top bar stays calm
function closeMore() { $('moreMenu').classList.add('hidden'); $('moreBtn').setAttribute('aria-expanded', 'false'); }
$('moreBtn').onclick = e => { e.stopPropagation(); const open = $('moreMenu').classList.toggle('hidden'); $('moreBtn').setAttribute('aria-expanded', String(!open)); };
$('moreMenu').addEventListener('click', e => { if (e.target.closest('#themeBtn')) return; if (e.target.closest('button')) setTimeout(closeMore); });
document.addEventListener('click', e => { if (!e.target.closest('.morewrap')) closeMore(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeMore(); });
setInterval(() => {   // a badge on anything inside More shows as one dot on More
  const any = [...$('moreMenu').querySelectorAll('.badge')].some(b => !b.classList.contains('hidden'));
  $('moreBadge').classList.toggle('hidden', !any);
  const nightOn = $('nightBtn').classList.contains('on');
  $('moreBtn').classList.toggle('nighton', nightOn);
}, 1000);
$('panelClose').onclick = closePanel;

function agentName(id) { return (byId(id) || { name: id || 'the helper' }).name; }
function agentPill(id) {
  const a = byId(id) || { name: id, emoji: '•', color: '#64748b' };
  return `<span class="who" style="background:${esc(a.color)}">${esc(a.emoji)} ${esc(a.name)}</span>`;
}
function renderPlan() {
  renderNeeds();
  const box = $('planBox');
  $('planBadge').classList.toggle('hidden', !(plan && plan.status === 'pending'));
  if (panel !== 'plan') return;
  if (!plan) {
    box.innerHTML = `<div class="empty"><b>No plan yet</b>Open the 🧭 Planner and describe what you want to build.
      It writes a phased plan here, and nothing gets built until you approve it.</div>
      <button class="gold" style="width:100%" id="talkPlanner">Talk to the Planner</button>`;
    $('talkPlanner').onclick = () => openCard('planner');
    return;
  }
  const phases = [...new Set(plan.tasks.map(t => t.phase))].sort((a, b) => a - b);
  const stOf = t => { const it = board.find(b => b.id === t.board); return it ? ({ todo: '⏳', doing: '🔨', blocked: '⛔', interrupted: '⏸️', done: '✅' })[it.status] : ''; };
  box.innerHTML = `<div class="plansum"><span class="pstatus ${esc(plan.status)}">${esc(plan.status)}${plan.status === 'running' ? ' · phase ' + esc(plan.phase || 1) : ''}</span>
      <div>${fmt(plan.summary)}</div><small class="dim">Round ${esc(plan.round || 1)} · ${plan.tasks.length} tasks · full doc in vault/plan.md</small></div>
    ${phases.map(ph => `<div class="phase"><h3><i>Phase ${esc(ph)}</i>${ph === phases[0] ? 'Foundations' : ph === phases[phases.length - 1] && phases.length > 2 ? 'Checks' : 'Build'}</h3>
      ${plan.checkpoints?.[ph] && me?.role !== 'viewer' ? `<a href="/checkpoint/${encodeURIComponent(plan.checkpoints[ph])}" download>Download pre-phase save</a>` : ''}
      ${undoButton(ph)}
      ${plan.tasks.filter(t => t.phase === ph).map(t => `<div class="ptask">${agentPill(t.agent)}<span>${esc(t.task)}${(t.done_when || []).length
        ? `<small class="donewhen">${t.done_when.map(c => `✔︎ ${esc(c)}`).join('<br>')}</small>` : ''}</span><span class="st">${stOf(t)}</span></div>`).join('')}</div>`).join('')}
    ${plan.status === 'pending' ? `<div class="planact"><div class="row"><button class="gold grow" id="approve">✅ Approve & build</button></div>
      <textarea id="planFeedback" rows="2" placeholder="Or say what to change…"></textarea>
      <button class="ghost" id="reject">Request changes</button></div>` : ''}
    ${plan.status === 'running' ? `<div class="planact"><button class="ghost" id="stopPlan">Stop after this phase</button></div>` : ''}
    ${plan.status === 'blocked' ? `<div class="planact blockedbox"><b>⛔ Paused in phase ${esc(plan.phase || 1)}</b>
      ${(plan.blocked || []).map(b => `<div class="bitem">${agentPill(b.agent)}<div><span>${esc(b.task)}</span><small>${esc(b.reason || b.status)}</small></div></div>`).join('')}
      <small class="dim">Nothing after this phase runs until these pass. Ask the helper to fix it, then retry. Or undo the phase.</small>
      ${me?.role !== 'viewer' ? `<div class="row"><button class="ghost" id="askFix">💬 Ask ${esc(agentName((plan.blocked || [])[0]?.agent))} to fix</button><button class="gold grow" id="retryPlan">🔁 Retry phase ${esc(plan.phase || 1)}</button></div>` : ''}</div>` : ''}
     ${plan.before_undo && me.role === 'editor' ? `<a href="/checkpoint/${encodeURIComponent(plan.before_undo)}" download>Download files from before undo</a>` : ''}
    ${plan.checkpoint_error ? `<p>Save point failed: ${esc(plan.checkpoint_error)}</p>` : ''}
    ${plan.status === 'rejected' ? `<p class="dim">You asked for changes: “${esc(plan.feedback)}”. The Planner is revising.</p>` : ''}`;
  bindUndo(box);
  if ($('approve')) $('approve').onclick = () => { send({ type: 'plan_approve' }); toast('Plan approved. Building starts!', 'plan'); };
  if ($('reject')) $('reject').onclick = () => {
    const txt = $('planFeedback').value.trim();
    if (!txt) { $('planFeedback').focus(); return; }
    send({ type: 'plan_reject', text: txt });
  };
  if ($('stopPlan')) $('stopPlan').onclick = () => send({ type: 'plan_stop' });
  if (plan.status === 'blocked' && $('tickerText').textContent.startsWith('Talk to the')) $('tickerText').textContent = `⛔ Plan paused in phase ${plan.phase || 1}: open the Plan to fix or retry`;
  if ($('retryPlan')) $('retryPlan').onclick = () => { send({ type: 'plan_retry' }); toast('🔁 Retrying the blocked tasks', 'plan'); };
  if ($('askFix')) $('askFix').onclick = () => {
    const b = (plan.blocked || [])[0]; if (!b) return;
    openCard(b.agent);
    const box = $('cInput'); if (box) { draftFor(b.agent).text = box.value = `Your task "${b.task}" failed: ${b.reason || b.status}. Please fix it so the check passes.`; box.focus(); }
  };
}
let taskFilter = 'now', quickState = { at_once: 0, paused: false };
const TASK_GROUPS = { now: s => s === 'doing', next: s => s === 'todo', look: s => s === 'blocked' || s === 'interrupted', done: s => s === 'done' };
function renderBoard() {
  renderNeeds(); renderLive();
  const open = board.filter(b => b.status !== 'done').length;
  $('boardBadge').textContent = open; $('boardBadge').classList.toggle('hidden', !open);
  if (panel !== 'board') return;
  renderQuick();
  document.querySelectorAll('#taskFilter button').forEach(b => {
    const n = board.filter(it => TASK_GROUPS[b.dataset.f](it.status)).length;
    b.classList.toggle('on', b.dataset.f === taskFilter); b.querySelector('i').textContent = n || '';
  });
  const q = $('taskSearch').value.trim().toLowerCase();
  const items = board.filter(it => TASK_GROUPS[taskFilter](it.status))
    .filter(it => !q || `${it.title} ${it.note} ${byId(it.owner)?.name || it.owner}`.toLowerCase().includes(q))
    .sort((a, b) => (b.updated || 0) - (a.updated || 0)).slice(0, 80);
  const empty = { now: ['Nobody is working right now', 'Approve a plan or give a helper a task.'], next: ['Nothing waiting', 'New tasks line up here.'],
                  look: ['All clear', 'Blocked or paused tasks show up here.'], done: ['Nothing finished yet', 'Finished tasks land here.'] }[taskFilter];
  $('taskList').innerHTML = items.map(it => {
    const when = it.status === 'doing' && it.started ? `started ${ago(it.started)} ago` : `updated ${ago(it.updated || 0)} ago`;
    const icon = { todo: '⏳', doing: '🔨', blocked: '⛔', interrupted: '⏸️', done: '✅' }[it.status] || '•';
    return `<div class="trow ${esc(it.status)}"><span class="ti">${icon}</span><div class="tbody"><b>${esc(it.title)}</b>
      <small>${agentPill(it.owner)} from ${esc(byId(it.by)?.name || it.by || 'you')} · ${when}</small>
      ${it.note && it.status !== 'doing' ? `<small class="tnote">${esc(it.note)}</small>` : ''}${it.checked_by && it.status === 'done' ? `<small class="tnote">✅ Checked by ${esc(agentName(it.checked_by))}</small>` : ''}</div>
      ${it.save ? `<button class="ghost sm undojob" data-undo="${esc(it.save)}" title="Put the game files back to before this job">↩️ Undo</button>` : ''}
      ${byId(it.owner) ? `<button class="ghost sm topen" data-id="${esc(it.owner)}">Open</button>` : ''}</div>`;
  }).join('') || `<div class="empty"><b>${empty[0]}</b>${empty[1]}</div>`;
  $('taskList').querySelectorAll('.topen').forEach(b => b.onclick = () => { openCard(b.dataset.id); document.querySelector('[data-tab=live]')?.click(); });
}
document.querySelectorAll('#taskFilter button').forEach(b => b.onclick = () => { taskFilter = b.dataset.f; renderBoard(); });
$('taskSearch').oninput = () => renderBoard();
function renderQuick() {
  document.querySelectorAll('#atOnce button').forEach(b => b.classList.toggle('on', +b.dataset.n === (quickState.at_once || 0)));
  $('pauseAll').textContent = quickState.paused ? '▶️ Resume all' : '⏸️ Pause all';
  $('pauseAll').classList.toggle('gold', !!quickState.paused);
  $('livePause').textContent = quickState.paused ? '▶️' : '⏸️';
  $('livePause').title = quickState.paused ? 'Resume all helpers' : 'Pause all helpers';
}
function editorOnly() { if (me.role === 'viewer') { toast('View only: ask the host', 'blk'); return false; } return true; }
document.querySelectorAll('#atOnce button').forEach(b => b.onclick = () => { if (editorOnly()) send({ type: 'quick_set', at_once: +b.dataset.n }); });
const togglePause = () => { if (editorOnly()) send({ type: 'quick_set', paused: !quickState.paused }); };
$('pauseAll').onclick = togglePause; $('livePause').onclick = togglePause;
// ---- live now bar: who's working on what, right above the dock
function renderLive() {
  const busy = agents.filter(a => ['working', 'waiting'].includes(stats[a.id]?.status));
  const show = busy.length || quickState.paused;
  $('liveBar').classList.toggle('hidden', !show || exploring());
  document.body.classList.toggle('live-on', !!show && !exploring());
  if (!show) return;
  $('liveList').innerHTML = busy.map(a => { const s = stats[a.id];
    const task = (s.current || '').replace(/^\[[^\]]*\]\s*/, '');
    return `<button class="lv ${esc(s.status)}" data-id="${esc(a.id)}" title="${esc(a.name)}: ${esc(task)}"><span class="lvav" style="--c:${esc(a.color)}">${esc(a.emoji)}</span>
      <span class="lvt"><b>${esc(a.name)}</b><small>${esc(task || s.status)}</small></span>${s.status === 'working' && s.since ? `<em>${ago(s.since)}</em>` : '<em>⏳</em>'}</button>`;
  }).join('') || '<span class="lvpaused">⏸️ Paused. New jobs wait until you resume.</span>';
  $('liveList').querySelectorAll('.lv').forEach(b => b.onclick = () => { openCard(b.dataset.id); document.querySelector('[data-tab=live]')?.click(); });
  renderQuick();
}
function exploring() { try { return world?.isExploring?.() || false; } catch { return false; } }
setInterval(() => { renderLive(); if (panel === 'board') renderBoard(); }, 10000);
// ---- library
const lib = { source: 'own', kind: 'all', style: '', own: [], results: [], query: '', loading: false, error: '', adding: null, searched: false };
const KIND_ICON = { models: '🧱', pictures: '🖼️', audio: '🔊' };
function openLibrary() { if (!lib.own.length) send({ type: 'library_list' }); renderLibrary(); }
function libKey(it) { return it.source + ':' + it.id; }
function renderLibrary() {
  if (panel !== 'library') return;
  const store = lib.source === 'store';
  document.querySelectorAll('#libSource button').forEach(b => b.classList.toggle('on', b.dataset.s === lib.source));
  $('libOwnN').textContent = lib.own.length || '';
  $('libQuery').placeholder = store ? 'Search the Creator Store: tree, sword, coin…' : 'Search your assets…';
  $('libGo').classList.toggle('hidden', !store);
  $('libStyle').classList.toggle('hidden', !store);
  if (store && lib.kind === 'all') lib.kind = 'models';
  document.querySelector('#libKind [data-k=all]').classList.toggle('hidden', store);
  document.querySelectorAll('#libKind button').forEach(b => b.classList.toggle('on', b.dataset.k === lib.kind));
  document.querySelectorAll('#libStyle button').forEach(b => b.classList.toggle('on', b.dataset.st === lib.style));
  const savedKeys = new Set(lib.own.filter(o => o.saved).map(libKey));
  let items;
  if (store) items = lib.results;
  else { const q = $('libQuery').value.trim().toLowerCase();
    items = lib.own.filter(o => (lib.kind === 'all' || o.kind === lib.kind) && (!q || `${o.name} ${o.creator} ${o.description}`.toLowerCase().includes(q))); }
  if (lib.loading) { $('libGrid').innerHTML = '<div class="empty"><b>Searching the Creator Store…</b></div>'; return; }
  if (store && lib.error) { $('libGrid').innerHTML = `<div class="empty"><b>Couldn't search</b>${esc(lib.error)}</div>`; return; }
  if (!items.length) { $('libGrid').innerHTML = store
      ? `<div class="empty"><b>${lib.searched ? 'No matches' : 'Find free models, pictures and sounds'}</b>${lib.searched ? 'Try another word or style.' : 'Search Roblox\'s Creator Store, then press Add. A helper inserts it, removes any hidden scripts and fits it to your style guide.'}</div>`
      : `<div class="empty"><b>Nothing here yet</b>Saved Creator Store finds, uploaded assets, Blender exports and approved builds show up here.</div>`; return; }
  const ed = me.role !== 'viewer';
  $('libGrid').innerHTML = items.map(it => { const k = libKey(it), saved = savedKeys.has(k) || it.saved;
    return `<div class="lcard" data-k="${esc(k)}"><div class="lthumb">${it.thumb ? `<img src="${esc(it.thumb)}" alt="" loading="lazy" onerror="this.remove()">` : ''}<span>${KIND_ICON[it.kind] || '📦'}</span>
        ${['store', 'uploaded'].includes(it.source) && ed ? `<button class="lsave ${saved ? 'on' : ''}" data-k="${esc(k)}" title="${saved ? 'Remove from your assets' : 'Save to your assets'}">${saved ? '★' : '☆'}</button>` : ''}</div>
      <b title="${esc(it.name)}">${esc(it.name)}</b><small>${esc(it.creator ? 'by ' + it.creator : it.source)}</small>
      ${lib.adding === k ? `<div class="ladd"><input placeholder="Where should it go? (optional)" maxlength="200"><div class="row"><button class="gold sm lgo">Add to game</button><button class="ghost sm lno">Cancel</button></div></div>`
        : ed ? `<button class="ghost sm lplus" data-k="${esc(k)}">＋ Add to game</button>` : ''}</div>`; }).join('');
  const find = k => [...lib.results, ...lib.own].find(i => libKey(i) === k);
  $('libGrid').querySelectorAll('.lplus').forEach(b => b.onclick = () => { lib.adding = b.dataset.k; renderLibrary(); $('libGrid').querySelector('.ladd input')?.focus(); });
  $('libGrid').querySelectorAll('.lno').forEach(b => b.onclick = () => { lib.adding = null; renderLibrary(); });
  $('libGrid').querySelectorAll('.lgo').forEach(b => b.onclick = () => {
    const it = find(lib.adding); if (!it) return;
    send({ type: 'library_add', item: it, note: b.closest('.ladd').querySelector('input').value });
    toast(`📦 Sent ${it.name} to the ${({ audio: 'Sound Designer', pictures: 'UI Builder' })[it.kind] || 'Modeler'}`, 'plan');
    lib.adding = null; renderLibrary();
  });
  $('libGrid').querySelectorAll('.lsave').forEach(b => b.onclick = () => { const it = find(b.dataset.k); if (!it) return;
    const saved = b.classList.contains('on');
    send(saved ? { type: 'library_unsave', source: it.source, id: it.id } : { type: 'library_save', item: it });
    toast(saved ? 'Removed from your assets' : '⭐ Saved to your assets'); });
}
function libSearch() {
  if (lib.source !== 'store') return renderLibrary();
  const q = $('libQuery').value.trim();
  if (!q) { $('libQuery').focus(); return; }
  lib.loading = true; lib.error = ''; lib.query = q; renderLibrary();
  send({ type: 'library_search', query: q, kind: lib.kind, style: lib.style });
}
document.querySelectorAll('#libSource button').forEach(b => b.onclick = () => { lib.source = b.dataset.s; lib.adding = null; if (lib.source === 'own' && lib.kind !== 'all') lib.kind = 'all'; $('libQuery').value = lib.source === 'store' ? lib.query : ''; renderLibrary(); });
document.querySelectorAll('#libKind button').forEach(b => b.onclick = () => { lib.kind = b.dataset.k; lib.source === 'store' && lib.searched ? libSearch() : renderLibrary(); });
document.querySelectorAll('#libStyle button').forEach(b => b.onclick = () => { lib.style = b.dataset.st; lib.searched ? libSearch() : renderLibrary(); });
$('libGo').onclick = () => libSearch();
$('libQuery').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); libSearch(); } };
$('libQuery').oninput = () => { if (lib.source === 'own') renderLibrary(); };
function renderNeeds() {
  const n = (plan && plan.status === 'pending' ? 1 : 0) + assets.filter(a => a.status === 'requested').length + questions.filter(q => q.status === 'open').length
    + board.filter(b => b.status === 'blocked' || b.status === 'interrupted').length + previews.filter(p => p.status === 'review').length + (plan?.status === 'interrupted' || plan?.status === 'blocked' ? 1 : 0)
    + creations.filter(c => c.status === 'approve').length;
  $('needsN').textContent = n; $('needsYou').classList.toggle('hidden', !n);
  $('needsYou').title = [plan?.status === 'pending' ? '1 plan to approve' : '', `${assets.filter(a => a.status === 'requested').length} assets`, `${previews.filter(p => p.status === 'review').length} previews`, `${board.filter(b => b.status === 'blocked').length} blocked tasks`].filter(Boolean).join(' · ');
}
$('needsYou').onclick = () => {
  if (questions.some(q => q.status === 'open')) { const b = $('askStack'); b.classList.remove('flash'); void b.offsetWidth; b.classList.add('flash'); return; }
  if (plan && plan.status === 'pending') return openPanel('plan', true);
  if (creations.some(c => c.status === 'approve')) return openPanel('create', true);
  if (assets.some(a => a.status === 'requested') || previews.some(p => p.status === 'review')) return openPanel('assets', true);
  openPanel('board', true);
};
function renderPreviews() {
  if (panel !== 'assets') return;
  if (team.state()?.on) { $('previewList').innerHTML = '<p>This game is shared, so previews are reviewed in Team.</p><button type="button" class="gold sm" id="toTeam">Open Team</button>'; $('toTeam').onclick = () => openPanel('team', true); return; }
  $('previewList').innerHTML = previews.map(p => { const a = byId(p.author) || {};
    return `<div class="pv"><div class="ph"><b>${esc(p.name)}</b><span class="st">${p.status === 'approved' ? '✅ approved' : p.status === 'changes' ? '✏️ changes asked' : '👀 to review'}</span></div>
      <small class="dim">by ${esc(a.emoji || '')} ${esc(a.name || p.author)}${p.note ? ' · “' + esc(p.note) + '”' : ''}</small>
      <div class="cbtns"><a class="ghost sm" href="${esc(p.url)}" target="_blank" rel="noopener">Open preview ↗</a>${p.installer ? `<a class="ghost sm" href="${esc(p.installer)}" target="_blank" rel="noopener">Installer .lua</a>` : ''}</div>
      ${p.status === 'approved' && p.installer && !DEMO && me.role === 'editor' ? `<button class="ghost sm" data-save-part="${esc(p.name)}">Save to parts library</button>` : ''}
      ${p.status === 'review' ? `<input id="pvn-${esc(p.name)}" placeholder="What to change (optional)"><div class="cbtns"><button class="gold sm grow" data-pv-ok="${esc(p.name)}">Approve</button><button class="ghost sm" data-pv-no="${esc(p.name)}">Request changes</button></div>` : ''}</div>`;
  }).join('') || '<p class="dim small">No previews yet.</p>';
  $('previewList').querySelectorAll('[data-save-part]').forEach(b => action(b, async () => {await requestData('/parts/save',{name:b.dataset.savePart}); await loadParts();}));
  $('previewList').querySelectorAll('[data-pv-ok]').forEach(b => b.onclick = () => send({ type: 'preview_review', name: b.dataset.pvOk, verdict: 'approve', text: $('pvn-' + b.dataset.pvOk).value }));
  $('previewList').querySelectorAll('[data-pv-no]').forEach(b => b.onclick = () => { const t = $('pvn-' + b.dataset.pvNo).value.trim(); if (!t) { $('pvn-' + b.dataset.pvNo).focus(); return; } send({ type: 'preview_review', name: b.dataset.pvNo, verdict: 'changes', text: t }); });
}
function renderAssets() {
  renderPreviews(); renderNeeds();
  const open = assets.filter(a => a.status === 'requested').length;
  $('assetBadge').textContent = open; $('assetBadge').classList.toggle('hidden', !open);
  if (panel !== 'assets') return;
  const order = { requested: 0, uploading: 0, ready: 1, skipped: 2 };
  const list = [...assets].sort((a, b) => order[a.status] - order[b.status] || b.t - a.t);
  $('assetList').innerHTML = list.map(a => { const by = byId(a.by) || {};
    return `<div class="asset ${esc(a.status)}"><div class="ah"><span class="kind">${esc(a.kind)}</span><b>${esc(a.name)}</b>
      <span class="ast">${a.status === 'ready' ? '✅ ' + esc(a.assetId) : a.status === 'skipped' ? 'skipped' : a.status === 'uploading' ? '⬆️ uploading…' : '⏳ needed'}</span></div>
      <small class="dim">asked by ${esc(by.emoji || '')} ${esc(by.name || a.by)}${a.notes ? ' · ' + esc(a.notes) : ''}${a.file ? ' · file: ' + esc(a.file) : ''}</small>
      ${a.upload_error && a.status === 'requested' ? `<small class="uperr">⚠️ Auto-upload didn't work: ${esc(a.upload_error)}</small>` : ''}
      <pre>${esc(a.prompt)}</pre>
      ${a.status === 'requested' ? `<div class="arow">${a.file ? `<button class="gold sm" data-up="${esc(a.id)}">⬆️ Upload for me</button>` : ''}<button class="ghost sm" data-copy="${esc(a.id)}">Copy prompt</button><button class="ghost sm" data-skip="${esc(a.id)}">Skip</button></div>
      <div class="arow"><input inputmode="numeric" placeholder="Paste asset id or rbxassetid://…" id="aid-${esc(a.id)}"><button class="gold sm" data-fill="${esc(a.id)}">Save</button></div>` : ''}</div>`;
  }).join('') || `<div class="empty"><b>Nothing needed yet</b>When an agent needs a texture, sound, model or animation, the request shows up here with a prompt you can copy.</div>`;
  $('assetList').querySelectorAll('[data-copy]').forEach(b => b.onclick = async () => {
    const a = assets.find(x => x.id === b.dataset.copy);
    try { await navigator.clipboard.writeText(a.prompt); b.textContent = 'Copied!'; } catch { b.textContent = 'Select it above'; }
  });
  $('assetList').querySelectorAll('[data-up]').forEach(b => b.onclick = () => { if (!editorOnly()) return;
    if (DEMO) { toast('Demo: on your PC this uploads the file to your Roblox account through Studio'); return; }
    send({ type: 'asset_upload', id: b.dataset.up }); b.disabled = true; b.textContent = '⬆️ Uploading…'; });
  $('autoUp').checked = !!prefs.auto_upload;
  $('assetList').querySelectorAll('[data-skip]').forEach(b => b.onclick = () => send({ type: 'asset_skip', id: b.dataset.skip }));
  $('assetList').querySelectorAll('[data-fill]').forEach(b => b.onclick = () => {
    const v = $('aid-' + b.dataset.fill).value.replace(/\D/g, '');
    if (!v) { $('aid-' + b.dataset.fill).focus(); return; }
    send({ type: 'asset_fill', id: b.dataset.fill, assetId: v }); toast('Asset saved. The agent is wiring it in.', 'plan');
  });
}
function renderQuestions() {
  const box = $('askStack');
  const open = questions.filter(q => q.status === 'open');
  box.classList.toggle('hidden', !open.length || exploring());
  renderNeeds();
  if (!open.length) return;
  askI = Math.min(askI, open.length - 1);
  const q = open[askI], a = byId(q.agent) || {};
  box.innerHTML = `<div class="qhead"><span>${esc(a.emoji || '❓')} <b>${esc(a.name || q.agent)}</b> asks</span>
      ${open.length > 1 ? `<span class="qnav"><button data-d="-1" aria-label="Previous question">‹</button><span class="dim">${askI + 1}/${open.length}</span><button data-d="1" aria-label="Next question">›</button></span>` : ''}</div>
    <div class="qq">${esc(q.question)}</div>${q.why ? `<small class="qwhy">${esc(q.why)}</small>` : ''}
    <div class="qopts">${q.options.map((o, i) => `<button data-i="${i}">${esc(o)}</button>`).join('')}</div>
    <details><summary class="small dim">Something else…</summary><div class="qother"><input maxlength="300" placeholder="Type your own answer"><button class="gold sm">Send</button></div></details>`;
  const pick = choice => {
    if (!editorOnly()) return;
    if (DEMO) { toast('Demo: on your PC the helper gets your answer and carries on', 'plan'); return; }
    send({ type: 'question_answer', id: q.id, choice });
    q.status = 'answered'; renderQuestions();
    toast(`💬 Sent to ${a.name || 'the helper'}`, 'plan');
  };
  box.querySelectorAll('.qopts button').forEach(b => b.onclick = () => pick(q.options[+b.dataset.i]));
  box.querySelectorAll('.qnav button').forEach(b => b.onclick = () => { askI = (askI + +b.dataset.d + open.length) % open.length; renderQuestions(); });
  const inp = box.querySelector('.qother input');
  box.querySelector('.qother button').onclick = () => { const v = inp.value.trim(); if (v) pick(v); else inp.focus(); };
  inp.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); box.querySelector('.qother button').click(); } };
}
function renderGate() {
  const g = studioGate || {}, w = g.waiting || [];
  $('gateCard').classList.toggle('hidden', !w.length || exploring());
  if (!w.length) return;
  const names = w.map(id => (byId(id) || {}).name || id).join(', ');
  $('gateCard').innerHTML = `<b>🛑 Studio isn't ready</b><span class="small">${esc(g.reason || 'Open your place in Studio.')}</span>
    <small class="dim" style="display:block;margin-top:4px">Waiting: ${esc(names)}. They start by themselves once it's fixed.</small>
    <div class="row"><button class="gold sm" id="gateRe">Check again</button><button class="ghost sm" id="gateGo">Go ahead anyway</button></div>`;
  $('gateRe').onclick = () => { send({ type: 'studio_recheck' }); toast('Checking Studio…'); };
  $('gateGo').onclick = () => { if (editorOnly()) send({ type: 'studio_skip' }); };
}
// ---- day / night look (just for this device) ----
const THEMES = ['auto', 'day', 'night'];
let theme = 'auto';
try { theme = localStorage.getItem('village-theme') || 'auto'; } catch {}
function isNightNow() {
  if (theme === 'day') return false;
  if (theme === 'night') return true;
  const h = new Date().getHours();
  return h >= 19 || h < 7;
}
function applyTheme(instant = false) {
  const night = isNightNow();
  document.body.classList.toggle('dark', night || world?.kind?.() === '2d');   // the 2D view is always dark
  try { world?.setNight?.(night, instant); } catch {}
  const icon = night ? '🌃' : '☀️';
  $('themeBtn').innerHTML = `<span>${icon}</span><em>Look: ${theme === 'auto' ? 'Auto' : theme === 'day' ? 'Day' : 'Night'}</em>`;
  $('themeBtn').title = { auto: 'Look: Auto (follows your clock). Click for Day.', day: 'Look: Day. Click for Night.', night: 'Look: Night. Click for Auto.' }[theme];
  document.querySelector('meta[name=theme-color]')?.setAttribute('content', night ? '#0c1430' : '#5ec8ef');
}
$('themeBtn').onclick = () => {
  theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length];
  try { localStorage.setItem('village-theme', theme); } catch {}
  applyTheme();
  toast({ auto: '🌗 Auto: day and night follow your clock', day: '☀️ Day look', night: '🌃 Night look' }[theme]);
};
setInterval(() => { if (theme === 'auto') applyTheme(); }, 60000);
applyTheme(true);
function renderAutopilot() {
  const on = !!prefs.autopilot;
  $('autoPilot').classList.toggle('on', on);
  $('autoPilot').innerHTML = `<span>🤖</span><em>Autopilot: ${on ? 'on' : 'off'}</em>`;
}
$('autoPilot').onclick = () => {
  if (!editorOnly()) return;
  if (DEMO) { toast('Demo: on your PC the Director would decide for you while you\'re away', 'plan'); return; }
  const on = !prefs.autopilot;
  send({ type: 'prefs_set', autopilot: on });
  toast(on ? '🤖 Autopilot on: the Director decides while you\'re away (logged in vault/decisions.md)' : '🙋 Autopilot off: questions come to you again', 'plan');
};
$('autoUp').onchange = e => {
  if (!editorOnly()) { e.target.checked = !!prefs.auto_upload; return; }
  if (DEMO) { toast('Demo: on your PC helpers would upload their files by themselves'); e.target.checked = false; return; }
  send({ type: 'prefs_set', auto_upload: e.target.checked });
  toast(e.target.checked ? '⬆️ Auto-upload on. Waiting files go up now.' : 'Auto-upload off. Helpers will ask you instead.', 'plan');
};
$('clearDone').onclick = () => { if (!board.some(b => b.status === 'done')) { toast('No finished tasks to clear'); return; } send({ type: 'board_clear' }); };
function renderFeed() {
  if (panel !== 'feed') return;
  const f = $('feedFilter').value;
  const items = feed.filter(x => !f || x.agent === f).slice(-150).reverse();
  $('feedList').innerHTML = items.map(x => { const a = byId(x.agent) || {};
    return `<div class="fitem ${esc(x.kind)}"><span class="em">${esc(a.emoji || '•')}</span><span>${esc(x.text)}${x.img ? `<br><img src="${esc(x.img)}" alt="screenshot">` : ''}</span><span class="tm">${ago(x.t)}</span></div>`; }).join('') || '<div class="empty"><b>Quiet so far</b>Everything the agents do shows up here.</div>';
}
$('feedFilter').onchange = renderFeed;
function renderSetup() {
  const rows = [
    ['studio_mcp', 'Roblox Studio MCP', setup.studio_mcp ? `Connected servers: ${(setup.mcp_servers || []).join(', ')}` : 'Studio → Assistant → … → Manage MCP Servers, then paste the entry into <code>config.json</code>. Without it agents can only edit files.'],
    ['rojo', 'Rojo', setup.rojo ? 'Found. Run <code>rojo serve</code> in workspace/ and press Connect in the Studio plugin.' : 'Run <code>rokit install</code> in workspace/ (installs Rojo, Selene, StyLua, luau-lsp).'],
    ['selene', 'Selene + StyLua checks', setup.selene && setup.stylua ? 'Agents can run lint + format checks.' : 'Comes with <code>rokit install</code>. Without it, run_checks skips linting.'],
    ['profilestore', 'ProfileStore', setup.profilestore ? 'Bundled in src/server/lib. Turn on Studio API access so data saves in playtests.' : 'Missing from src/server/lib.'],
    ['project_written', 'Game idea written', setup.project_written ? 'vault/project.md has your idea.' : 'Write your idea in <code>workspace/vault/project.md</code>, or just tell the Planner.'],
    ['style_guide', 'Style guide', setup.style_guide ? 'vault/design/style-guide.md is approved. Every helper follows it and the Critic enforces it.' : 'Not written yet. The Asset Artist writes it in your first plan (added automatically), or fill <code>vault/design/style-guide.md</code> yourself.'],
    ['first_minute', 'First minute planned', setup.first_minute ? 'vault/design/first-minute.md is planned. The Playtester times it every round.' : 'The Planner writes it with your first plan. The Playtester times it every round.'],
    ['ffmpeg', 'ffmpeg (for video attachments)', setup.ffmpeg ? 'Agents can watch videos you attach (cut into frames).' : 'Optional: install ffmpeg so agents can watch videos you attach. Screenshots work without it.'],
    ['blender', 'Blender (optional)', setup.blender ? 'Blender MCP is set up for the Modeler, Asset Artist and VFX (one at a time). Keep Blender open: the MCP for Blender add-on starts its server when Blender opens.' : 'Optional: install Blender + uv, run <code>uvx mcp-for-blender setup</code>, enable <b>Interface: MCP for Blender</b> in Blender (Edit > Preferences > Add-ons), add the <code>blender</code> entry from config.example.json. Then modelers build real meshes and animations.'],
    ['codex', 'ChatGPT / Codex (optional)', setup.codex ? 'Codex CLI found. Switch any helper to it on its card (Brain: ChatGPT · Codex).' : 'Optional: <code>npm i -g @openai/codex</code>, run <code>codex</code> once and sign in with ChatGPT. Then helpers can use it instead of Claude.'],
    ['password', 'Password set', setup.password ? 'Safe to share with share.bat.' : 'Set <code>"password"</code> in config.json before sharing online.'],
  ];
  const OPTIONAL = ['blender', 'codex', 'ffmpeg', 'style_guide', 'first_minute'];
  const missing = rows.filter(r => !setup[r[0]] && !OPTIONAL.includes(r[0])).length;
  if (!checks) $('setupBadge').classList.toggle('hidden', DEMO || !missing);
  if (panel !== 'setup') return;
  $('setupList').innerHTML = (DEMO ? '<p class="dim">Demo mode: this is what the checklist looks like on your PC.</p>' : '') +
    rows.map(([k, label, hint]) => `<div class="srow"><span class="ic">${setup[k] ? '✅' : '⚠️'}</span><div><b>${label}</b><small>${hint}</small></div></div>`).join('');
}
function renderUpdate() {
  const u = updateState || {};
  const ed = me.role !== 'viewer';
  $('updPill').classList.toggle('hidden', DEMO || !u.available || !ed || u.restarting);
  $('updPill').textContent = u.applying ? '⏳ Updating…' : '⬆️ Update';
  if (panel !== 'setup') return;
  const short = s => (s || '').slice(0, 7);
  let txt;
  if (DEMO) txt = 'On your PC this checks your GitHub repo and updates the app in one click. Your game, config and saves are never touched.';
  else if (u.restarting) txt = '✅ Updated. Restarting… refresh this page in a few seconds.';
  else if (u.applying) txt = '⏳ Downloading and installing… (your game, config and saves are kept)';
  else if (u.checking) txt = '⏳ Checking GitHub…';
  else if (u.error) txt = '⚠️ ' + u.error + (!u.has_token ? ' Add your update key below.' : '');
  else if (u.available) txt = `New version ready${u.message ? ': “' + u.message + '”' : ''}. Updates app files and the starter model library. Your game, config.json, saves and library/mine stay as they are, and replaced files are backed up in backups/.`;
  else if (u.latest) txt = `✅ You're on the newest version (${short(u.current)}).`;
  else txt = 'Not checked yet.';
  $('updText').textContent = txt;
  $('updWhen').textContent = u.checked ? 'checked ' + ago(u.checked) : '';
  $('updGo').classList.toggle('hidden', DEMO || !u.available || !ed || u.applying || u.restarting);
  $('updCheck').disabled = !!(u.checking || u.applying);
  $('updKeyState').textContent = u.has_token ? '· saved' : '· not set';
  $('updKey').classList.toggle('hidden', DEMO || !ed);
}
function startUpdate() {
  if (!editorOnly()) return;
  updateState.applying = true; renderUpdate();
  send({ type: 'update_apply' });
}
$('updPill').onclick = () => { openPanel('setup'); };
$('updGo').onclick = startUpdate;
$('updCheck').onclick = () => { if (DEMO) { toast('Demo: on your PC this checks GitHub for a newer version'); return; } send({ type: 'update_check' }); };
$('updTokSave').onclick = () => { if (!editorOnly()) return; send({ type: 'update_token', token: $('updTok').value.trim() }); $('updTok').value = ''; };
$('updTok').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); $('updTokSave').click(); } };
const CICON = { ok: '✅', fail: '❌', warn: '⚠️', info: 'ℹ️' };
function renderChecks() {
  if (checks && !DEMO) $('setupBadge').classList.toggle('hidden', !checks.some(c => c.status === 'fail'));
  if (panel !== 'setup') return;
  if (DEMO) { $('checkList').innerHTML = '<p class="dim small">Demo mode: on your PC this checks Claude, Studio, Rojo, Blender and uploads, with a Fix button for each problem.</p>'; return; }
  if (!checks) { $('checkList').innerHTML = '<p class="dim small">Checking…</p>'; return; }
  const bad = checks.filter(c => c.status === 'fail').length;
  const order = { fail: 0, warn: 1, ok: 2, info: 3 };
  $('checkList').innerHTML = (bad ? '' : '<p class="allgood small">Everything needed is set up.</p>') +
    [...checks].sort((a, b) => order[a.status] - order[b.status]).map(c => `<div class="crow"><span class="ic">${CICON[c.status] || '•'}</span>
      <div><b>${esc(c.label)}</b><small>${esc(c.detail)}</small></div>
      ${c.fix && me.role !== 'viewer' ? `<button class="${c.status === 'fail' ? 'gold' : 'ghost'} sm" data-fix="${esc(c.id)}">${esc(c.fix.label)}</button>` : ''}</div>`).join('');
  $('checkList').querySelectorAll('[data-fix]').forEach(b => b.onclick = async () => {
    const c = checks.find(x => x.id === b.dataset.fix); if (!c || !editorOnly()) return;
    if (c.fix.kind === 'open') { window.open(c.fix.value, '_blank', 'noopener'); return; }
    if (c.fix.kind === 'copy') { try { await navigator.clipboard.writeText(c.fix.value); toast('📋 Copied: ' + c.fix.value); } catch { toast(c.fix.value); } return; }
    b.disabled = true; b.textContent = 'Working…';
    send({ type: 'setup_fix', id: c.fix.value || c.id });
  });
  const n = checks.filter(c => c.status === 'fail').length;
  $('setupBadge').classList.toggle('hidden', !n);
}
function askChecks() { if (!DEMO) send({ type: 'setup_check' }); }
$('toDirector').onclick = () => {
  const keep = $('cInput').value;
  openCard('director');
  $('cInput').value = keep; $('cInput').focus();
  toast('👑 The Director splits it up and hands parts to the right helpers');
};
$('checkAgain').onclick = () => { checks = null; renderChecks(); askChecks(); };
const VICON = { ok: '✅', partial: '🟡', fail: '❌', skip: '➖' };
function studioStatus() {
  const st = verifyState.items.filter(i => i.id.startsWith('mcp:') && i.id !== 'mcp:blender');
  if (!st.length) return null;
  return st.some(i => i.status === 'ok') ? 'ok' : st.some(i => i.status === 'partial') ? 'partial' : 'fail';
}
function renderVerify() {
  const s = studioStatus();
  if (!DEMO) $('studioLine').textContent = verifyState.running && !s ? '⏳ Testing Studio…'
    : s === 'ok' ? '🟢 Studio connected' : s === 'partial' ? '🟡 Studio not answering' : s === 'fail' ? '🔴 Studio MCP not set up'
    : setup.studio_mcp ? '⚪ Studio not tested yet' : '🟠 Studio not connected';
  if (panel !== 'setup') return;
  $('verifyBtn').disabled = verifyState.running; $('fullCheckBtn').disabled = verifyState.running;
  $('verifyBtn').innerHTML = verifyState.running ? '<span class="vspin">⏳</span> Testing… (first run can take a minute)' : '🔌 Test connections';
  $('verifyWhen').textContent = verifyState.t ? 'last test ' + ago(verifyState.t) : '';
  if (DEMO && !verifyState.items.length) verifyState.items = [
    { id: 'mcp:Roblox_Studio', label: 'Roblox Studio (built-in MCP)', status: 'ok', detail: '6 tools, get_studio_mode answered: Edit mode' },
    { id: 'mcp:robloxstudio', label: 'Roblox Studio (robloxstudio-mcp)', status: 'ok', detail: '38 tools, get_place_info answered' },
    { id: 'mcp:blender', label: 'Blender', status: 'partial', detail: "Server runs but the app on the other end didn't answer → Open Blender with the MCP for Blender add-on enabled." },
    { id: 'rojo', label: 'Rojo', status: 'ok', detail: 'rojo serve is running. Press Connect in the Studio Rojo plugin.' }];
  if (!verifyState.items.length && !verifyState.running) return;
  const order = i => i.id.startsWith('mcp') ? 0 : ({ studio_rw: 1, audit: 2, build: 3, logic: 4, claude: 5 })[i.id] ?? 6;
  const rows = [...verifyState.items].sort((a, b) => order(a) - order(b)).map(i => `<div class="vrow"><span class="ic">${VICON[i.status] || '•'}</span><div><b>${esc(i.label)}</b><small>${esc(i.detail)}</small></div></div>`).join('');
  $('verifyList').innerHTML = rows + (verifyState.running ? '<div class="vrow"><span class="ic vspin">⏳</span><div><small>Still checking the rest…</small></div></div>' : '');
}
$('fullCheckBtn').onclick = () => {
  if (DEMO) { send({ type: 'verify', full: true }); toast('Demo check: on your PC this tests your real Studio', 'plan'); return; }
  if (editorOnly()) send({ type: 'verify', full: true, claude: $('verifyClaude').checked });
};
$('verifyBtn').onclick = () => {
  if (DEMO) { send({ type: 'verify' }); return; }
  send({ type: 'verify', claude: $('verifyClaude').checked });
};
$('runChecks').onclick = () => { $('checksOut').classList.remove('hidden'); $('checksOut').textContent = 'Running rojo build + selene + stylua…'; send({ type: 'checks' }); };

// ---- agent card ----
function openCard(id) {
  rememberDraft();
  document.querySelector('[data-tab="role"]').textContent = roleTabs[id];
  selected = id; setTimeout(tellHere); world.stopRotate();
  $('cInput').value = draftFor(id).text;
  renderAttach();
  const a = byId(id);
  if (innerWidth < 900) closePanel();
  $('card').classList.remove('hidden');
  $('cTitle').textContent = `${a.emoji} ${a.name}${id === 'planner' ? "'s hall" : "'s desk"}`;
  $('cAvatar').textContent = a.emoji; $('cAvatar').style.background = a.color;
  $('cName').textContent = a.name; $('cRole').textContent = a.blurb;
  $('cBlurb').textContent = a.blurb + '.';
  $('cAccess').textContent = { full: 'builds in Studio', test: 'playtests only', read: 'read-only Studio' }[a.studio] || '';
  $('cLane').innerHTML = (a.writes || []).map(w => `<span class="chip lane">${esc(w)}</span>`).join('');
  $('cSkillChips').innerHTML = (a.skills || []).map(n => `<span class="chip">🧩 ${esc(n)}</span>`).join('');
  $('cPrompt').textContent = a.prompt.trim();
  $('cInput').placeholder = id === 'planner' ? 'Describe what you want to build. I\'ll plan it for your approval…'
    : id === 'director' ? 'Follow-ups, fixes, “what\'s blocked?”…' : `Tell ${a.name} what to do…`;
  $('cRoute').classList.toggle('hidden', id === 'director' || id === 'planner' || DEMO);
  document.querySelectorAll('.chip-agent').forEach(c => c.classList.toggle('sel', c.dataset.id === id));
  $('cExamples').innerHTML = (EXAMPLES[id] || []).map(e => `<button type="button">${esc(e)}</button>`).join('');
  const extra = id === 'librarian' ? '<button type="button" class="gold sm" id="cLibEnter">📚 Walk into the Library</button>'
    : id === 'scout' ? '<button type="button" class="gold sm" id="cResearch">🔭 Research a game (never edits your game)</button>' : '';
  if (extra) $('cExamples').insertAdjacentHTML('afterbegin', extra);
  if ($('cLibEnter')) $('cLibEnter').onclick = libEnter;
  if ($('cResearch')) $('cResearch').onclick = () => { closeCard(); dash.analyze(''); };
  $('cExamples').querySelectorAll('button').forEach(b => b.onclick = () => { $('cInput').value = b.textContent; $('cInput').focus(); });
  world.focus(id);
  renderCard(); renderSkills(); renderEngines(); syncOverlay();
  if (tab === 'memory') loadMemory();
  loadDesk();
}
function closeCard() { rememberDraft(); $('card').classList.add('hidden'); selected = null; setTimeout(tellHere); syncOverlay(); document.querySelectorAll('.chip-agent').forEach(c => c.classList.remove('sel')); }
$('cClose').onclick = closeCard;
function renderEngines() {
  for (const a of agents) { const e = $('eng-' + a.id); if (e) e.textContent = engines[a.id] === 'codex' ? '🟢' : ''; }
  const nCodex = agents.filter(a => engines[a.id] === 'codex').length, nClaude = agents.length - nCodex;
  $('brainNow').textContent = !nCodex ? `all ${nClaude} on Claude` : !nClaude ? `all ${nCodex} on Codex` : `mixed: ${nClaude} Claude · ${nCodex} Codex`;
  document.querySelectorAll('#brainAll [data-all]').forEach(b => {
    const all = b.dataset.all === 'codex' ? nCodex === agents.length : nClaude === agents.length;
    b.classList.toggle('on', all);
    b.classList.toggle('off', me.role === 'viewer' || (b.dataset.all === 'codex' && !DEMO && !setup.codex));
    b.title = b.dataset.all === 'codex' && !setup.codex && !DEMO ? 'Install the Codex CLI first (see the checklist below)' : '';
  });
  if ($('engAll')) $('engAll').classList.toggle('hidden', me.role === 'viewer');
  if (!selected) return;
  document.querySelectorAll('.engine button').forEach(b => {
    b.classList.toggle('on', (engines[selected] || 'claude') === b.dataset.eng);
    b.disabled = me.role === 'viewer' || (b.dataset.eng === 'codex' && !DEMO && !setup.codex);
    b.title = b.dataset.eng === 'codex' && !setup.codex && !DEMO ? 'Install the Codex CLI first (see Setup)' : '';
  });
}
document.querySelectorAll('.engine button').forEach(b => b.onclick = () => {
  if (!selected || (engines[selected] || 'claude') === b.dataset.eng) return;
  send({ type: 'set_engine', agent: selected, engine: b.dataset.eng });
});
function setAllEngines(eng) {
  const label = eng === 'codex' ? 'ChatGPT · Codex' : 'Claude';
  if (me.role === 'viewer') { toast('View only: ask the host to switch helpers', 'blk'); return; }
  if (eng === 'codex' && !DEMO && !setup.codex) { toast('Install the Codex CLI first: npm i -g @openai/codex, then run codex and sign in', 'blk'); return; }
  if (agents.every(a => (engines[a.id] || 'claude') === eng)) { toast(`Everyone is already on ${label}`); return; }
  send({ type: 'set_engine_all', engine: eng });
  toast(`🧠 Switching all ${agents.length} helpers to ${label}…`, 'plan');
}
document.querySelectorAll('#brainAll [data-all]').forEach(b => b.onclick = () => setAllEngines(b.dataset.all));
$('engAll').onclick = e => { e.preventDefault(); if (selected) setAllEngines(engines[selected] || 'claude'); };
function setMore(open) {
  document.querySelector('.tabs').classList.toggle('open', open);
  $('moreTab').setAttribute('aria-expanded', open);
  $('moreTab').textContent = open ? 'Less ▴' : 'More ▾';
}
$('moreTab').onclick = () => setMore(!document.querySelector('.tabs').classList.contains('open'));
function renderSkills() {
  const a = byId(selected);
  $('cSkills').innerHTML = (a.skills || []).map(n => {
    const sk = skillLib[n];
    if (!sk) return `<div class="skill missing"><summary>🧩 ${esc(n)}<small>Not installed. Run setup_skills to install it.</small></summary></div>`;
    return `<details class="skill"><summary>🧩 ${esc(n)}<small>${esc(sk.description)}</small></summary><div class="sbody">${esc(sk.body)}</div></details>`;
  }).join('') || '<p class="dim">No skills assigned.</p>';
}
function renderCard() {
  const s = stats[selected]; if (!s) return;
  $('cStatus').textContent = s.status + (s.queue ? ` · ${s.queue} queued` : ''); $('cStatus').className = 'status ' + s.status;
  $('cPerf').textContent = s.perf;
  $('cNow').textContent = s.status === 'working' ? s.current : 'Idle';
  $('cTasks').textContent = s.tasks; $('cTools').textContent = s.tools; $('cErr').textContent = s.errors;
  $('cBlocked').textContent = s.blocked || 0; $('cCost').textContent = '$' + s.cost.toFixed(2);
  const hist = history[selected] || [];
  $('cMsgs').innerHTML = hist.filter(m => m.role !== 'tool').map(m =>
    m.role === 'from' ? `<div class="m from">📨 from ${esc(byId(m.who)?.name || m.who)}: ${esc(m.text)}</div>`
      : m.role === 'image' ? `<div class="shot"><img src="${esc(m.text)}" alt="Studio screenshot" loading="lazy"><small>📸 screenshot from Studio</small></div>`
      : m.role === 'rate' ? (m.rated ? `<div class="m rate done">${m.rated === 1 ? '👍' : '👎'} you rated this job</div>`
        : `<div class="m rate" data-run="${esc(m.run)}"><span>${m.status === 'ok' ? 'How did this job go?' : 'This job failed. Rate it?'}</span>`
          + `<button data-rate="1" title="Good: save as an example">👍</button><button data-rate="-1" title="Bad: the helper learns from it">👎</button>`
          + (m.save ? `<button class="undojob" data-undo="${esc(m.save)}" title="Put the game files back to before this job">↩️ Undo</button>` : '') + `</div>`)
      : m.role === 'attach' ? `<div class="shot me">${/\.(mp4|mov|webm|mkv|avi|m4v)$/i.test(m.text) ? `<div class="m me">🎬 video attached</div>` : `<img src="${esc(m.text)}" alt="your attachment" loading="lazy">`}</div>`
      : `<div class="m ${esc(m.role)}">${m.role === 'me' && m.by && m.by !== me.name ? `<b>${esc(m.by)}:</b> ` : ''}${m.role === 'bot' ? fmt(m.text) : esc(m.text)}</div>`).join('') || '<p class="dim">No messages yet. Say something below, or tap an example.</p>';
  $('cLive').innerHTML = hist.filter(m => m.role === 'tool').slice(-80).map(m => `<div class="m tool">🔧 ${esc(m.text)}</div>`).join('') || '<p class="dim">No actions yet.</p>';
  if (tab === 'messages' || tab === 'live') { const b = document.querySelector('.tabbody'); b.scrollTop = b.scrollHeight; }
}
let memoryRequest = 0;
async function loadMemory() {
  const request = ++memoryRequest, aid = selected;
  $('cMem').textContent = 'Loading…';
  if (DEMO) { $('cMem').textContent = demoMemory(selected); return; }
  const r = await fetch('/memory/' + aid).then(r => r.json()).catch(() => ({ text: '(could not load)' }));
  if (selected === aid && request === memoryRequest) $('cMem').textContent = r.text;
}
document.querySelectorAll('.tabs button[data-tab]').forEach(b => b.onclick = () => {
  tab = b.dataset.tab;
  document.querySelectorAll('.tabs button[data-tab]').forEach(x => x.classList.toggle('on', x === b));
  setMore(false);
  document.querySelectorAll('[data-pane]').forEach(p => p.classList.toggle('hidden', p.dataset.pane !== tab));
  if (tab === 'memory') loadMemory();
  loadDesk();
  renderCard();
});
function renderAttach() {
  const pending = selected ? draftFor(selected).files : [];
  $('cAttach').classList.toggle('hidden', !pending.length);
  $('cAttach').innerHTML = pending.map((f, i) => `<div class="att ${f.busy ? 'busy' : ''}">${f.kind === 'video' ? '🎬 video' : `<img src="${esc(f.preview)}" alt="">`}<button type="button" data-rm="${i}" aria-label="Remove">✕</button></div>`).join('');
  $('cAttach').querySelectorAll('[data-rm]').forEach(b => b.onclick = () => { pending.splice(+b.dataset.rm, 1); renderAttach(); });
}
const readB64 = file => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(',')[1]); r.onerror = rej; r.readAsDataURL(file); });
// one uploader for every attachment tray: chat, Create and "ask for changes"
async function uploadInto(list, files, render, max = 8) {
  const room = Math.max(0, max - list.length);
  if (!room) { toast(`Up to ${max} attachments`, 'blk'); return; }
  for (const file of [...files].slice(0, room)) {
    if (!/^(image|video)\//.test(file.type)) { toast('Pictures or videos only', 'blk'); continue; }
    const isVid = file.type.startsWith('video');
    const item = { kind: isVid ? 'video' : 'image', preview: URL.createObjectURL(file), busy: true, name: file.name || 'screenshot.png' };
    list.push(item); render();
    if (file.size > 80 * 1024 * 1024) { toast('Max 80 MB per file', 'err'); list.splice(list.indexOf(item), 1); render(); continue; }
    try {
      if (DEMO) { item.url = item.preview; item.path = 'vault/uploads/' + item.name; }
      else {
        const r = await fetch('/upload', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: item.name, data: await readB64(file) }) }).then(r => r.json());
        if (r.error) throw new Error(r.error);
        Object.assign(item, r);
        if (r.note) toast(r.note, 'blk');
      }
      item.busy = false;
    } catch (err) { toast('Upload failed: ' + err.message, 'err'); if (list.includes(item)) list.splice(list.indexOf(item), 1); }
    render();
  }
}
function trayHtml(list) {
  return list.map((f, i) => `<div class="att ${f.busy ? 'busy' : ''}">${f.kind === 'video' ? '🎬 video' : `<img src="${esc(f.preview || f.url)}" alt="">`}<button type="button" data-rm="${i}" aria-label="Remove">✕</button></div>`).join('');
}
function bindTray(el, list, render) { el.querySelectorAll('[data-rm]').forEach(b => b.onclick = () => { list.splice(+b.dataset.rm, 1); render(); }); }
const forUpload = list => list.filter(f => !f.busy && f.path).map(({ kind, path, url, frames }) => ({ kind, path, url, frames }));
// screenshots from the clipboard and files dropped onto an area go into its tray
function pastedFiles(e) { return [...(e.clipboardData?.items || [])].filter(it => it.kind === 'file').map(it => it.getAsFile()).filter(Boolean); }
function dropZone(el, onFiles) {
  el.addEventListener('dragover', e => { if ([...e.dataTransfer.types].includes('Files')) { e.preventDefault(); el.classList.add('dropping'); } });
  el.addEventListener('dragleave', () => el.classList.remove('dropping'));
  el.addEventListener('drop', e => { el.classList.remove('dropping'); if (e.dataTransfer.files.length) { e.preventDefault(); onFiles(e.dataTransfer.files); } });
}
$('cFile').onchange = async e => {
  if (!selected) return;
  const files = [...e.target.files];
  e.target.value = '';
  await uploadInto(draftFor(selected).files, files, renderAttach, 6);
};
$('cForm').onsubmit = e => {
  e.preventDefault();
  if (me.guest === 'editor' && selected) return askAsGuest();
  if (!selected || me.role === 'viewer') return;
  rememberDraft();
  const draft = draftFor(selected);
  if (!draft.text.trim() && !draft.files.length) return;
  if (draft.files.some(f => f.busy)) { toast('Still uploading…', 'blk'); return; }
  if (draft.attempt?.waiting) { toast('Waiting for delivery confirmation.', 'blk'); return; }
  const text = draft.text.trim() || 'Take a look at this.';
  const files = draft.files.map(({kind, path, url, frames}) => ({kind, path, url, frames}));
  const signature = JSON.stringify([text, files]);
  if (draft.attempt?.signature !== signature) {
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('');
    draft.attempt = { id, signature, text, files: [...draft.files], original: draft.text };
  }
  const attempt = draft.attempt;
  attempt.waiting = true;
  if (!send({ type: 'chat', agent: selected, text, files, message_id: attempt.id })) {
    attempt.waiting = false;
    toast('Disconnected. Your draft is here. Send again after reconnecting.', 'err');
  } else if (DEMO) {
    confirmChat(selected, attempt.id);
  }
};
async function askAsGuest() {   // a friend's message to a helper is a request: the owner's plan pays, so the owner decides
  const aid = selected, text = $('cInput').value.trim(); if (!text) return;
  const d = await team.act('ask', { agent: aid, text }); if (!d) return;
  if (draftFor(aid).text.trim() === text || $('cInput').value.trim() === text) { draftFor(aid).text = ''; if (selected === aid) $('cInput').value = ''; }
  toast(d.state === 'asked' ? 'Sent. The owner decides if it runs (see Team).' : 'Sent to the helper.', 'plan');
}
$('cInput').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitForm('cForm'); } };
$('cStop').onclick = () => selected && send({ type: 'stop', agent: selected });
$('cReset').onclick = () => { if (!selected) return; history[selected] = []; send({ type: 'reset', agent: selected }); renderCard(); };
document.addEventListener('click', e => {
  const img = e.target.closest('.shot img, .fitem img');
  if (img) { $('lightImg').src = img.src; $('lightbox').classList.remove('hidden'); }
});
$('lightbox').onclick = () => $('lightbox').classList.add('hidden');
addEventListener('keydown', e => { if (e.key === 'Escape') { if (!$('markupModal').classList.contains('hidden')) { $('markupModal').classList.add('hidden'); return; } if (!$('lightbox').classList.contains('hidden')) { $('lightbox').classList.add('hidden'); return; } if (!$('card').classList.contains('hidden')) closeCard(); else if (panel) closePanel(); else if (overview.isOpen()) { overview.close(); markNav(); } else if (world.isExploring()) setExplore(false); } });

// ---- debates ----
const DEBATE_PRESETS = [
  ['💰 Monetization', 'Study how Blox Fruits, Steal a Brainrot and Dress to Impress make Robux. Which monetization method works best for OUR game?', ['scout', 'economy', 'gamepass']],
  ['🔁 Core loop', 'What should our core gameplay loop be so players come back tomorrow?', ['playtester', 'economy', 'planner']],
  ['🎨 Art style', 'What art and UI style should our game use to stand out on the front page?', ['artist', 'ui', 'critic']],
];
function setupDebateForm() {
  const opts = agents.filter(a => a.id !== 'director').map(a => `<option value="${esc(a.id)}">${esc(a.emoji)} ${esc(a.name)}</option>`).join('');
  ['dA1', 'dA2', 'dA3'].forEach((id, i) => { $(id).innerHTML = opts; $(id).value = DEBATE_PRESETS[0][2][i]; });
  $('debatePresets').innerHTML = DEBATE_PRESETS.map((p, i) => `<button type="button" data-i="${i}">${esc(p[0])}</button>`).join('');
  $('debatePresets').querySelectorAll('button').forEach(b => b.onclick = () => { const p = DEBATE_PRESETS[+b.dataset.i]; $('debateQ').value = p[1]; ['dA1', 'dA2', 'dA3'].forEach((id, i) => $(id).value = p[2][i]); });
  $('debateForm').onsubmit = e => { e.preventDefault(); const q = $('debateQ').value.trim(); if (!q) { $('debateQ').focus(); return; }
    send({ type: 'debate', question: q, agents: [$('dA1').value, $('dA2').value, $('dA3').value] }); $('debateQ').value = ''; toast('🗣️ Debate started', 'plan'); };
}
function renderDebates() {
  if (panel !== 'plan') return;
  $('debateList').innerHTML = [...debates].reverse().map(d => `<div class="deb"><div class="q">${esc(d.question)}</div>
    <small class="dim">${esc(d.status === 'done' ? 'done' : d.status === 'judging' ? '⚖️ Director is judging…' : '🗣️ arguing…')} · asked by ${esc(d.by)}</small>
    ${Object.entries(d.args || {}).map(([a, t]) => `<details><summary>${esc(byId(a)?.emoji || '')} ${esc(byId(a)?.name || a)}</summary><div class="arg">${esc(t)}</div></details>`).join('')}
    ${d.verdict ? `<div class="verdict"><b>⚖️ Verdict</b>\n${esc(d.verdict)}</div><button class="gold sm" data-d="${esc(d.id)}" style="margin-top:6px">Send to Planner →</button>` : ''}</div>`).join('');
  $('debateList').querySelectorAll('[data-d]').forEach(b => b.onclick = () => { send({ type: 'debate_to_plan', id: b.dataset.d }); toast('Sent to the Planner', 'plan'); });
}

// ---- welcome back (resume interrupted work) ----
function showResume() {
  const n = interrupted.tasks.length, p = interrupted.plan;
  if (!n && !p && !interrupted.night) return;
  if (me.role === 'viewer') return;
  const bits = [];
  if (n) bits.push(`<b>${n} job${n > 1 ? 's' : ''}</b> stopped halfway`);
  if (p) bits.push(`your approved plan was <b>in the middle of phase ${esc(plan?.phase || 1)}</b>`);
  $('resumeText').innerHTML = bits.length ? `Last time the app closed while ${bits.join(' and ')}. Pick up where you left off?` : 'The night shift was running when the app closed.';
  $('resumeYes').classList.toggle('hidden', !bits.length);
  $('resumeNight').classList.toggle('hidden', !interrupted.night);
  $('resumeModal').classList.remove('hidden');
}
$('resumeYes').onclick = () => { send({ type: 'resume_work' }); $('resumeModal').classList.add('hidden'); toast('▶️ Resuming where you left off', 'plan'); };
$('resumeNo').onclick = () => { send({ type: 'dismiss_resume' }); $('resumeModal').classList.add('hidden'); };
$('resumeNight').onclick = () => { $('resumeModal').classList.add('hidden'); $('nightModal').classList.remove('hidden'); };

// ---- night shift ----
function renderNight() {
  $('nightBtn').classList.toggle('on', !!night.on);
  $('nightBtn').innerHTML = `<span>🌙</span><em>Night shift${night.on ? ': on' : ''}</em>`;
  $('nightBtn').classList.toggle('nighton', !!night.on); $('nightBtn').dataset.tip = night.on ? 'Night shift is on' : 'Night shift';
  if (night.on) {
    const end = new Date(night.until * 1000);
    $('tickerText').textContent = `🌙 Night shift: $${(night.spent || 0).toFixed(2)} of $${night.budget} · ${night.done || 0}/${night.max_tasks} tasks · ends ${end.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}`;
  }
}
$('nightBtn').onclick = () => {
  if (night.on) { send({ type: 'night_stop' }); return; }
  $('nightModal').classList.remove('hidden'); $('nHours').focus();
};
$('nCancel').onclick = () => $('nightModal').classList.add('hidden');
$('nightCard').onsubmit = e => { e.preventDefault(); $('nightModal').classList.add('hidden');
  send({ type: 'night_start', hours: +$('nHours').value || 8, budget: +$('nBudget').value || 0, max_tasks: +$('nTasks').value || 25 }); };

// ---- example prompts so beginners know what to type ----
// ---------------- 📚 Knowledge library panel (reading never costs AI) ----------------
// the 3D Library interior (libraryscene.js). Only one 3D scene renders at a time: the village pauses while you're inside.
// It needs three.js, so its code is only loaded the first time you walk in.
const NO_LIB = { activity() {}, setGraph() {}, setBooks() {}, close() {}, setMode: m => m, mode: () => 'room', starCount: () => 0 };
let libView = NO_LIB;
const libOpts = {
  onBook: id => { if (panel !== 'knowledge') openPanel('knowledge'); kbOpenBook(id); },
  onBack: () => libExit(),
  agentInfo: id => byId(id),
  onEntry: id => { if (panel !== 'knowledge') openPanel('knowledge'); kbOpenEntry(id); },
  onNeedGraph: () => kbSend({ type: 'kb_graph' }),
};
const libLive = [];
function libLiveAdd(m) {   // "Live now" list: who is using the library right now (real events only)
  const a = byId(m.agent); if (!a) return;
  libLive.unshift({ a, kind: m.kind, text: m.text || '', at: Date.now() }); libLive.length = Math.min(libLive.length, 5);
  if (!libScene.on) return;
  $('libLive').classList.remove('hidden');
  $('libLiveList').innerHTML = libLive.map(x => `<div class="lv"><span>${esc(x.a.emoji)}</span><span><b style="color:#efe7ff;text-transform:none;letter-spacing:0">${esc(x.a.name)}</b> ${esc(x.kind)}${x.text ? ': ' + esc(x.text.slice(0, 70)) : ''}</span><i>${Math.max(0, Math.round((Date.now() - x.at) / 1000))}s</i></div>`).join('');
}
let libBooksShown = null;
const libScene = {
  on: false,
  activity: m => { libView.activity(m); libLiveAdd(m); },
  render: () => { if (libScene.on && kb.books !== libBooksShown && kb.books.length) { libBooksShown = kb.books; libView.setBooks(kb.books); }
    $('libCount').textContent = kb.stats ? `· ${kb.stats.books} books · ${kb.stats.entries} entries` : ''; },
};
async function libEnter() {
  if (libScene.on) return;
  if (libView === NO_LIB) {
    try { libView = (await import('./libraryscene.js')).createLibraryScene($('libHost'), libOpts); }
    catch (e) { console.error('Library code failed to load', e); toast('The 3D Library couldn\'t load. Opening the books list instead.', 'warn'); openPanel('knowledge', true); return; }
    if (libScene.on) return;   // pressed twice
  }
  overview.close();
  libScene.on = true;
  document.body.classList.add('in-library');
  $('libHost').classList.remove('hidden');
  world.pause(true);
  closeCard();
  try {
    libView.open(kb.books); libBooksShown = kb.books;
  } catch (e) {   // the 3D view couldn't start (graphics/browser): put the village back and say why
    console.error('Library scene failed', e);
    try { libView.close(); } catch {}
    libScene.on = false;
    $('libHost').classList.add('hidden');
    document.body.classList.remove('in-library', 'lib-stars');
    world.pause(false);
    toast(`The 3D Library couldn't start on this device (${String(e?.message || e).slice(0, 120)}). Opening the side view instead.`, 'warn');
    if (panel !== 'knowledge') openPanel('knowledge');
    document.body.classList.add('side-kb');
    return;
  }
  let want = 'stars';
  try { if (localStorage.getItem('village-lib-mode') === 'room') want = 'room'; } catch {}
  try { libSetMode(want); }   // the star map is the main view
  catch (e) { console.error('Star map failed', e); try { libSetMode('room'); } catch {} toast('The star map couldn\'t start here, showing the reading room.', 'warn'); }
  if (!kb.loaded) kbSend({ type: 'kb_books' });
  libScene.render();
  $('libBack').focus();
}
// anything that breaks in the page shows up as a message instead of buttons silently doing nothing
let lastErrToast = 0;
window.addEventListener('error', e => {
  if (Date.now() - lastErrToast < 15000) return;
  lastErrToast = Date.now();
  toast(`Something went wrong in the page: ${String(e.message || e.error || '').slice(0, 140)}. Try Ctrl+F5; if it keeps happening, send Claude a screenshot.`, 'warn');
});
function libExit() {
  if (!libScene.on) return;
  libScene.on = false;
  libView.close(); libBooksShown = null;
  document.body.classList.remove('lib-stars'); $('libMode').textContent = '🌌 Star map'; $('libLive').classList.add('hidden');
  $('libHost').classList.add('hidden');
  document.body.classList.remove('in-library');
  world.pause(false);
}
$('libBack').onclick = libExit;
function libSetMode(want) {
  const m = libView.setMode(want);
  document.body.classList.toggle('lib-stars', m === 'stars');
  $('libMode').textContent = m === 'stars' ? '📚 Reading room' : '🌌 Star map';
  $('libMode').setAttribute('aria-pressed', String(m === 'stars'));
  $('libHost').querySelector('.libhint').textContent = m === 'stars' ? 'Each star is a page · click one to open it · comets are helpers using the library right now'
    : 'Click a book to open it · drag to look around · Esc to leave';
}
$('libMode').onclick = () => { const m = libView.mode() === 'stars' ? 'room' : 'stars'; try { localStorage.setItem('village-lib-mode', m); } catch {} libSetMode(m); };
$('libPanelBtn').onclick = () => { if (panel !== 'knowledge') openPanel('knowledge'); };
$('kbEnter').onclick = libEnter;
const KB_STATUS = { verified_live: '✅ verified in Studio', tested_sim: '🧪 tested (sim)', observed: '👁️ observed', inferred: '💭 inferred',
  proposed: '💡 proposed', outdated: '🕰️ outdated', rejected: '⛔ rejected' };
const KB_SCOPE = { global: '🌍 reusable', game: '🎮 this game', agent: '🧑‍🔧 role lesson', preference: '❤️ preference', lesson: '🩹 lesson' };
const kb = { books: [], cats: [], stats: null, items: [], view: 'shelves', book: null, entry: null, back: [], query: '', fav: false,
  jobs: [], files: [], req: 0, loaded: false };
function kbSend(m) { if (DEMO) return demoKb(m); send(m); }
function kbCatColor(id) { return (kb.cats.find(c => c.id === id) || {}).color || '#64748b'; }
function kbCatTitle(id) { return (kb.cats.find(c => c.id === id) || {}).title || id; }
function kbTags(e) {
  return `<span class="kbtags"><span class="kbtag cat" style="background:${esc(kbCatColor(e.category))}">${esc(kbCatTitle(e.category))}</span>
    <span class="kbtag">${esc(KB_SCOPE[e.scope] || e.scope)}</span><span class="kbtag st-${esc(e.status)}">${esc(KB_STATUS[e.status] || e.status)}</span>
    ${e.approval === 'approved' ? '<span class="kbtag">👍 you approved</span>' : e.approval === 'rejected' ? '<span class="kbtag">👎 you rejected</span>' : ''}
    ${e.kind === 'mechanic' ? '<span class="kbtag">⚙️ mechanic</span>' : ''}</span>`;
}
function kbMd(s) {   // tiny, safe markdown: escape first, then headings and bullets
  return esc(s || '').replace(/^#{2,4} (.+)$/gm, '<h5>$1</h5>').replace(/^- /gm, '• ');
}
function kbOpen() {
  if (!kb.loaded) {
    kbSend({ type: 'kb_books' });
    // an old server (updated files, app not restarted yet) never answers: say so instead of doing nothing
    clearTimeout(kb.waitTimer);
    kb.waitTimer = setTimeout(() => {
      if (kb.loaded || panel !== 'knowledge') return;
      $('kbView').innerHTML = `<div class="kbform"><b>⚠️ The village server didn't answer</b>
        <p class="small">If you just pressed Update, the app is still running the old version. Close the village window
        (the black start.bat window), start it again, then refresh this page.</p>
        <button class="gold sm" id="kbRetry">Try again</button></div>`;
      $('kbRetry').onclick = () => kbOpen();
    }, 6000);
  }
  renderKb();
}
function kbGo(view, extra = {}) { kb.back.push({ view: kb.view, book: kb.book, entry: kb.entry }); Object.assign(kb, { view }, extra); renderKb(); }
function kbBack() { const p = kb.back.pop(); if (p) Object.assign(kb, p); else kb.view = 'shelves'; renderKb(); }
function kbSearch() {
  kb.query = $('kbQuery').value.trim();
  const any = kb.query || $('kbCat').value || $('kbScope').value || $('kbStatus').value || kb.fav;
  if (!any) { kb.view = 'shelves'; renderKb(); return; }
  kb.req++;
  kbSend({ type: 'kb_search', req: kb.req, query: kb.query, category: $('kbCat').value, scope: $('kbScope').value,
    status: $('kbStatus').value, favorites: kb.fav, limit: 60 });
  kb.view = 'results'; kb.items = null; renderKb();
}
function renderKbStats() {
  const s = kb.stats;
  $('kbStats').textContent = s ? `${s.entries} entries · ${s.books} books · ${s.mechanics} reusable mechanics · ${s.verified} verified in Studio · ${s.preferences} preferences` +
    (s.fts ? '' : ' · (simple search: this Python has no FTS5)') : 'Loading…';
}
function renderKbJobs() {
  const live = (kb.jobs || []).filter(j => !['done', 'failed', 'cancelled'].includes(j.status) || Date.now() / 1000 - (j.updated || 0) < 600);
  const STEPS = ['resolve', 'library', 'collect', 'analyze', 'save', 'librarian'];
  $('kbJobs').innerHTML = live.slice(-4).reverse().map(j => `<div class="kbjob"><b>🔭 ${esc(j.title || j.reference)}</b>
    <span class="dim"> · ${esc(j.status)}${j.message ? ': ' + esc(j.message) : ''}</span>
    <div class="steps">${STEPS.map(s => `<span class="${j.done_steps?.includes(s) ? 'done' : j.step === s ? 'on' : ''}">${s}</span>`).join('')}</div>
    <div class="row" style="margin-top:6px;display:flex;gap:6px">${j.book_id ? `<button class="ghost sm" data-book="${esc(j.book_id)}">Open its book</button>` : ''}
    ${['queued', 'running'].includes(j.status) && me.role !== 'viewer' ? `<button class="ghost sm" data-cancel="${esc(j.id)}">Cancel</button>` : ''}</div></div>`).join('');
  $('kbJobs').querySelectorAll('[data-book]').forEach(b => b.onclick = () => kbOpenBook(b.dataset.book));
  $('kbJobs').querySelectorAll('[data-cancel]').forEach(b => b.onclick = () => kbSend({ type: 'kb_research_cancel', id: b.dataset.cancel }));
}
function kbOpenBook(id) {
  kb.req++;
  kbSend({ type: 'kb_search', req: kb.req, book_id: id, limit: 100 });
  kbGo('book', { book: id, items: null });
}
function kbOpenEntry(id) { kbSend({ type: 'kb_get', id }); kbGo('entry', { entry: { id, loading: true } }); }
function renderKb() {
  if (panel !== 'knowledge' && !libScene.on) return;
  renderKbStats(); renderKbJobs();
  const v = $('kbView');
  const listHtml = items => !items ? '<p class="dim small">Searching…</p>' : !items.length ? '<p class="dim small">Nothing found yet. Research a game, or helpers add knowledge as they work.</p>' :
    items.map(e => `<button class="kbitem" data-e="${esc(e.id)}"><b>${esc(e.title)}</b>${kbTags(e)}<small>${esc((e.summary || '').slice(0, 180))}</small></button>`).join('');
  if (kb.view === 'shelves') {
    const handbook = b => b.kind === 'research' && b.meta && b.meta.shelf === 'handbook';
    const groups = [['📘 Handbooks', kb.books.filter(handbook)], ['🎮 Games you build', kb.books.filter(b => b.kind === 'game')],
      ['🔭 Researched games', kb.books.filter(b => b.kind === 'research' && !handbook(b))],
      ['📚 All topics', kb.books.filter(b => b.kind === 'category' && b.n)]];
    const row = bs => `<div class="shelfrow">${bs.map(b =>
      `<button class="book" style="background:${esc(b.color)};height:${Math.min(78, 44 + (b.n || 0) * 3)}px" data-book="${esc(b.id)}" title="${esc(b.title)} (${b.n || 0})">${esc(b.title)} <i>${b.n || 0}</i></button>`).join('')}</div>`;
    v.innerHTML = groups.filter(g => g[1].length).map(([t, bs]) => t === '📚 All topics'   // 26 topic books: folded away
      ? `<details class="shelf"><summary><h4>${t} (${bs.length})</h4></summary>${row(bs)}</details>`
      : `<div class="shelf"><h4>${t}</h4>${row(bs)}</div>`).join('')
      || '<p class="dim small">Loading the shelves…</p>';
  } else if (kb.view === 'results') {
    v.innerHTML = `<button class="kbback">‹ Shelves</button>` + listHtml(kb.items);
  } else if (kb.view === 'book') {
    const b = kb.books.find(x => x.id === kb.book) || { title: kb.book };
    const chapters = {};
    (kb.items || []).forEach(e => (chapters[e.chapter || (e.kind === 'mechanic' ? 'Reusable mechanics' : e.kind === 'report' ? 'Reports' : 'Notes')] ||= []).push(e));
    v.innerHTML = `<button class="kbback">‹ Back</button><h3 style="margin:4px 0 2px">${esc(b.title)}</h3>
      ${b.meta?.url ? `<a class="small" href="${esc(b.meta.url)}" target="_blank" rel="noopener noreferrer">${esc(b.meta.url)}</a>` : ''}
      ${b.kind === 'research' && me.role !== 'viewer' ? `<div class="kbacts"><button class="ghost sm" id="kbDeeper">🔭 Research deeper</button></div>` : ''}
      ${!kb.items ? '<p class="dim small">Opening…</p>' : Object.entries(chapters).map(([c, es]) => `<div class="shelf"><h4>${esc(c)}</h4>${listHtml(es)}</div>`).join('') || '<p class="dim small">This book is empty so far.</p>'}`;
    const d = $('kbDeeper'); if (d) d.onclick = () => { closePanel?.(); dash.analyze(b.meta?.url || b.title); };
  } else if (kb.view === 'entry') {
    const e = kb.entry;
    if (!e || e.loading) { v.innerHTML = '<button class="kbback">‹ Back</button><p class="dim small">Opening…</p>'; }
    else {
      const ed = me.role !== 'viewer' && !DEMO;
      const srcs = (e.sources || []).map(s => { const u = s.url || (String(s.ref || '').startsWith('http') ? s.ref : '');
        return `<li>${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(s.title || u)}</a>` : esc(s.title || s.ref || '')}${s.note ? ` <span class="dim">(${esc(s.note)})</span>` : ''}${s.grade ? ` <span class="kbtag">${esc(s.grade)}</span>` : ''}</li>`; }).join('');
      const fields = Object.entries(e.fields || {}).map(([k, val]) => `<li><b style="display:inline">${esc(k)}:</b> ${esc(typeof val === 'string' ? val : JSON.stringify(val))}</li>`).join('');
      v.innerHTML = `<div class="kbentry"><button class="kbback">‹ Back</button><h3>${esc(e.title)}</h3>${kbTags(e)}
        <p class="small dim">${esc(e.id)} · rev ${e.rev} · by ${esc(e.created_by)}${e.source_game ? ' · from ' + esc(e.source_game) : ''} · updated ${ago(e.updated)}</p>
        <p><b>${esc(e.summary)}</b></p><div class="kbbody">${kbMd(e.body)}</div>
        ${fields ? `<div class="kbsec"><b>Details</b><ul>${fields}</ul></div>` : ''}
        ${srcs ? `<div class="kbsec"><b>Sources</b><ul>${srcs}</ul></div>` : '<div class="kbsec dim">No sources recorded.</div>'}
        ${(e.links || []).length ? `<div class="kbsec"><b>Related</b><ul>${e.links.map(l => `<li><a href="#" data-e="${esc(l.other)}">${esc(l.title)}</a> <span class="dim">(${esc(l.kind)})</span></li>`).join('')}</ul></div>` : ''}
        ${(e.usage || []).length ? `<div class="kbsec"><b>Used</b><ul>${e.usage.slice(0, 12).map(u => `<li>${esc(u.kind)} by ${esc(u.agent || 'someone')}${u.game ? ' in ' + esc(u.game) : ''} · ${ago(u.at)}${u.note ? ': ' + esc(u.note) : ''}</li>`).join('')}</ul></div>` : ''}
        <div class="kbacts">
          <button class="ghost sm" id="kbStar">${e.favorite ? '★ Saved' : '☆ Save'}</button>
          ${ed ? `${e.kind === 'mechanic' || e.scope === 'global' ? '<button class="gold sm" id="kbApply">⚙️ Use in this game…</button>' : ''}
          <button class="ghost sm" id="kbOk">👍 Approve</button><button class="ghost sm" id="kbNo">👎 Reject</button>
          <button class="ghost sm" id="kbEdit">✏️ Edit</button><button class="ghost sm" id="kbLink">🔗 Link…</button>
          <button class="ghost sm" id="kbMoreR">🔭 Research deeper</button><button class="ghost sm" id="kbDel">🗑️ Remove</button>` : ''}
        </div>
        <details><summary class="small dim">History (${(e.revisions || []).length})</summary><ul class="small">${(e.revisions || []).map(r =>
          `<li>rev ${r.rev} · ${esc(r.by)} · ${ago(r.at)}${r.note ? ' · ' + esc(r.note) : ''} ${ed && r.rev !== e.rev ? `<button class="ghost sm" data-rev="${r.rev}">Restore</button>` : ''}</li>`).join('')}</ul></details>
        <div id="kbEditBox"></div></div>`;
      const on = (id, f) => { const b = $(id); if (b) b.onclick = f; };
      on('kbStar', () => kbSend({ type: 'kb_fav', id: e.id, on: !e.favorite }));
      on('kbOk', () => kbSend({ type: 'kb_update', id: e.id, changes: { approval: 'approved' }, expected_rev: e.rev }));
      on('kbNo', () => kbSend({ type: 'kb_update', id: e.id, changes: { approval: 'rejected' }, expected_rev: e.rev }));
      on('kbDel', () => { kbSend({ type: 'kb_delete', id: e.id }); toast('Removed (it stays in history)'); kbBack(); });
      on('kbMoreR', () => { $('kbRef').value = e.source_game || e.title; $('kbQ').value = 'Go deeper on: ' + e.title; $('kbResearchForm').classList.remove('hidden'); $('kbQ').focus(); });
      on('kbApply', () => kbEditor('apply', e));
      on('kbEdit', () => kbEditor('edit', e));
      on('kbLink', () => kbEditor('link', e));
      v.querySelectorAll('[data-rev]').forEach(b => b.onclick = () => kbSend({ type: 'kb_restore_rev', id: e.id, rev: +b.dataset.rev }));
    }
  }
  v.querySelectorAll('.kbback').forEach(b => b.onclick = kbBack);
  v.querySelectorAll('[data-book]').forEach(b => b.onclick = () => kbOpenBook(b.dataset.book));
  v.querySelectorAll('[data-e]').forEach(b => b.onclick = ev => { ev.preventDefault(); kbOpenEntry(b.dataset.e); });
  if (libScene.on) libScene.render?.();
}
function kbEditor(mode, e) {
  const box = $('kbEditBox');
  if (mode === 'edit') {
    box.innerHTML = `<form class="kbform" onsubmit="return false"><b>Edit</b><input id="kbETitle" maxlength="160" value="${esc(e.title)}">
      <textarea id="kbESum" rows="3" maxlength="1200">${esc(e.summary)}</textarea><textarea id="kbEBody" rows="8" maxlength="20000">${esc(e.body)}</textarea>
      <div class="row"><select id="kbEStatus">${Object.entries(KB_STATUS).map(([k, t]) => `<option value="${k}" ${k === e.status ? 'selected' : ''}>${t}</option>`).join('')}</select>
      <select id="kbECat">${kb.cats.map(c => `<option value="${c.id}" ${c.id === e.category ? 'selected' : ''}>${esc(c.title)}</option>`).join('')}</select></div>
      <div class="row"><button class="gold sm" id="kbESave">Save</button><button class="ghost sm" id="kbEX">Cancel</button></div></form>`;
    $('kbESave').onclick = () => kbSend({ type: 'kb_update', id: e.id, expected_rev: e.rev, note: 'edited by hand', changes: {
      title: $('kbETitle').value, summary: $('kbESum').value, body: $('kbEBody').value, status: $('kbEStatus').value, category: $('kbECat').value } });
    $('kbEX').onclick = () => { box.innerHTML = ''; };
  } else if (mode === 'link') {
    box.innerHTML = `<form class="kbform" onsubmit="return false"><b>Link to another entry</b><input id="kbLTo" placeholder="Entry id, e.g. K1a2b3c4d5e">
      <select id="kbLKind"><option>related</option><option>uses</option><option>contradicts</option><option>supersedes</option><option>applied_in</option></select>
      <div class="row"><button class="gold sm" id="kbLGo">Link</button></div></form>`;
    $('kbLGo').onclick = () => { kbSend({ type: 'kb_link', a: e.id, b: $('kbLTo').value.trim(), kind: $('kbLKind').value }); kbSend({ type: 'kb_get', id: e.id }); };
  } else if (mode === 'apply') {
    box.innerHTML = `<form class="kbform" onsubmit="return false"><b>⚙️ Use “${esc(e.title)}” in ${esc(currentGameName())}</b>
      <small class="dim">The Planner adapts it to this game and sends you a plan to approve, like any other plan. Nothing changes until you approve.</small>
      <textarea id="kbAppNote" rows="3" maxlength="500" placeholder="Optional: how should it fit? e.g. fish rarity instead of loot boxes"></textarea>
      <div class="row"><button class="gold sm" id="kbAppGo">Ask the Planner</button></div></form>`;
    $('kbAppGo').onclick = () => { kbSend({ type: 'kb_apply', id: e.id, note: $('kbAppNote').value }); box.innerHTML = ''; };
  }
}
function currentGameName() { return (kb.games || []).find(g => g.slug === kb.game)?.name || 'this game'; }
function kbForm(kind) {
  kb.view === 'shelves' || kbGo('shelves');
  const v = $('kbView');
  const f = document.createElement('form'); f.className = 'kbform'; f.onsubmit = () => false;
  if (kind === 'note') {
    f.innerHTML = `<b>✏️ Add a note</b><input id="kbNT" maxlength="160" placeholder="Title"><textarea id="kbNS" rows="2" maxlength="1200" placeholder="One-line summary"></textarea>
      <textarea id="kbNB" rows="5" maxlength="20000" placeholder="Details (optional)"></textarea>
      <div class="row"><select id="kbNC">${kb.cats.map(c => `<option value="${c.id}">${esc(c.title)}</option>`).join('')}</select>
      <select id="kbNScope"><option value="global">Reusable (all games)</option><option value="game">Only this game</option></select></div>
      <div class="row"><button class="gold sm" id="kbNGo">Add</button></div>`;
  } else {
    f.innerHTML = `<b>❤️ Add a preference</b><small class="dim">Helpers see these when they work. Edit or remove them any time; your newest instructions always win.</small>
      <div class="row"><select id="kbPS"><option value="likes">I like</option><option value="dislikes">I don't like</option></select></div>
      <textarea id="kbPT" rows="2" maxlength="600" placeholder="e.g. big rare-item reveals with a slow build-up"></textarea><div class="row"><button class="gold sm" id="kbPGo">Save</button></div>`;
  }
  v.prepend(f);
  const go = f.querySelector('.gold');
  go.onclick = () => {
    if (kind === 'note') {
      if (!$('kbNT').value.trim()) return toast('Give it a title', 'blk');
      kbSend({ type: 'kb_add', entry: { title: $('kbNT').value, summary: $('kbNS').value, body: $('kbNB').value, category: $('kbNC').value,
        scope: $('kbNScope').value, status: 'proposed', kind: 'note' } });
    } else {
      const t = $('kbPT').value.trim(); if (!t) return;
      kbSend({ type: 'kb_pref', stance: $('kbPS').value, statement: ($('kbPS').value === 'likes' ? 'Likes: ' : 'Dislikes: ') + t });
    }
    f.remove(); toast('📚 Saved to the library');
  };
}
document.querySelectorAll('.kbtabs [data-go]').forEach(b => b.onclick = () => openPanel(b.dataset.go, true));
$('kbGo').onclick = kbSearch;
$('kbQuery').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); kbSearch(); } };
['kbCat', 'kbScope', 'kbStatus'].forEach(id => $(id).onchange = kbSearch);
$('kbFav').onclick = () => { kb.fav = !kb.fav; $('kbFav').setAttribute('aria-pressed', kb.fav); $('kbFav').textContent = kb.fav ? '★ Saved' : '☆ Saved'; kbSearch(); };
$('kbResearchBtn').onclick = () => { closePanel?.(); dash.open('research'); };
$('kbResearchX').onclick = () => $('kbResearchForm').classList.add('hidden');
$('kbFiles').onchange = e => uploadInto(kb.files, e.target.files, () => { $('kbFileN').textContent = kb.files.length ? `${kb.files.length} attached${kb.files.some(f => f.busy) ? ' (uploading…)' : ''}` : ''; }, 6);
$('kbResearchGo').onclick = () => {
  if (!editorOnly()) return;
  const ref = $('kbRef').value.trim();
  if (!ref && !kb.files.length) return toast('Type a game name or link, or attach pictures/video', 'blk');
  if (kb.files.some(f => f.busy)) return toast('Still uploading…', 'blk');
  kbSend({ type: 'kb_research', reference: ref, question: $('kbQ').value.trim(), deep: $('kbDeep').checked, not_roblox: $('kbOutside').checked,
    files: kb.files.map(f => ({ kind: f.kind, path: f.path, frames: f.frames || [] })) });
  kb.files = []; $('kbFileN').textContent = ''; $('kbResearchForm').classList.add('hidden'); $('kbRef').value = ''; $('kbQ').value = '';
};
$('kbAddNote').onclick = () => editorOnly() && kbForm('note');
$('kbAddPref').onclick = () => editorOnly() && kbForm('pref');
$('kbImport').onclick = () => editorOnly() && kbSend({ type: 'kb_import' });
$('kbBackupBtn').onclick = () => editorOnly() && kbSend({ type: 'kb_backup' });
$('kbRestoreBtn').onclick = () => { if (editorOnly()) kbSend({ type: 'kb_backups' }); };
$('kbDupBtn').onclick = () => kbSend({ type: 'kb_dups' });
$('kbStatsBtn').onclick = () => kbSend({ type: 'kb_analytics' });
$('kbTidyBtn').onclick = () => editorOnly() && kbSend({ type: 'kb_tidy' });
$('kbImproveBtn').onclick = () => { kbSend({ type: 'kb_improve_status' }); kbSend({ type: 'exam_status' }); };
$('kbPlayersBtn').onclick = () => { closePanel?.(); dash.open('mine'); };
$('kbRecBtn').onclick = () => kbSend({ type: 'kb_recordings' });
$('kbDigestBtn').onclick = () => kbSend({ type: 'kb_digest' });
const mdLite = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
function renderDigest(m) {
  const old = $('kbView').querySelector('.kbdigest'); if (old) old.remove();
  $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform kbdigest"><b>${esc(m.title)}</b>${DEMO ? ' <small class="dim">(demo)</small>' : ''}
    <small class="dim">Built from your data by code (no AI cost). Sent every week${me.role !== 'viewer' ? ' (and to Discord if you connected the bot)' : ''}.</small>
    ${(m.sections || []).map(([h, lines]) => `<h5>${esc(h)}</h5>${lines.map(l => `<div class="small">${mdLite(l)}</div>`).join('')}`).join('')}</div>`);
}
function renderRecordings(m) {
  const old = $('kbView').querySelector('.kbrecs'); if (old) old.remove();
  const why = !m.enabled ? 'Recording is turned off (record_playtests in config.json).'
    : !m.windows ? 'Recordings need Windows, where Roblox Studio runs.' : (m.problem ? `Last time: ${m.problem}.` : '');
  $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform kbrecs"><b>🎬 Playtest recordings</b>${DEMO ? ' <small class="dim">(demo)</small>' : ''}
    <small class="dim">While the Playtester, Bug Tester or Critic works, the app grabs the Roblox Studio window every few seconds. Only Studio itself is captured, never other apps, and it costs no AI tokens.</small>
    ${why ? `<p class="small">${esc(why)}</p>` : ''}
    <div class="recgrid">${(m.items || []).map(r => { const a = byId(r.agent);
      return `<figure><a href="${esc(r.url)}" target="_blank" rel="noopener"><img src="${esc(r.contact)}" alt="Playtest by ${esc(a?.name || r.agent)}" loading="lazy"></a>
      <figcaption>${esc(a ? a.emoji + ' ' + a.name : r.agent)} · ${r.frames} frames · ${new Date(r.at * 1000).toLocaleString()}${r.status === 'failed' ? ' · ⚠️ failed' : ''}<br><span class="dim">${esc((r.task || '').slice(0, 90))}</span></figcaption></figure>`; }).join('') || '<span class="small dim">No recordings yet.</span>'}</div></div>`);
}
function spark(series, color = '#2a9d8f') {
  const v = series.map(p => p[1]).filter(x => typeof x === 'number');
  if (v.length < 2) return '';
  const mn = Math.min(...v), mx = Math.max(...v), w = 160, h = 34;
  const pts = v.map((y, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(h - 3 - (mx === mn ? 0.5 : (y - mn) / (mx - mn)) * (h - 6)).toFixed(1)}`).join(' ');
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="2" points="${pts}"/></svg>`;
}
function renderPlayers(m) {
  const old = $('kbView').querySelector('.kbplayers'); if (old) old.remove();
  const s = m.summary, n = x => x == null ? '?' : (Math.round(x * 10) / 10).toLocaleString();
  const ed = me.role !== 'viewer' && !DEMO;
  const link = `<div class="row" style="margin-top:6px;gap:6px;flex-wrap:wrap"><input id="kbUni" placeholder="roblox.com/games/… link or Universe ID" style="flex:1;min-width:200px" value="${m.universe_id || ''}"><button class="gold sm" id="kbUniGo">${m.universe_id ? 'Change' : 'Link game'}</button>${m.universe_id ? '<button class="ghost sm" id="kbUniRefresh">↻ Refresh now</button>' : ''}</div>`;
  let body = '';
  if (!m.universe_id) body = '<p class="small">Link this game to its published Roblox game to see real player numbers. Read-only: nothing is ever changed or published.</p>';
  else if (!s || !s.latest || !s.latest.at) body = '<p class="small dim">No numbers yet (they are fetched every 6 hours, or press Refresh).</p>';
  else {
    const p = s.latest;
    body = `<div class="kbgrid"><div><b>${n(p.playing)}</b><small>playing at last check</small></div><div><b>${n(p.visits)}</b><small>total visits</small></div>
      <div><b>${s.visits_week == null ? '?' : '+' + n(s.visits_week)}</b><small>visits this week</small></div><div><b>${n(p.favorites)}</b><small>favorites</small></div>
      <div><b>${s.like_ratio == null ? '?' : s.like_ratio + '%'}</b><small>likes</small></div></div>
      ${Object.entries(s.metrics || {}).map(([k, x]) => `<div class="kbmetric"><span>${esc(x.label)}<br><b>${n(x.this_week)}${esc(x.unit)}</b>
        ${x.change_pct == null ? '' : `<small class="${x.change_pct >= 0 ? 'up' : 'down'}">${x.change_pct >= 0 ? '▲' : '▼'} ${Math.abs(x.change_pct)}% vs last week</small>`}</span>${spark(x.series)}</div>`).join('')}
      ${m.has_key ? '' : '<p class="small dim">Want daily players, retention, session length and revenue too? Add a Roblox API key with <b>only</b> the <code>universe-analytics → universe.analytics:read</code> permission as <code>roblox_analytics_key</code> in config.json.</p>'}
      <h5>Before / after each finished plan</h5>
      ${(s.markers || []).map(k => `<div class="small">• ${esc(k.text)} <span class="dim">(${new Date(k.at * 1000).toLocaleDateString()})</span>: ${esc(k.basis)} ${n(k.before)} → ${n(k.after)}${k.days_after < 7 ? ' <span class="dim">(still early)</span>' : ''}</div>`).join('') || '<span class="small dim">Appears after a plan finishes. Remember: changes only reach players after you publish.</span>'}
      <p class="small dim">Numbers moving after a change doesn't prove the change caused it (weekends, updates by others, Roblox events).</p>`;
  }
  const err = (m.errors || [])[0]?.problems || [];
  $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform kbplayers"><b>📈 Player stats</b>${DEMO ? ' <small class="dim">(demo numbers)</small>' : ''}
    ${err.length ? `<p class="small" style="color:#b91c1c">⚠️ ${err.map(esc).join('<br>')}</p>` : ''}${body}${ed ? link : ''}</div>`);
  const go = $('kbUniGo'); if (go) go.onclick = () => { kbSend({ type: 'kb_gamestats_link', ref: $('kbUni').value.trim() }); go.disabled = true; go.textContent = 'Checking…'; };
  const rf = $('kbUniRefresh'); if (rf) rf.onclick = () => { kbSend({ type: 'kb_gamestats_refresh' }); rf.disabled = true; };
}
function teamTotals(m) {
  const t = { jobs: 0, failed: 0, corrected: 0, cost: 0, tokens: 0 };
  Object.values(m || {}).forEach(a => { t.jobs += a.jobs; t.failed += a.failed; t.corrected += a.corrected; t.cost += a.cost; t.tokens += a.tokens; });
  return t.jobs ? { ...t, fail: t.failed / t.jobs, avgCost: t.cost / t.jobs, avgTok: t.tokens / t.jobs } : null;
}
function renderImprove(m) {
  const day = s => s ? new Date(s * 1000).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : 'not yet';
  const name = id => id === 'team' ? '👥 Everyone' : (byId(id) ? `${byId(id).emoji} ${byId(id).name}` : id);
  const groups = {};
  (m.rules || []).forEach(r => (groups[r.agent] ||= []).push(r));
  const reports = (m.reports || []).slice().reverse();
  const cmp = r => { const now = teamTotals(r.metrics), was = teamTotals(r.previous);
    if (!now) return '';
    const pct = (a, b) => b ? ` (${a <= b ? '▼' : '▲'} ${Math.abs(Math.round((a - b) / b * 100))}% vs the week before)` : '';
    return `<div class="small dim">${now.jobs} jobs · ${Math.round(now.fail * 100)}% failed${was ? pct(now.fail, was.fail) : ''} · ${now.corrected} corrected by you · avg ${Math.round(now.avgTok).toLocaleString()} tokens/job${was ? pct(now.avgTok, was.avgTok) : ''}${now.cost ? ` · avg $${now.avgCost.toFixed(3)}/job` : ''}</div>`; };
  const old = $('kbView').querySelector('.kbimprove'); if (old) old.remove();
  $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform kbimprove"><b>🔁 Self-improvement loop</b>
    <small class="dim">Every job is logged. ${m.enabled ? `Every ${m.every_days} days` : 'When you press the button'} code reads the logs and finds failures, wasted tokens and your corrections (no AI). Only then does the Librarian turn them into short rules, and rules that didn't stop the mistake get rewritten. Every helper gets its rules at the start of each job.</small>
    <div class="small" style="margin-top:6px">Last review: <b>${day(m.last_review)}</b> · next: <b>${m.enabled ? day(m.next_review) : 'off'}</b>${m.running ? ' · ⏳ running now' : ''}</div>
    ${me.role !== 'viewer' && !DEMO ? '<div class="row" style="margin-top:6px"><button class="gold sm" id="kbImproveGo">Run review now</button></div>' : ''}
    <h5>Rules in force (${(m.rules || []).length})</h5>
    ${Object.entries(groups).map(([a, rs]) => `<div class="small"><b>${esc(name(a))}</b>${rs.map(r => `<div style="margin:2px 0 2px 10px">• <a href="#" data-e="${esc(r.id)}">${esc(r.rule)}</a>${r.why ? `<br><span class="dim">why: ${esc(r.why)}</span>` : ''}</div>`).join('')}</div>`).join('') || '<span class="small dim">None yet. They appear after the first review that finds something.</span>'}
    <h5>Reviews</h5>
    ${reports.map(r => `<div class="small" style="margin-bottom:6px"><b>${day(r.at)}</b> · ${r.runs} runs read · ${r.issues} issues · ${esc(r.result || '')}${cmp(r)}</div>`).join('') || '<span class="small dim">No review yet.</span>'}
    </div>`);
  const go = $('kbImproveGo'); if (go) go.onclick = () => { kbSend({ type: 'kb_improve_run' }); go.disabled = true; go.textContent = 'Running…'; };
  renderExam();
  $('kbView').querySelectorAll('.kbimprove [data-e]').forEach(b => b.onclick = ev => { ev.preventDefault(); kbOpenEntry(b.dataset.e); });
}
let examState = null;
function renderExam() {   // 🎓 the agent exam, shown under the self-improvement loop
  const host = $('kbView').querySelector('.kbimprove'); if (!host || !examState) return;
  host.querySelector('.kbexam')?.remove();
  const e = examState, last = e.last, s = last?.summary || {}, c = last?.compare;
  const busy = e.status !== 'idle', edit = me.role !== 'viewer' && !DEMO;
  const pts = p => p == null ? '–' : p;
  host.insertAdjacentHTML('beforeend', `<div class="kbexam"><h5>🎓 Agent exam</h5>
    <small class="dim">The same small tasks every time, graded by code (Studio quality check + the Bug Tester's done-when checks). Run it after rules, prompts or models change to see if the helpers got better. It runs in its own "Agent exam" game, never in yours.</small>
    ${busy ? `<div class="small" style="margin-top:6px">⏳ ${esc(e.current || e.status)}${e.run ? ` · ${e.run.results.length}/${e.run.task_ids.length} done` : ''}</div>` : ''}
    ${last ? `<div class="examscore"><b>${pts(s.score)}</b><span>/ 100</span><small>${s.passed}/${s.tasks} passed · ${s.first_try} first try · $${(s.cost || 0).toFixed(2)} · ${s.minutes} min · ${new Date(last.started * 1000).toLocaleDateString()}</small></div>
      ${c ? `<div class="small">${c.verdict === 'better' ? '📈' : c.verdict === 'worse' ? '📉' : '➖'} ${esc(c.verdict)} than the time before${c.score_change != null ? ` (${c.score_change > 0 ? '+' : ''}${c.score_change} points)` : ''}${c.changed_setup?.length ? ` · changed since: ${[...new Set(c.changed_setup.map(k => ({ learned_rules: 'learned rules', rules_count: 'learned rules', models: 'AI models', prompts: 'helper instructions', fix_rounds: 'fix rounds' })[k] || k))].map(esc).join(', ')}` : ''}</div>` : ''}
      <details><summary class="small">Every task</summary>${last.results.map(r => `<div class="small">${r.status === 'passed' ? '✅' : r.status === 'failed' ? '❌' : '❔'} ${esc(r.title)} · ${esc(byId(r.agent)?.name || r.agent)} · <b>${pts(r.points)}</b>${r.rounds ? ` · ${r.rounds} fix round${r.rounds > 1 ? 's' : ''}` : ''}</div>`).join('')}</details>`
      : '<div class="small dim" style="margin-top:6px">No exam yet.</div>'}
    ${edit ? `<div class="row" style="margin-top:6px">${busy ? '<button class="sm" id="examStop">Stop exam</button>'
      : e.in_exam_game ? '<button class="gold sm" data-exam="quick">Quick exam (6 tasks)</button><button class="sm" data-exam="full">Full exam (20)</button>'
      : '<button class="gold sm" id="examPrep">Get exam game ready</button>'}</div>
      ${!busy && e.in_exam_game && !e.studio ? '<small class="dim">Open an empty Baseplate in Studio with the MCP plugin on first.</small>' : ''}` : ''}
    </div>`);
  host.querySelector('#examPrep')?.addEventListener('click', () => send({ type: 'exam_prepare' }));
  host.querySelector('#examStop')?.addEventListener('click', () => send({ type: 'exam_stop' }));
  host.querySelectorAll('[data-exam]').forEach(b => b.onclick = () => send({ type: 'exam_start', which: b.dataset.exam }));
}
function kbBars(rows, key, label = r => r[key], color = () => '#8b5e34') {
  const max = Math.max(1, ...rows.map(r => r.n || r.uses || 0));
  return rows.map(r => { const n = r.n ?? r.uses ?? 0;
    return `<div class="kbmeter"><span>${esc(label(r))}</span><i style="width:${Math.round(n / max * 100)}%;background:${esc(color(r))}"></i><b>${n}</b></div>`; }).join('') || '<span class="small dim">Nothing yet.</span>';
}
function renderKbAnalytics(m) {
  const a = m.analytics || {}, r = m.retrieval || {}, s = m.stats || {};
  const name = id => { const x = byId(id); return x ? `${x.emoji} ${x.name}` : String(id).replace('user:', '🙂 '); };
  $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform kbanalytics"><b>📊 Library stats</b>
    <small class="dim">Counted from the library database${DEMO ? ' (demo data)' : ''}. Retrieval numbers are measured since the app started, not estimated.</small>
    <div class="kbgrid"><div><b>${s.entries ?? 0}</b><small>entries</small></div><div><b>${s.books ?? 0}</b><small>books</small></div>
      <div><b>${s.mechanics ?? 0}</b><small>mechanics</small></div><div><b>${s.verified ?? 0}</b><small>verified in Studio</small></div>
      <div><b>${Math.round((a.db_bytes || 0) / 1024)} KB</b><small>on disk</small></div></div>
    <h5>Knowledge packets given to helpers</h5>
    <p class="small">${r.enabled === false ? 'Turned off in config.' : `${r.packets || 0} jobs got a packet (${r.empty || 0} empty). Average ${r.avg_chars || 0} chars (about ${r.approx_tokens_avg || 0} tokens), max ${r.max_chars || 0} of the ${r.budget_chars || 0}-char budget. Building one took ${r.avg_ms ?? 0} ms on average (max ${r.max_ms ?? 0} ms). No AI is used to build them.`}
    Librarian tidies: ${r.tidy_runs || 0} run, ${r.tidy_skipped || 0} skipped because nothing needed it.</p>
    <h5>By topic</h5>${kbBars(a.by_category || [], 'category', x => kbCatTitle(x.category), x => kbCatColor(x.category))}
    <h5>By evidence</h5>${kbBars(a.by_status || [], 'status', x => KB_STATUS[x.status] || x.status)}
    <h5>Who wrote it</h5>${kbBars(a.by_author || [], 'agent', x => name(x.agent))}
    <h5>Who reads it</h5>${kbBars(a.readers || [], 'agent', x => name(x.agent))}
    <h5>Most used</h5>${(a.top_used || []).map(e => `<div class="small"><a href="#" data-e="${esc(e.id)}">${esc(e.title)}</a> · ${e.uses} uses</div>`).join('') || '<span class="small dim">Nothing used yet.</span>'}
    <h5>Mechanics used in games</h5>${(a.applications || []).map(e => `<div class="small"><a href="#" data-e="${esc(e.id)}">${esc(e.title)}</a> · ${e.requested || 0} asked · ${e.applied || 0} worked · ${e.failed || 0} failed</div>`).join('') || '<span class="small dim">None yet.</span>'}
    <h5>Recently changed</h5>${(a.recent || []).map(e => `<div class="small"><a href="#" data-e="${esc(e.id)}">${esc(e.title)}</a> · ${esc(name(e.created_by))} · ${ago(e.updated)}</div>`).join('')}
    </div>`);
  $('kbView').querySelectorAll('.kbanalytics [data-e]').forEach(b => b.onclick = ev => { ev.preventDefault(); kbOpenEntry(b.dataset.e); });
}
$('kbActBtn').onclick = () => kbSend({ type: 'kb_activity' });
$('kbSide').onclick = () => { document.body.classList.toggle('side-kb'); $('kbSide').textContent = document.body.classList.contains('side-kb') ? '↔ Narrow' : '↔ Side view'; };
function kbMessage(m) {
  switch (m.type) {
    case 'kb_books': Object.assign(kb, { books: m.books, cats: m.categories, stats: m.stats, game: m.game, games: m.games, loaded: true, jobs: m.research || kb.jobs });
      if (!$('kbCat').options[1]) $('kbCat').insertAdjacentHTML('beforeend', m.categories.map(c => `<option value="${esc(c.id)}">${esc(c.title)}</option>`).join(''));
      renderKb(); return true;
    case 'kb_results': if (m.req && m.req !== kb.req) return true; kb.items = m.items; renderKb(); return true;
    case 'kb_entry': if (m.entry) { kb.entry = m.entry; if (kb.view !== 'entry') kbGo('entry', { entry: m.entry }); else renderKb(); } else renderKb(); return true;
    case 'kb_changed': kb.loaded = false; if (panel === 'knowledge' || libScene.on) { kbSend({ type: 'kb_books' });
      if (kb.view === 'entry' && kb.entry?.id) kbSend({ type: 'kb_get', id: kb.entry.id });
      else if (kb.view === 'book') { kb.req++; kbSend({ type: 'kb_search', req: kb.req, book_id: kb.book, limit: 100 }); } }
      else $('kbBadge').classList.remove('hidden'); return true;
    case 'kb_activity': libScene.activity?.(m); return true;
    case 'kb_graph': libView.setGraph(m, kb.books, kb.cats); return true;
    case 'kb_analytics': renderKbAnalytics(m); return true;
    case 'kb_digest': if (panel === 'knowledge') renderDigest(m); return true;
    case 'kb_recordings': if (panel === 'knowledge') renderRecordings(m); return true;
    case 'kb_gamestats': if (panel === 'knowledge') renderPlayers(m); return true;
    case 'kb_improve_status': if (panel === 'knowledge') renderImprove(m); if (m.last?.reason) toast('🔁 ' + m.last.reason, 'plan'); return true;
    case 'kb_tidy': toast((m.ran ? '📚 ' : '') + m.reason, m.ran ? 'plan' : ''); return true;
    case 'kb_research_jobs': kb.jobs = m.jobs || []; renderKbJobs(); if (m.jobs?.some(j => j.status === 'running')) $('kbBadge').classList.remove('hidden'); return true;
    case 'kb_backups': $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform"><b>♻️ Restore the library</b><small class="dim">Your current library is backed up first, so this can be undone.</small>
      ${(m.items || []).map(b => `<div class="row"><span class="small">${esc(b.name)} · ${Math.round(b.size / 1024)} KB · ${ago(b.at)}</span><button class="ghost sm" data-restore="${esc(b.name)}">Restore</button></div>`).join('') || '<span class="small dim">No backups yet.</span>'}</div>`);
      $('kbView').querySelectorAll('[data-restore]').forEach(b => b.onclick = () => kbSend({ type: 'kb_restore_backup', name: b.dataset.restore })); return true;
    case 'kb_dups': $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform"><b>🧹 Possible duplicates</b>${(m.groups || []).map(g => `<div class="small">${g.map(x =>
      `<a href="#" data-e="${esc(x.id)}">${esc(x.title)}</a> (${esc(x.status)})`).join(' · ')} ${me.role !== 'viewer' ? `<button class="ghost sm" data-merge="${esc(g[0].id)}|${esc(g[1].id)}">Merge 2nd into 1st</button>` : ''}</div>`).join('') || '<span class="small dim">None found.</span>'}
      <b style="margin-top:6px">🕰️ Older than 6 months</b>${(m.stale || []).map(x => `<div class="small"><a href="#" data-e="${esc(x.id)}">${esc(x.title)}</a> · ${ago(x.updated)}</div>`).join('') || '<span class="small dim">Nothing stale.</span>'}</div>`);
      $('kbView').querySelectorAll('[data-merge]').forEach(b => b.onclick = () => { const [k, d] = b.dataset.merge.split('|'); kbSend({ type: 'kb_merge', keep: k, drop: d }); });
      $('kbView').querySelectorAll('[data-e]').forEach(b => b.onclick = ev => { ev.preventDefault(); kbOpenEntry(b.dataset.e); }); return true;
    case 'kb_activity_list': $('kbView').insertAdjacentHTML('afterbegin', `<div class="kbform"><b>🕘 Recent library activity</b>${(m.items || []).slice(0, 25).map(a =>
      `<div class="small">${esc((byId(a.agent) || {}).emoji || (a.agent.startsWith('user:') ? '🙂' : '•'))} ${esc((byId(a.agent) || {}).name || a.agent)} ${esc(a.kind)} ${a.text ? '“' + esc(a.text) + '”' : ''} · ${ago(a.at)}</div>`).join('')}</div>`); return true;
  }
  return false;
}

const EXAMPLES = {
  planner: ['Make an obby tycoon where you build a tower', 'Pet simulator with 3 zones and eggs', 'A sword game: pull the sword, get stronger, fight a boss', 'Add a shop and daily rewards to my game'],
  director: ["What's blocked right now?", 'Summarize what got built today', 'Fix the bugs on the board'],
  modeler: ['Build a spawn area with a fountain and paths', 'Blockout a small town: one complete street first'],
  scripter: ['Set up coins that save between sessions', 'Add a leaderboard for coins'],
  ui: ['Make a coin counter and a shop button', 'Polish the shop cards with hover and press effects'],
  vfx: ['Lightning sword: 1 slash, 2 advanced, 1 ultimate, preview first', 'Sparkle burst when you collect a coin'],
  sound: ['Sounds for coins, buying and clicking', 'Calm lobby music that loops'],
  cinematic: ['Short intro flyover when you first join', 'Plan a 30 second trailer the game plays by itself'],
  gamepass: ['Add a 2x Coins game pass', 'Coin packs players can buy with Robux'],
  economy: ['Make prices so the first upgrade takes 40 seconds', 'Is my game too grindy?'],
  security: ['Check all remotes for exploits'],
  bugtester: ['Test everything with 2 players', 'Look at this video of a bug'],
  playtester: ['Play it like a new player and tell me what is boring'],
  librarian: ['Tidy the library: merge duplicates and flag stale entries', 'What do we know about pet hatching systems?', 'Summarize the mechanics we learned from researched games'],
  scout: ['Research sprint: top 20 videos on retention, loops, UI, monetization', 'How do Blox Fruits, Steal a Brainrot and DTI make Robux?'],
  artist: ['Blueprint a plasma blaster: hero shot, exploded view, 360 turnaround', 'Make a preview page for a lightning sword with 4 attacks'],
  critic: ['Review the latest sword animations frame by frame', 'Is our shop UI readable on a phone?'],
};

// ---- tutorial ----
const TOUR = [
  { t: 'Welcome to your AI game studio 👋', b: `<p>This village is a team of <b>17 AI helpers</b> that build a Roblox game <b>for you</b>, right inside Roblox Studio.</p><p>You don't need to know how to code. You describe what you want, approve a plan, and watch them work.</p><p>This tour takes about a minute.</p>` },
  { el: '#dock', flat: { el: '#flat .node[data-id=scripter]', b: '<p>Every card is a helper: tap one to talk to it. The card shows what it is doing now and what it said last.</p><ul><li>🧱 Modeler builds the world</li><li>📜 Scripter makes things work</li><li>🧪 Testers play it and find problems</li></ul><p>Drag to move around, scroll or pinch to zoom.</p>' }, t: 'Meet the team', b: `<p>Every helper has a desk in the office, six floors in all. They're all down here too: tap one to talk to it.</p><ul><li>🧱 Modeler builds the world</li><li>📜 Scripter makes things work</li><li>🖼️ UI Builder makes buttons and menus</li><li>🧪 Testers play it and find problems</li></ul><p>The dock shows the Planner, the Director and whoever is working. <b>👥 All helpers</b> shows everyone.</p>` },
  { el: '#dock-planner', flat: { el: '#flat .node[data-id=planner]', b: '<p>Tell the Planner your idea in normal words, like <i>"a pet simulator with 3 zones"</i>.</p><p>It writes a plan first. <b>Nothing gets built until you say yes.</b></p>' }, t: 'Always start with the 🧭 Planner', b: `<p>The Planner works on floor 6. Tell it your idea in normal words, like <i>"a pet simulator with 3 zones"</i>.</p><p>It writes a plan first. <b>Nothing gets built until you say yes.</b></p>` },
  { el: '.nb[data-panel=plan]', flat: { el: '.sb[data-go=plan]' }, t: 'Approve the plan', b: `<p>When the plan is ready, it pops up here. You'll see who does what, in phases.</p><ul><li><b>Approve & build</b> starts the work.</li><li>Or type what to change and press <b>Request changes</b>.</li></ul>` },
  { el: '.nb[data-panel=board]', flat: { el: '.sb[data-go=board]', b: '<p><b>Tasks</b> shows every task: to do, doing, blocked, done. A wire lights up when one helper hands work to another.</p><p><b>Overview</b> has today\'s numbers, and <b>Activity</b> shows everything they do, with screenshots from Studio.</p>' }, t: 'Watch the work', b: `<p>Everything else lives under <b>☰ More</b>. <b>Tasks</b> shows every task: to do, doing, blocked, done. The glowing arcs over the village show helpers handing work to each other.</p><p><b>Feed</b> shows everything they do, with screenshots from Studio.</p>` },
  { el: '.nb[data-panel=assets]', flat: { el: '.sb[data-go=assets]' }, t: 'Sometimes they need you', b: `<p>Helpers can't upload pictures, sounds or 3D models to Roblox. That needs <b>your</b> account.</p><p>When they need one, it shows up in <b>Assets</b> with a ready-made prompt. Make it (with an AI tool or by hand), upload it in Roblox, and paste the id back here.</p>` },
  { el: '#card', open: 'planner', t: 'Talking to a helper', b: `<p>Type here and press Enter. Not sure what to say? Tap one of the example buttons.</p><p>Press 📎 to attach <b>screenshots or videos</b>, like a picture of a game you like or a clip of a bug. They can see them.</p>` },
  { el: '#nightBtn', flat: { el: '.sb[data-go=night]' }, t: 'Night shift 🌙', b: `<p>Going to bed? Start a <b>night shift</b>: the team keeps working the board, the Director queues small safe jobs, and it stops at your time, money and task limits. You get a morning report.</p><p>Anything only you can do shows up as <b>“need you”</b> at the top.</p>` },
  { el: '#exploreBtn', flat: { el: '.sb[data-go=view3d]', t: 'There is a 3D office too', b: '<p>Open the <b>3D office</b> to walk around as your own character and visit the helpers on their floors. <b>☰ More › 2D view</b> brings you back here.</p>' }, t: 'Walk through the office 🚪', b: `<p>Press <b>Enter office</b> to walk in as your own character. Use <kbd>WASD</kbd> or the arrow keys (a joystick on a phone), <kbd>Shift</kbd> to run, drag to look around.</p><p>Walk up to a desk, the elevator or a board and press <kbd>E</kbd>. <b>Find helper</b> takes you straight to anyone.</p>` },
  { el: '#online', t: 'Build with friends', b: `<p>Share your village link (see <b>Setup</b>) and teammates join the same studio. Their bubbles show up here and you'll see them walking around. Everything shows who did it.</p>` },
  { el: '.nb[data-panel=setup]', flat: { el: '.sb[data-go=setup]' }, t: 'Connect Roblox Studio (one time)', b: `<p>For the helpers to build in your game, Studio has to be connected. <b>Setup</b> shows a checklist with a ✅ or ⚠️ for each part.</p><div class="glossary"><div><b>Roblox Studio</b>: the free app where Roblox games are made.</div><div><b>MCP</b>: the "plug" that lets the AI press buttons in Studio for you.</div><div><b>Rojo</b>: copies the code the helpers write into Studio.</div></div>` },
  { t: "You're ready! 🎉", b: `<p>Try it now: open the <b>🧭 Planner</b> and type your game idea. Small ideas work best at first.</p><p>Tips:</p><ul><li>Save a copy of your place before big changes.</li><li>Helpers can never publish your game. That's always your call.</li><li>Press <b>❓ Help</b> any time to see this again.</li></ul>` },
];
let tourI = 0;
function startTour() { tourI = 0; closePanel(); closeCard(); $('tour').classList.remove('hidden'); world.stopRotate(); showTour(); }
function endTour() { $('tour').classList.add('hidden'); closeMore(); try { localStorage.setItem('village-tour-v1', 'done'); } catch {} }
function showTour() {
  const flat = world.kind() === '2d', st = { ...TOUR[tourI], ...(flat ? TOUR[tourI].flat : null) };
  const inMore = st.el && document.querySelector(st.el)?.closest('#moreMenu');   // steps about things in ☰ More open it
  $('moreMenu').classList.toggle('hidden', !inMore);
  if (st.open) openCard(st.open); else if (tourI > 0 && !st.el?.startsWith('#card')) closeCard();
  $('tourStep').textContent = `${tourI + 1} / ${TOUR.length}`;
  $('tourTitle').textContent = st.t; $('tourBody').innerHTML = st.b;
  $('tourBack').classList.toggle('hidden', tourI === 0);
  $('tourNext').textContent = tourI === TOUR.length - 1 ? "Let's go" : 'Next';
  requestAnimationFrame(() => {
    const spot = $('tourSpot'), card = $('tourCard');
    const target = st.el && document.querySelector(st.el);
    const cw = card.offsetWidth, ch = card.offsetHeight;
    if (target && target.getClientRects().length && !target.classList.contains('hidden')) {
      const r = target.getBoundingClientRect(), pad = 6;
      Object.assign(spot.style, { left: r.left - pad + 'px', top: r.top - pad + 'px', width: r.width + pad * 2 + 'px', height: r.height + pad * 2 + 'px', opacity: 1 });
      let top = r.bottom + 14, left = Math.min(Math.max(10, r.left + r.width / 2 - cw / 2), innerWidth - cw - 10);
      if (top + ch > innerHeight - 10) top = r.top - ch - 14;
      if (top < 10) { top = Math.max(10, innerHeight / 2 - ch / 2); left = r.right + 14 + cw < innerWidth ? r.right + 14 : Math.max(10, r.left - cw - 14); }
      Object.assign(card.style, { top: top + 'px', left: left + 'px' });
    } else {
      Object.assign(spot.style, { left: innerWidth / 2 + 'px', top: innerHeight / 2 + 'px', width: '0px', height: '0px' });
      Object.assign(card.style, { top: Math.max(10, innerHeight / 2 - ch / 2) + 'px', left: Math.max(10, innerWidth / 2 - cw / 2) + 'px' });
    }
    $('tourNext').focus();
  });
}
$('tourNext').onclick = () => { if (tourI === TOUR.length - 1) { endTour(); openCard('planner'); return; } tourI++; showTour(); };
$('tourBack').onclick = () => { tourI = Math.max(0, tourI - 1); showTour(); };
$('tourSkip').onclick = () => { endTour(); setTimeout(showResume, 300); };
$('helpBtn').onclick = startTour;
// ---- first game guide
const guide = createGuide({ esc, send, toast, demo: () => DEMO, isHost: () => ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname), onTour: () => startTour(), onPlan: () => openPanel('plan', true), openPanel });
$('guideBtn').onclick = () => { closeMore(); if (!DEMO && me.role !== 'editor' && me.role !== undefined) { toast('Only the owner of this app can set it up.'); return; } closePanel(); closeCard(); guide.open(prefs.guide?.done ? '' : prefs.guide?.step); };
$('handoffBtn').onclick = () => {
  if (DEMO) { toast('Demo: on your PC this unzips a Claude Design handoff into the game and the Planner makes a build plan from it', 'plan'); return; }
  $('handoffFile').click();
};
$('handoffFile').onchange = async e => {
  const file = e.target.files[0]; e.target.value = ''; if (!file) return;
  if (file.size > 80 * 1024 * 1024) { toast('Handoff zips can be up to 80 MB'); return; }
  toast('Importing ' + file.name + '…');
  try {
    const r = await fetch('/handoff', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: file.name, data: await readB64(file) }) }).then(r => r.json());
    if (r.error || !r.ok) { toast(r.error || 'Import failed'); return; }
    toast(`📦 Imported ${r.files} files (${r.models} models, ${r.rigs} rig files${r.readme ? ', rules README' : ', no README'}). The Planner is making a plan for you to approve.`, 'plan');
  } catch { toast('Import failed, try again'); }
};
addEventListener('resize', () => { const t = $('tour'); if (t && !t.classList.contains('hidden')) showTour(); });

// ---- join / presence / explore ----
const COLORS = ['#3b82f6', '#ef4444', '#22c55e', '#f59e0b', '#a855f7', '#ec4899', '#14b8a6', '#f97316'];
let users = [];
function loadMe() { try { return JSON.parse(localStorage.getItem('village-me') || 'null'); } catch { return null; } }
function saveMe() { try { localStorage.setItem('village-me', JSON.stringify({ name: me.name, color: me.color })); } catch {} }
function askJoin() {
  return new Promise(res => {
    $('join').classList.remove('hidden');
    let pick = COLORS[Math.random() * COLORS.length | 0];
    $('joinColors').innerHTML = COLORS.map(c => `<button type="button" style="background:${c}" data-c="${c}" aria-label="color ${c}"></button>`).join('');
    const mark = () => $('joinColors').querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.c === pick));
    $('joinColors').querySelectorAll('button').forEach(b => b.onclick = () => { pick = b.dataset.c; mark(); }); mark();
    setTimeout(() => $('joinName').focus(), 50);
    $('joinCard').onsubmit = e => { e.preventDefault(); const n = $('joinName').value.trim().slice(0, 20); if (!n) return;
      me.name = n; me.color = pick; saveMe(); $('join').classList.add('hidden'); res(); };
  });
}
function renderOnline() {
  const list = users.slice(0, 5);
  $('online').innerHTML = list.map(u => `<span class="pp ${u.role === 'viewer' ? 'view' : ''}" style="background:${esc(u.color)}" title="${esc(u.name)}${u.id === me.id ? ' (you)' : ''}${u.role === 'viewer' ? ' · view only' : ''}">${esc(u.name[0]?.toUpperCase() || '?')}</span>`).join('') +
    (users.length > 5 ? `<span class="more">+${users.length - 5}</span>` : '');
  $('online').classList.toggle('hidden', users.length < 2);   // only worth showing when someone else is here
  world.setOthers(others());
}
function others() {   // one marker per person: two tabs or a second PC of the same person don't make a crowd, and your own never show
  const mine = users.find(u => u.id === me.id)?.member, best = new Map();
  for (const u of users) {
    if (u.id === me.id || (mine && u.member === mine)) continue;
    const k = u.member || u.id, old = best.get(k);
    if (!old || (u.pos && !old.pos) || (u.view === '3d' && old.view !== '3d' && !old.pos)) best.set(k, u);
  }
  return [...best.values()];
}
async function setExplore(on, floor, desk) {
  if (on && world.kind() === '2d' && !await world.use('3d')) return;   // walking needs the 3D office
  if (on === world.isExploring()) { if (on && floor) world.ride(floor, desk); return; }
  document.body.classList.toggle('exploring', on);
  $('exploreUI').classList.toggle('hidden', !on);
  $('exploreBtn').classList.toggle('on', on);
  $('exploreBtn').innerHTML = on ? '<span>🏢</span><em>Leave office</em>' : '<span>🚪</span><em>Enter office</em>';
  if (on) { closePanel(); closeCard(); world.startExplore(me.name, parseInt(me.color.slice(1), 16), floor); if (desk) world.ride(floor, desk); document.activeElement?.blur?.(); }
  else { world.stopExplore(); $('talkHint').classList.add('hidden'); send({ type: 'pos', pos: null }); }
  renderLive();
}
$('exploreBtn').onclick = () => setExplore(!world.isExploring());
$('exitExplore').onclick = () => setExplore(false);
$('talkBtn').onclick = () => { const id = world.nearest(); if (id) world.act(id); };
const directory = createDirectory({ esc, agents: () => agents, working: id => stats[id]?.status === 'working', people: () => others().filter(u => u.view === '3d' && u.floor), here: () => world.floor?.() ?? null,
  go: n => setExplore(true, n), visit: (n, id) => setExplore(true, n, id), openCard: id => openCard(id), landing: () => world.landing() });
$('findBtn').onclick = $('dirBtn').onclick = () => directory.open(false);
$('floorChip').onclick = () => directory.open(true);
$('qualityBtn').onclick = () => { const all = ['auto', 'low', 'high'], q = all[(all.indexOf(world.quality()) + 1) % 3]; world.quality(q); $('qualityBtn').querySelector('em').textContent = '3D quality: ' + { auto: 'Auto', low: 'Low', high: 'High' }[q]; };
try { $('qualityBtn').querySelector('em').textContent = '3D quality: ' + ({ low: 'Low', high: 'High' }[localStorage.getItem('village-quality')] || 'Auto'); } catch {}
$('jumpBtn').onpointerdown = e => { e.preventDefault(); world.jump(); };
{
  const pad = $('joy'), knob = $('joyKnob'); let active = null;
  const move = e => {
    const r = pad.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    let dx = e.clientX - cx, dy = e.clientY - cy; const max = r.width / 2 - 10, d = Math.hypot(dx, dy);
    if (d > max) { dx *= max / d; dy *= max / d; }
    knob.style.transform = `translate(${dx}px,${dy}px)`; world.setJoy(dx / max, dy / max);
  };
  pad.onpointerdown = e => { active = e.pointerId; pad.setPointerCapture(e.pointerId); move(e); };
  pad.onpointermove = e => { if (e.pointerId === active) move(e); };
  pad.onpointerup = pad.onpointercancel = () => { active = null; knob.style.transform = ''; world.setJoy(0, 0); };
}
// in explore mode the card closes with Esc and you keep walking

// ---- events from server ----
function handle(m) {
  if (m.type?.startsWith('dash_') && dash.onMessage(m)) return;
  const a = byId(m.agent);
  switch (m.type) {
    case 'welcome': me.id = m.id; me.team = !!m.team; if (m.team && m.name) { me.name = m.name; me.color = m.color; } me.guest = m.team && m.role !== 'owner' ? m.role : ''; me.role = m.team ? (me.guest ? 'viewer' : 'editor') : m.role; applyRole(); team.load(); tellHere(true); return;
    case 'team': team.load(); return;
    case 'meet': { const f = floorAt(m.floor); if (f) askYes(`${m.by} asks you to come`, `Floor ${f.n}, ${f.name}${byId(m.focus) ? `, at the ${byId(m.focus).name}'s desk` : ''}. Your work here stays as it is.`, `Go to floor ${f.n}`, () => setExplore(true, f.n, m.focus)); return; }
    case 'presence': users = m.users; renderOnline(); if (team.state()?.on) team.load(); return;
    case 'usage': usageState = m.usage; renderUsage(); return;
    case 'engines': engines = m.engines; renderEngines(); return;
    case 'night': night = m.night; renderNight(); return;
    case 'interrupted': interrupted = m.interrupted; renderNeeds(); return;
    case 'debate': { const i = debates.findIndex(x => x.id === m.debate.id); if (i >= 0) debates[i] = m.debate; else debates.push(m.debate); renderDebates(); return; }
    case 'previews': previews = m.previews; renderPreviews(); renderNeeds(); return;
    case 'pos': { const u = users.find(x => x.id === m.id); if (u) { u.pos = m.pos; world.setOthers(others()); } return; }
    case 'undo_job': document.querySelectorAll(`button.undojob[data-undo="${CSS.escape(m.run)}"]`).forEach(b => { b.disabled = m.ok; b.textContent = m.ok ? '↩️ Undone' : '↩️ Undo'; }); return;
    case 'note': toast(m.text, 'plan'); addFeed(m.agent || '', 'arc', m.text); return;
    default: if (m.type?.startsWith('kb_') && kbMessage(m)) return; break;
    case 'chat_accepted': confirmChat(m.agent, m.message_id); return;
    case 'chat_rejected': {
      const attempt = draftFor(m.agent).attempt;
      if (attempt?.id === m.message_id) attempt.waiting = false;
      toast(m.text, 'err'); return;
    }
    case 'user_chat': if (m.sender ? m.sender !== me.id : m.by !== me.name) { (history[m.agent] ||= []).push({ role: 'me', text: m.text, by: m.by }); if (selected === m.agent) renderCard(); addFeed(m.agent, 'txt', `${m.by} → ${byId(m.agent)?.name}: ${m.text}`); } return;
    case 'exam': examState = m; renderExam(); return;
    case 'run_rated': for (const e of history[m.agent] || []) if (e.role === 'rate' && e.run === m.run) e.rated = m.value;
      if (selected === m.agent) renderCard(); return;
    case 'stats': { const ended = s => Object.values(s).reduce((n, x) => n + x.tasks + x.errors, 0), was = ended(stats);
      stats = m.stats; renderHud(); renderLive(); if (ended(stats) !== was) overview.changed(); return; }
    case 'creations': creations = m.creations || []; renderCreate(); return;
    case 'events': events = m.events || []; renderEvents(); return;
    case 'game_switched': toast('🎮 Switched game', 'plan'); setTimeout(() => location.reload(), 400); return;
    case 'game_error': toast(m.text, 'blk'); return;
    case 'quick': quickState = m.quick; renderQuick(); renderLive(); return;
    case 'library_own': lib.own = m.items || []; renderLibrary(); return;
    case 'library_results': if (m.query !== lib.query) return; lib.loading = false; lib.searched = true; lib.results = m.items || []; lib.error = m.error || ''; renderLibrary(); return;
    case 'library_changed': send({ type: 'library_list' }); return;
    case 'board': board = m.board; overview.changed(); renderBoard(); if (panel === 'plan') renderPlan(); return;
    case 'plan': {
      const was = plan?.status; plan = m.plan; renderPlan();
      if (plan?.status === 'pending' && was !== 'pending') { toast('🧭 New plan ready for your review', 'plan'); if (!world.isExploring()) openPanel('plan', true); }
      if (plan?.status === 'done' && was !== 'done') toast('✅ Plan finished!', 'plan');
      return;
    }
    case 'assets': assets = m.assets; renderAssets(); return;
    case 'prefs': prefs = m.prefs || prefs; renderAssets(); renderAutopilot(); return;
    case 'questions': questions = m.questions || []; renderQuestions(); return;
    case 'setup': setup = m.setup || setup; if (panel === 'setup') renderSetup(); renderVerify(); return;
    case 'guide': guide.got(m); return;
    case 'guide_msg': guide.said(m); return;
    case 'setup_checks': checks = m.items || []; renderChecks(); return;
    case 'studio_gate': studioGate = m.gate || studioGate; renderGate(); return;
    case 'asset_req': toast(`🎨 ${a?.name} needs a ${m.text}. See Assets.`, 'plan'); addFeed(m.agent, 'arc', `requested asset: ${m.text}`); return;
    case 'image': (history[m.agent] ||= []).push({ role: 'image', text: m.url }); addFeed(m.agent, 'tool', '📸 screenshot');
      feed[feed.length - 1].img = m.url; break;
    case 'update': updateState = m.update || {}; renderUpdate(); return;
    case 'verify_start': verifyState = { items: [], running: true, t: verifyState.t }; renderVerify(); return;
    case 'verify_item': verifyState.items.push(m.item); renderVerify(); return;
    case 'verify_done': verifyState = m.verify; renderVerify(); {
      const bad = verifyState.items.filter(i => i.status === 'fail' || i.status === 'partial' ).length;
      if (bad) toast(`🔌 ${bad} check${bad > 1 ? 's need' : ' needs'} a look: open Setup`, 'blk'); } return;
    case 'checks': $('checksOut').classList.remove('hidden'); $('checksOut').textContent = m.text; return;
    case 'arc': {
      addArc(m.from, m.to, m.from === 'director' || m.from === 'planner' ? 0x7dfcff : 0xffe066);
      const fa = byId(m.from), ta = byId(m.to);
      const line = `${fa?.emoji} ${fa?.name} → ${ta?.emoji} ${ta?.name}: ${m.text}`;
      ticker(line); addFeed(m.from, 'arc', `→ ${ta?.name}: ${m.text}`);
      (history[m.to] ||= []).push({ role: 'from', who: m.from, text: m.text });
      say(m.from, m.text);
      break;
    }
    case 'text': (history[m.agent] ||= []).push({ role: 'bot', text: m.text }); say(m.agent, m.text); world.setResult(m.agent, m.text);
      ticker(`${a?.emoji} ${a?.name}: ${m.text.replace(/\s+/g, ' ')}`); addFeed(m.agent, 'txt', m.text.replace(/\s+/g, ' ').slice(0, 220)); break;
    case 'tool': (history[m.agent] ||= []).push({ role: 'tool', text: `${m.name} ${m.input}` }); ticker(`${a?.emoji} ${a?.name} 🔧 ${m.name}`); addFeed(m.agent, 'tool', `🔧 ${m.name}`); break;
    case 'blocked': toast(`🚧 ${a?.name} tried to work outside its lane (blocked)`, 'blk'); addFeed(m.agent, 'blk', `blocked: ${m.text}`); break;
    case 'error': (history[m.agent] ||= []).push({ role: 'error', text: m.text }); toast(`${a?.emoji} ${a?.name}: ${m.text.slice(0, 90)}`, 'err'); addFeed(m.agent, 'err', m.text); break;
  }
  if (selected === m.agent || m.type === 'arc') renderCard();
}
function askYes(title, text, yes, then) {
  const back = document.activeElement, m = $('yesModal');
  $('yesTitle').textContent = title; $('yesText').textContent = text; $('yesYes').textContent = yes;
  const close = () => { m.classList.add('hidden'); removeEventListener('keydown', key, true); back?.focus?.(); };
  const key = e => {
    if (e.key === 'Escape') { e.stopImmediatePropagation(); close(); }
    if (e.key === 'Tab') { e.preventDefault(); (document.activeElement === $('yesNo') ? $('yesYes') : $('yesNo')).focus(); }
  };
  addEventListener('keydown', key, true);
  $('yesNo').onclick = close; m.onclick = e => { if (e.target === m) close(); };
  $('yesYes').onclick = () => { close(); then(); };
  m.classList.remove('hidden'); $('yesNo').focus();
}
document.addEventListener('click', e => {   // ↩️ Undo on a job card (chat or task list)
  const b = e.target.closest('button.undojob'); if (!b) return;
  e.stopPropagation();
  askYes('Undo this job?', 'Only the files this job changed go back to how they were. Work done after it stays. If someone changed the same files again, nothing is touched. Parts built in the open Studio place stay until you reopen the place file.', 'Undo job', () => {
    b.disabled = true; b.textContent = 'Undoing…';
    send({ type: 'undo_job', run: b.dataset.undo });
  });
}, true);
document.addEventListener('click', e => {   // 👍/👎 under a finished job
  const b = e.target.closest('.m.rate button'); if (!b || b.classList.contains('undojob')) return;
  const row = b.closest('.m.rate'), run = row.dataset.run;
  if (b.dataset.rate === '1') { send({ type: 'rate_run', run, value: 1 }); row.innerHTML = '<span>👍 thanks!</span>'; return; }
  if (b.dataset.rate === '-1') {
    row.innerHTML = '<input class="ratewhy" maxlength="300" placeholder="What was wrong? (optional)"><button data-send="1">Send 👎</button>';
    row.querySelector('input').focus(); return;
  }
  if (b.dataset.send) { send({ type: 'rate_run', run, value: -1, note: row.querySelector('input').value.trim() }); row.innerHTML = '<span>👎 noted</span>'; }
});
function confirmChat(aid, id) {
  const draft = draftFor(aid), attempt = draft.attempt;
  if (!attempt || attempt.id !== id) return;
  if (aid === selected) rememberDraft();
  const entries = history[aid] ||= [];
  for (const f of attempt.files) entries.push({role:'attach', text:f.url});
  entries.push({role:'me', text:attempt.text, message_id:id});
  if (draft.text === attempt.original) draft.text = '';
  draft.files = draft.files.filter(f => !attempt.files.includes(f));
  draft.attempt = null;
  if (selected === aid) {
    $('cInput').value = draft.text;
    renderAttach();
    document.querySelector('[data-tab=messages]').click();
  }
}
const dash = createDashboard({ $, esc, send: o => send(o), toast, demo: DEMO,
  upload: async file => { const list = []; await uploadInto(list, [file], () => {}, 1); return forUpload(list)[0]; } });
$('dashBtn').onclick = () => (dash.isOpen() ? dash.close() : dash.open());

// ---- 2D view: side menu + overview. The 3D view reaches the overview and the switch through ☰ More
const overview = createOverview($('overview'), { esc,
  load: async () => {
    if (!DEMO) { const r = await fetch('/activity'); if (!r.ok) throw Error('activity ' + r.status); return r.json(); }
    // demo: this session's pretend jobs, nothing invented for earlier days
    const days = [...Array(14)].map((_, i) => { const d = new Date(); d.setDate(d.getDate() - 13 + i); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, '0')).join('-'); });
    const none = { jobs: 0, failed: 0, cost: 0, tokens: 0, split: { input: 0, cache_write: 0, cache_read: 0, output: 0 } }, all = Object.values(stats), sum = k => all.reduce((n, s) => n + s[k], 0);
    return { days, today: { ...none, jobs: sum('tasks'), failed: sum('errors'), cost: sum('cost') }, yesterday: none,
      heat: Object.fromEntries(agents.map(a => [a.id, days.map((_, i) => i === 13 ? stats[a.id].tasks : 0)])) };
  },
  state: () => ({ board, plan, events, agents, project: $('projName').textContent }),
  go: id => openPanel(id, true) });
const team = createTeam($('teamBox'), { esc, toast, askYes, agents: () => agents, demo: () => DEMO, me, myFloor: () => world.floor?.() ?? null, onVisit: n => { closePanel(); setExplore(true, n); },
  onMeet: to => { if (send({ type: 'meet', to, floor: world.floor(), focus: world.nearest()?.startsWith('@') ? null : world.nearest() })) toast('Asked. They decide if they come.', 'plan'); },
  onChange: st => { const n = team.waiting(); $('teamBadge').textContent = n; $('teamBadge').classList.toggle('hidden', !n); tellHere(); } });
$('online').onclick = () => openPanel('team', true);
const side = createSidebar($('side'), { onGo: (id, press) => {
  if (id !== 'research' && dash.isOpen()) dash.close();
  if (id === 'home') { overview.close(); closePanel(); closeCard(); }
  else if (id === 'overview') { closePanel(); closeCard(); overview.open(); }
  else if (id === 'view3d') { overview.close(); world.use('3d'); }
  else { if (id === 'research') { closePanel(); closeCard(); } press(); }
  markNav();
} });
function markNav() { side.active(dash.isOpen() ? 'research' : panel || (overview.isOpen() ? 'overview' : 'home')); }
function viewChanged() { tellHere(); applyTheme(true); if (world.kind() === '3d') overview.close(); renderLive(); markNav(); }
$('view2dBtn').onclick = () => { if (world.isExploring()) setExplore(false); world.use('2d'); };
$('overBtn').onclick = () => (overview.isOpen() ? overview.close() : overview.open());
$('overClose').onclick = () => { overview.close(); markNav(); };
new MutationObserver(() => {   // something hides the village: stop drawing it
  const c = document.body.classList;
  world.cover(c.contains('in-dash') || c.contains('in-over') || (innerWidth < 700 && c.contains('overlay-open')));
  markNav();
}).observe(document.body, { attributes: true, attributeFilter: ['class'] });
function send(obj) {
  if (!ws || (ws.readyState !== undefined && ws.readyState !== WebSocket.OPEN)) return false;
  try { ws.send(JSON.stringify(obj)); return true; }
  catch { return false; }
}
function applyRole() {
  const view = me.role === 'viewer';
  document.body.classList.toggle('viewer', view);
  const asks = me.guest === 'editor';
  document.body.classList.toggle('guest', !!me.guest); document.body.classList.toggle('asks', asks);
  $('cInput').disabled = view && !asks; $('cInput').placeholder = asks ? 'Ask this helper for work. The owner decides if it runs.' : view ? 'View only. Ask the owner if you want to give commands.' : 'Type a message…';
}
// ---- live connection: numbered messages. After a break the server sends what we missed, or says "load everything again"
let heardUpTo = { seq: 0, epoch: '' }, sync = 'connecting', tries = 0, heard = 0, retryT = 0, syncing = null;
const SYNC = { connecting: 'Connecting…', syncing: 'Catching up…', synced: 'Synced', reconnecting: 'Reconnecting…', offline: 'Offline', attention: 'Needs attention' };
function setSync(st) {
  if (st === sync) return;
  const was = sync; sync = st;
  document.body.classList.toggle('offline', ['reconnecting', 'offline', 'attention'].includes(st));
  $('syncBar').classList.toggle('hidden', !['reconnecting', 'offline', 'attention'].includes(st));
  $('syncText').textContent = st === 'attention' ? 'This page couldn\'t load the newest state.' : st === 'offline' ? 'Offline. Your text stays here. Trying again by itself.' : 'Connection lost. Reconnecting…';
  if (st === 'synced' && ['reconnecting', 'offline', 'attention', 'syncing'].includes(was)) team.reconnected();
  team.sync(st, SYNC[st]);
}
$('syncTry').onclick = () => { tries = 0; if (sync === 'attention') return resync(); clearTimeout(retryT); connect(); };
async function resync() {   // the whole state again, without reloading the page: open panels, drafts and the view stay
  if (syncing) return syncing;
  setSync('syncing');
  syncing = (async () => {
    try {
      const res = await fetch('/state');
      if (res.status === 401) { location.href = '/'; return; }
      if (!res.ok) throw Error('state ' + res.status);
      const d = await res.json();
      if (d.epoch !== heardUpTo.epoch || d.seq >= heardUpTo.seq) { applyState(d); heardUpTo = { seq: d.seq, epoch: d.epoch }; }
      renderAll(); setSync('synced');
    } catch (e) { console.warn(e); if (ws?.readyState === WebSocket.OPEN) setSync('attention'); }
    finally { syncing = null; }
  })();
  return syncing;
}
function connect() {
  if (DEMO) { ws = demoSocket(handle, me); demoKbVisits(); setSync('synced'); return; }
  if (ws && [WebSocket.OPEN, WebSocket.CONNECTING].includes(ws.readyState)) return;
  const sock = ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws?epoch=${encodeURIComponent(heardUpTo.epoch)}&after=${heardUpTo.seq}`);
  sock.onopen = () => { heard = Date.now(); send({ type: 'hello', name: me.name, color: me.color }); tellHere(true); };
  sock.onmessage = e => {
    if (sock !== ws) return;
    heard = Date.now();
    const m = JSON.parse(e.data);
    if (m.type === 'welcome') { tries = 0; if (!syncing) setSync('synced'); }
    if (m.type === 'resync') { resync(); return; }
    if (m.seq && m.type !== 'welcome' && m.type !== 'pong') { if (m.seq <= heardUpTo.seq && heardUpTo.epoch) return; heardUpTo.seq = m.seq; }   // already have it
    if (m.type === 'pong') return;
    handle(m);
  };
  sock.onclose = ev => {
    if (sock !== ws) return;
    for (const draft of drafts.values()) {
      if (draft.attempt?.waiting) {
        draft.attempt.waiting = false;
        toast('Delivery unconfirmed. Your draft is here to retry.', 'blk');
      }
    }
    if (ev.code === 4401 || ev.code === 4403) { location.href = '/'; return; }
    users = users.filter(u => u.id === me.id); renderOnline();   // nobody else is "here" while we can't see them
    setSync(tries > 3 ? 'offline' : 'reconnecting');
    clearTimeout(retryT); retryT = setTimeout(connect, Math.min(15000, 800 * 2 ** tries++) * (0.7 + Math.random() * 0.6));
  };
}
setInterval(() => {   // a sleeping laptop or a dead tunnel often doesn't close the connection: ask, and give up after 45 s of silence
  if (DEMO || !ws || ws.readyState !== WebSocket.OPEN || document.hidden) return;
  if (Date.now() - heard > 45000) { const dead = ws; dead.onclose?.({ code: 1006 }); dead.onclose = null; try { dead.close(); } catch {} return; }
  if (Date.now() - heard > 15000) send({ type: 'ping' });
}, 5000);
document.addEventListener('visibilitychange', () => { if (!document.hidden && !DEMO && ws) { if (ws.readyState > 1) { tries = 0; clearTimeout(retryT); connect(); } else { heard = Date.now() - 30000; send({ type: 'ping' }); } } });
addEventListener('online', () => { if (ws?.readyState > 1) { tries = 0; clearTimeout(retryT); connect(); } });

// what I'm looking at, for the others (Team has a switch for it)
let hereWas = '';
function tellHere(force) {
  if (DEMO || !me.team) return;
  const on = team.shareFocus(), now = { type: 'here', view: world.kind(), floor: on ? world.floor?.() ?? null : null, focus: on ? selected : null }, key = JSON.stringify(now);
  if (!force && key === hereWas) return;
  if (send(now)) hereWas = key;
}

// The header can wrap as names and status labels change.
new ResizeObserver(() => {
  document.documentElement.style.setProperty('--header-bottom', Math.ceil($('top').getBoundingClientRect().bottom) + 'px');
}).observe($('top'));

const roleTabs = {planner:'Roadmap',artist:'Style',critic:'Reviews',director:'Decisions',modeler:'Models',scripter:'Systems',ui:'Screens',vfx:'Effects',bugtester:'Bugs',playtester:'Playtests',scout:'Research',gamepass:'Store',sound:'Sounds',cinematic:'Shots',economy:'Economy chart',security:'Security',librarian:'Library'};
const extraTabs = ['work','score','rules','gallery','role'];
let deskVersion = 0;
async function requestData(path, data) {
  const response = await fetch(path, data === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Request failed');
  return result;
}
function action(button, fn) {
  button.onclick = async () => {
    button.disabled = true;
    try { await fn(); } catch (error) { toast(error.message, 'err'); }
    finally { button.disabled = false; }
  };
}
function undoButton(phase) {
  if (DEMO || me.role === 'viewer' || !plan?.checkpoints?.[phase] || ['running','stopping','interrupted'].includes(plan.status)) return '';
  return `<button class="ghost sm" data-undo="${Number(phase)}">Undo to start of phase ${Number(phase)}</button>`;
}
function bindUndo(container) {
  container.querySelectorAll('[data-undo]').forEach(button => action(button, async () => {
    await requestData('/plan/undo', {plan:plan.id, phase:Number(button.dataset.undo)});
    toast('Phase restored. Your previous files are saved.', 'plan');
    if (selected && tab === 'work') loadDesk();
  }));
}
async function loadDesk() {
  if (!extraTabs.includes(tab) || !selected) return;
  const token = ++deskVersion, aid = selected, type = tab;
  const pane = document.querySelector(`[data-pane="${type}"]`);
  pane.textContent = 'Loading…';
  try {
    const desk = DEMO ? {rule:'', diff:'', role:{docs:[],prices:{}},budget:{}} : await requestData('/helper/' + aid + '/desk');
    if (selected !== aid || tab !== type || token !== deskVersion) return;
    const tasks = board.filter(b => b.owner === aid);
    const taskList = tasks.map(b => `<p><b>${esc(b.status)}</b> · ${esc(b.title)}</p>`).join('');
    if (type === 'work') {
      pane.innerHTML = `<h4>Assigned work</h4>${taskList || 'No assigned tasks.'}<h4>Source changes in this helper’s lane</h4><pre>${esc(desk.diff || 'No changes against the current phase save.')}</pre>${undoButton(desk.phase)}`;
      bindUndo(pane);
    } else if (type === 'score') {
      const s = stats[aid];
      pane.innerHTML = `<h4>Performance · ${esc(s.perf)}/100</h4><p>${esc(s.tasks)} completed · ${esc(s.errors)} errors · ${esc(s.blocked)} blocked actions</p><p>Reported cost · $${Number(s.cost).toFixed(2)}</p><p>Daily ledger · $${Number(desk.budget.spent || 0).toFixed(2)} spent${desk.budget.limit ? ' of $'+esc(desk.budget.limit) : ''}</p>`;
    } else if (type === 'rules') {
      pane.innerHTML = '<label>Extra instructions<textarea maxlength="4000" rows="6"></textarea></label><button class="gold sm">Save rules</button>';
      const input = pane.querySelector('textarea'), button = pane.querySelector('button');
      input.value = desk.rule; input.disabled = button.disabled = DEMO || me.role === 'viewer';
      action(button, async () => {await requestData('/helper/'+aid+'/rules',{rule:input.value}); toast('Rules saved for future jobs.', 'plan');});
    } else if (type === 'gallery') {
      const shots = (history[aid] || []).filter(h => h.role === 'image');
      pane.innerHTML = shots.map(h => `<div class="shot"><img src="${esc(h.text)}" alt="Helper screenshot"></div>`).join('') +
        previews.filter(p => p.author === aid).map(p => `<p><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a> · ${esc(p.status)}</p>`).join('') || 'No screenshots or previews yet.';
    } else {
      const prices = Object.entries(desk.role.prices), max = Math.max(1,...prices.map(p => p[1]));
      const chart = prices.map(([name,price]) => `<p>${esc(name)} · ${esc(price)} coins <meter min="0" max="${max}" value="${price}"></meter></p>`).join('');
      const docs = desk.role.docs.map(d => `<details><summary>${esc(d.name)}</summary><pre>${esc(d.text)}</pre></details>`).join('');
      const phases = aid === 'planner' && plan ? plan.tasks.map(t => `<p>Phase ${esc(t.phase)} · ${esc(t.task)}</p>`).join('') : '';
      const artifacts = previews.filter(p => p.author === aid).map(p => `<p><a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a></p>`).join('');
      pane.innerHTML = chart + phases + docs + artifacts + taskList || 'No entries yet.';
    }
  } catch(error) { if (selected === aid && token === deskVersion) pane.textContent = error.message; }
}
async function loadParts() {
  if (DEMO) return;
  try {
    const d = await requestData('/roadmap');
    $('partList').innerHTML = d.parts.map(p => `<p>${esc(p)} <button class="ghost sm editorControl" data-reuse="${esc(p)}">Copy to workspace</button></p>`).join('') || 'No approved parts saved yet.';
    $('partList').querySelectorAll('[data-reuse]').forEach(b => action(b, async () => {
      const r = await requestData('/parts/reuse',{part:b.dataset.reuse}); toast('Copied to '+r.path, 'plan');
    }));
  } catch(error) { $('partList').textContent = error.message; }
}
const genreLights = {Simulator:'Daylight', Tycoon:'Daylight', Obby:'Sunset','Tower defense':'Moonlight',Horror:'Moonlight'};
$('genreSelect').onchange = () => $('lightingSelect').value = genreLights[$('genreSelect').value];
action($('makeTemplate'),async () => {
  await requestData('/plan/template',{genre:$('genreSelect').value,lighting:$('lightingSelect').value});
  toast('Genre plan ready for approval.', 'plan');
});
async function sendReference(rea) {
  if (DEMO) { toast(rea ? 'Demo: on your PC the Scout gathers evidence and the Planner writes GAME.md + a rebuild plan' : 'Demo: on your PC the Scout analyzes it', 'plan'); return; }
  const images = [];
  for (const file of [...$('refImages').files].slice(0,4)) {
    if (file.size > 80 * 1024 * 1024) throw Error('Maximum 80 MB per image');
    const result = await requestData('/upload',{name:file.name,data:await readB64(file)});
    images.push(result.path);
  }
  await requestData('/plan/reference',{link:$('refLink').value,images,rea});
  toast(rea ? '🔍 Scout is gathering evidence, then the Planner writes GAME.md and a rebuild plan.' : 'Scout is preparing a breakdown for Planner.', 'plan');
}
action($('studyReference'), () => sendReference(false));
action($('reaReference'), () => sendReference(true));

// ---- boot ----
function cantReach() {
  $('offline').classList.remove('hidden');
  $('offTry').onclick = () => location.reload();
  let wait = 5; const t = setInterval(async () => {   // comes back by itself when the host PC is on again
    if (--wait) return; wait = 5;
    try { if ((await fetch('/state')).ok) { clearInterval(t); location.reload(); } } catch {}
  }, 1000);
}
function applyState(d) {   // a full picture from the server. The page around it (panels, drafts, view) stays as it is
  if (!agents.length) agents = d.agents;
  stats = d.stats; history = d.history; mission = d.mission;
  board = d.board || []; plan = d.plan || null; setup = d.setup || {}; assets = d.assets || []; engines = d.engines || {}; previews = d.previews || []; debates = d.debates || []; night = d.night || { on: false }; interrupted = d.interrupted || interrupted;
  games = d.games || games; creations = d.creations || creations; events = d.events || events;
  verifyState = d.verify || verifyState; updateState = d.update || updateState; prefs = d.prefs || prefs; questions = d.questions || [];
  studioGate = d.studio_gate || studioGate; quickState = d.quick || quickState; usageState = d.usage || usageState;
  if (d.users) { users = d.users; }
  $('projName').textContent = d.project; $('mText').textContent = mission.text;
}
let built = false;
function renderAll() {
  renderGames(); renderCreate(); renderEvents(); renderVerify(); renderUpdate(); renderAutopilot(); renderQuestions(); renderGate(); renderQuick(); renderLive(); renderUsage();
  if (!built) return;      // the rest needs the helpers on screen first
  renderNight(); renderHud(); renderBoard(); renderPlan(); renderAssets(); renderDebates(); renderOnline(); if (selected) renderCard();
}
async function boot() {
  let d, sk = {};
  try {
    if (window.FORCE_DEMO || new URLSearchParams(location.search).has('demo')) throw 'demo';
    const r = await fetch('/state');
    if (r.status === 401) { location.href = '/login'; return; }
    if (!r.ok) throw Error('state ' + r.status);
    d = await r.json();
    if (d.guest) { me.role = 'viewer'; me.guest = 'viewer'; document.body.classList.add('viewer', 'guest'); }
    else sk = await fetch('/skills').then(r => r.json());
  } catch (e) {
    if (e !== 'demo') { console.error(e); return cantReach(); }   // a real village that doesn't answer must never look like the demo
    DEMO = true; d = demoState(); sk = demoSkills();
    $('demo').classList.remove('hidden');
  }
  document.body.classList.toggle('demo-mode', DEMO);
  skillLib = sk; applyState(d); heardUpTo = { seq: d.seq || 0, epoch: d.epoch || '' };
  $('studioLine').textContent = DEMO ? '🎬 Demo village' : '🟠 Studio not connected';
  renderAll();
  const saved = loadMe(); if (d.guest) Object.assign(me, { name: 'Guest' }); else if (saved?.name) Object.assign(me, saved); else if (!DEMO) await askJoin(); else Object.assign(me, { name: 'You', color: '#3b82f6' });
  await world.init();
  world.build(agents);
  for (const a of agents) { const l = (history[a.id] || []).findLast(h => h.role === 'bot'); if (l) world.setResult(a.id, l.text); }
  built = true; buildDock(); setupDebateForm(); renderNight(); renderHud(); renderBoard(); renderPlan(); renderSetup(); renderAssets(); connect();
  if (!d.guest) setTimeout(askChecks, 2500);
  applyTheme(true);
  let seen = false; try { seen = localStorage.getItem('village-tour-v1') === 'done'; } catch {}
  if (d.guest) setTimeout(() => openPanel('team', true), 600);
  else if (prefs.guide?.open && !DEMO) setTimeout(() => guide.open(prefs.guide.step), 700);      // carries on after a restart or a game switch
  else if (!seen && !prefs.guide && !new URLSearchParams(location.search).has('notour')) setTimeout(() => (DEMO ? startTour() : guide.open()), 900);
  else setTimeout(showResume, 700);
}
// ---- Create studio ----
let creations = [], events = [], createKind = 'assets', createFiles = [], changeFiles = [], promo = { style: 'hype', format: 'vertical', length: '30' }, changing = null;
const CREATE_INFO = {
  assets: ['🧱 3D models for your game', 'a stud oak tree in autumn colours: a chunky trunk and a big round crown', 'Modeler'],
  vfx: ["✨ Effects for your game's abilities", 'a black hole aura: a dark swirling ring with orange sparks around the player', 'VFX & Animation'],
  thumbnails: ['🖼️ Thumbnails and icons for your game page', 'a kid surfing a giant tsunami, shocked face, bright blue water, coins flying', 'Asset Artist'],
  promos: ['🎬 TikTok / Shorts promos of your game', 'show off the rarest turkeys and the lava zone', 'Cinematic Builder'] };
const PROMO_STYLES = [['hype', 'Hype rush', 'One hype line over a rush through the best-looking places, every cut on the beat'],
  ['flythrough', 'Fly-through', 'One unbroken camera flight across the whole map, no cuts'], ['rarity', 'Rarity ladder', 'Hook with the rarities, climbing on the beat, ending on a question'],
  ['howto', 'How to get it', '"How to get X in my game": numbered steps, suspense, the reveal'], ['explainer', 'Game explainer', 'A narrator sells the game in 15-40 seconds'],
  ['story', 'Story', 'A narrated story in your game\'s world with a twist']];
const KIND_CHIP = { assets: '🧱 Asset', vfx: '✨ VFX', thumbnails: '🖼️ Thumbnail', promos: '🎬 Promo' };
function renderCreateTray() {
  $('createAtt').classList.toggle('hidden', !createFiles.length);
  $('createAtt').innerHTML = trayHtml(createFiles); bindTray($('createAtt'), createFiles, renderCreateTray);
}
function renderChangeTray() {
  const el = $('createList').querySelector('.cchange .atray'); if (!el) return;
  el.classList.toggle('hidden', !changeFiles.length);
  el.innerHTML = trayHtml(changeFiles); bindTray(el, changeFiles, renderChangeTray);
}
function renderCreate() {
  const making = creations.filter(c => c.status === 'making' || c.status === 'approve').length;
  $('createBadge').textContent = making; $('createBadge').classList.toggle('hidden', !making); renderNeeds();
  if (panel !== 'create') return;
  const info = CREATE_INFO[createKind];
  document.querySelectorAll('#createKind button').forEach(b => b.classList.toggle('on', b.dataset.k === createKind));
  $('createHint').innerHTML = createKind === 'assets'
    ? `${info[0]}. <b>Spec method:</b> ChatGPT makes a hero shot, a turnaround and an exploded diagram, <b>you approve them</b>, then they become a numeric spec and the Modeler builds and renders it.`
    : `${info[0]}. The <b>${info[2]}</b> makes it in Studio and shows you screenshots.${createKind === 'promos' ? ' You record the final clip on your PC while their camera path plays.' : ''}`;
  $('createPrompt').placeholder = 'Describe it, e.g. ' + info[1];
  $('promoOpts').classList.toggle('hidden', createKind !== 'promos');
  $('thumbWords').classList.toggle('hidden', createKind !== 'thumbnails');
  $('promoStyles').innerHTML = PROMO_STYLES.map(([k, n, d]) => `<button type="button" class="pstyle ${promo.style === k ? 'on' : ''}" data-v="${k}"><b>${n}</b><small>${esc(d)}</small></button>`).join('');
  $('promoStyles').querySelectorAll('.pstyle').forEach(b => b.onclick = () => { promo.style = b.dataset.v; renderCreate(); });
  document.querySelectorAll('#promoFormat button').forEach(b => b.classList.toggle('on', b.dataset.v === promo.format));
  document.querySelectorAll('#promoLength button').forEach(b => b.classList.toggle('on', b.dataset.v === promo.length));
  renderCreateTray();
  const ed = me.role !== 'viewer';
  const list = [...creations].reverse();
  $('createList').innerHTML = list.map(c => {
    const spec = c.flow === 'spec';
    const making = spec ? { refs: '🎨 Asset Artist is drawing the references', spec: '📐 Writing the spec from your approved references', model: '🧱 Modeler is building and rendering it' }[c.stage] : `🔨 ${esc(byId(c.helper)?.name || c.helper)} is making it`;
    const st = { making, approve: '👀 Approve the references', ready: spec ? '✅ Compare the build with the references' : '✅ Ready to review', failed: "⛔ Didn't work", added: '📦 Going into the game' }[c.status] || c.status;
    const imgs = c.outputs.filter(o => o.kind === 'image'), files = c.outputs.filter(o => o.kind !== 'image');
    const latest = Math.max(1, ...c.outputs.map(o => o.v || 1));
    return `<div class="ccard ${esc(c.status)}" data-id="${esc(c.id)}"><div class="crhead"><span class="kchip">${KIND_CHIP[c.kind]}</span>${c.version > 1 ? `<span class="vchip">v${c.version}</span>` : ''}<span class="cst">${st}</span></div>
      <p>${esc(c.prompt)}</p>
      ${spec ? specHtml(c, ed) : ''}
      ${(c.refs || []).length ? `<div class="crefs" title="References you attached">📎 ${c.refs.map(r => r.kind === 'video' ? '<span class="rvid">🎬</span>' : `<img src="${esc(r.url)}" alt="" loading="lazy">`).join('')}</div>` : ''}
      ${spec && imgs.length ? '<div class="small dim slabel">🧱 The build (renders)</div>' : ''}
      ${imgs.length ? `<div class="cshots">${imgs.slice(-6).map(o => `<button type="button" class="shot ${o.v === latest ? '' : 'old'}"><img src="${esc(o.url)}" alt="result" loading="lazy"></button>`).join('')}</div>`
        : c.status === 'making' ? '<div class="cwait"><span class="vspin">⏳</span> Screenshots show up here as they come in</div>' : ''}
      ${files.length ? `<div class="cfiles">${files.map(o => `<a href="${esc(o.url)}" target="_blank" rel="noopener">📄 ${esc(o.name)}</a>`).join('')}</div>` : ''}
      ${changing === c.id ? `<div class="cchange"><textarea rows="2" placeholder="What should change? You can paste a screenshot here too"></textarea>
          <div class="atray hidden"></div>
          <div class="row">${imgs.length ? '<button type="button" class="ghost sm cdraw">🖍️ Draw on it</button>' : ''}<button type="button" class="ghost sm cattach" title="Add pictures or video">📎</button><span class="dim small cdrawn"></span>
          <button type="button" class="ghost sm cno">Cancel</button><button type="button" class="gold sm csend">Send back</button></div></div>`
        : ed && c.status !== 'making' ? `<div class="row cact">${spec && c.status === 'approve' ? '<button type="button" class="gold sm crefok">✅ Approve references</button>' : ''}
          ${spec && c.stage === 'spec' && c.status === 'failed' ? '<button type="button" class="gold sm crefok">↻ Try the spec again</button>' : ''}
          ${c.status !== 'added' && !(spec && c.stage === 'spec') ? `<button type="button" class="ghost sm cchg">✏️ ${spec && c.stage === 'refs' ? 'Change the references' : 'Ask for changes'}</button>` : ''}
          ${c.status === 'ready' ? `<button type="button" class="gold sm cadd">${c.kind === 'thumbnails' ? '⬆️ Use as thumbnail' : c.kind === 'promos' ? '✅ Approve plan' : '＋ Add to game'}</button>` : ''}
          <button type="button" class="ghost sm cdel" title="Remove">🗑️</button></div>` : ''}</div>`;
  }).join('') || '<div class="empty"><b>Nothing made yet</b>Describe something above and press Make it.</div>';
  const find = el => creations.find(c => c.id === el.closest('.ccard').dataset.id);
  $('createList').querySelectorAll('.cchg').forEach(b => b.onclick = () => { changing = find(b).id; changing_markup = ''; changeFiles = []; renderCreate(); $('createList').querySelector('.cchange textarea')?.focus(); });
  $('createList').querySelectorAll('.cno').forEach(b => b.onclick = () => { changing = null; changeFiles = []; renderCreate(); });
  const box = $('createList').querySelector('.cchange');
  if (box) {
    renderChangeTray();
    box.querySelector('.cattach').onclick = () => { pickFiles(files => uploadInto(changeFiles, files, renderChangeTray)); };
    box.querySelector('textarea').addEventListener('paste', e => { const f = pastedFiles(e); if (f.length) { e.preventDefault(); uploadInto(changeFiles, f, renderChangeTray); } });
    dropZone(box, files => uploadInto(changeFiles, files, renderChangeTray));
  }
  $('createList').querySelectorAll('.cdraw').forEach(b => b.onclick = () => { const c = find(b), img = c.outputs.filter(o => o.kind === 'image').pop();
    openMarkup(img.url, up => { changing_markup = up.url; changeFiles.push({ kind: 'image', preview: up.url, url: up.url, path: up.path }); renderChangeTray(); }); });
  $('createList').querySelectorAll('.csend').forEach(b => b.onclick = () => { const c = find(b), text = b.closest('.cchange').querySelector('textarea').value.trim();
    if (changeFiles.some(f => f.busy)) { toast('Still uploading…', 'blk'); return; }
    if (!text && !changing_markup && !changeFiles.length) { b.closest('.cchange').querySelector('textarea').focus(); return; }
    const refsStage = c.flow === 'spec' && c.stage === 'refs';
    send({ type: refsStage ? 'create_refs_redo' : 'create_change', id: c.id, text, markup: changing_markup, files: forUpload(changeFiles) });
    changing = null; changing_markup = ''; changeFiles = []; toast('✏️ Sent back for changes', 'plan'); });
  $('createList').querySelectorAll('.cadd').forEach(b => b.onclick = () => { send({ type: 'create_add', id: find(b).id }); toast('📦 On its way into the game', 'plan'); });
  $('createList').querySelectorAll('.cdel').forEach(b => b.onclick = () => send({ type: 'create_remove', id: find(b).id }));
  $('createList').querySelectorAll('.crefok').forEach(b => b.onclick = () => { send({ type: 'create_refs_ok', id: find(b).id }); toast('✅ Approved. Writing the spec, then the Modeler builds it', 'plan'); });
  $('createList').querySelectorAll('.crefown').forEach(b => b.onclick = () => { const c = find(b), view = b.dataset.view;
    pickFiles(async files => { const list = []; await uploadInto(list, files.slice(0, 1), () => {}, 1);
      const up = forUpload(list); if (!up.length) return;
      send({ type: 'create_ref_set', id: c.id, view, files: up }); toast('🖼️ Using your picture for the ' + view, 'plan'); }); });
}
const SPEC_STEPS = [['refs', 'References'], ['ok', 'You approve'], ['spec', 'Spec'], ['model', 'Model + render']];
function specHtml(c, ed) {
  const at = c.stage === 'refs' ? (c.status === 'approve' ? 1 : 0) : c.stage === 'spec' ? 2 : 3;
  const done = c.status === 'ready' || c.status === 'added';
  const steps = SPEC_STEPS.map(([, n], i) => `<li class="${i < at || done ? 'done' : i === at ? 'now' : ''}">${n}</li>`).join('');
  const refs = c.ref_imgs || {};
  const views = [['hero', 'Hero'], ['turnaround', 'Turnaround'], ['exploded', 'Exploded']];
  const canSwap = ed && c.stage === 'refs' && c.status !== 'making';
  const tiles = Object.keys(refs).length || canSwap ? `<div class="small dim slabel">📐 References${c.approved ? ' (you approved these)' : ''}</div><div class="srefs">${views.map(([k, n]) => `<figure>
      ${refs[k] ? `<a href="${esc(refs[k])}" target="_blank" rel="noopener"><img src="${esc(refs[k])}" alt="${n}" loading="lazy"></a>` : '<div class="snone">not drawn yet</div>'}
      <figcaption>${n}${canSwap ? ` <button type="button" class="linkish crefown" data-view="${k}" title="Use your own picture for this view">use mine</button>` : ''}</figcaption></figure>`).join('')}</div>` : '';
  return `<ol class="ssteps">${steps}</ol>${tiles}`;
}
let changing_markup = '';
// ---- markup: draw on a screenshot to show what you mean ----
let markupCb = null, strokes = [], penColor = '#ef4444', markupImg = null;
function openMarkup(url, cb) {
  markupCb = cb; strokes = [];
  const img = new Image();
  img.onload = () => {
    markupImg = img;
    const cv = $('markupCanvas'), maxW = Math.min(900, innerWidth - 60), maxH = innerHeight - 220, s = Math.min(maxW / img.width, maxH / img.height, 1.5);
    cv.width = Math.round(img.width * s); cv.height = Math.round(img.height * s); drawMarkup();
    $('markupModal').classList.remove('hidden');
  };
  img.onerror = () => toast("Couldn't open that picture", 'blk');
  img.src = url;
}
function drawMarkup() {
  const cv = $('markupCanvas'), g = cv.getContext('2d');
  g.drawImage(markupImg, 0, 0, cv.width, cv.height);
  g.lineCap = g.lineJoin = 'round';
  for (const s of strokes) { g.strokeStyle = s.c; g.lineWidth = Math.max(4, cv.width / 120); g.beginPath(); s.p.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.stroke(); }
}
function markupPoint(e) { const r = $('markupCanvas').getBoundingClientRect(); return [(e.clientX - r.left) * $('markupCanvas').width / r.width, (e.clientY - r.top) * $('markupCanvas').height / r.height]; }
async function saveMarkup() {
  const data = $('markupCanvas').toDataURL('image/png');
  $('markupModal').classList.add('hidden');
  if (DEMO) { markupCb?.({ url: data, path: 'vault/uploads/markup.png' }); return; }
  try {
    const r = await fetch('/upload', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: 'markup.png', data: data.split(',')[1] }) }).then(r => r.json());
    if (r.url) markupCb?.(r); else toast(r.error || 'Upload failed', 'blk');
  } catch { toast('Upload failed', 'blk'); }
}
// ---- live events ----
const until = t => { const s = Math.max(0, t - Date.now() / 1000 | 0), d = s / 86400 | 0, h = s % 86400 / 3600 | 0, m = s % 3600 / 60 | 0; return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`; };
const EV_ICON = { double_coins: '💰', limited_item: '⏳', holiday: '🎃', custom: '✨' };
function renderEvents() {
  if (panel !== 'plan') return;
  const now = Date.now() / 1000, fmtT = t => new Date(t * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
  const ed = me.role !== 'viewer';
  $('eventList').innerHTML = [...events].sort((a, b) => a.start - b.start).map(e => {
    const st = now < e.start ? ['upcoming', `starts in ${until(e.start)}`] : now < e.end ? ['live', `🔴 live · ends in ${until(e.end)}`] : ['ended', 'ended'];
    return `<div class="evrow ${st[0]}" data-id="${esc(e.id)}"><span class="evi">${EV_ICON[e.kind] || '✨'}</span><div><b>${esc(e.name)}</b>
      <small>${fmtT(e.start)} → ${fmtT(e.end)} · ${st[1]}${e.built ? ' · 🔨 helpers on it' : ''}</small>${e.what ? `<small>${esc(e.what)}</small>` : ''}</div>
      ${ed ? `<div class="evact">${e.built ? '' : '<button type="button" class="ghost sm evb">Build it</button>'}<button type="button" class="ghost sm evx" title="Remove">🗑️</button></div>` : ''}</div>`;
  }).join('') || '<p class="dim small">No events yet.</p>';
  $('eventList').querySelectorAll('.evb').forEach(b => b.onclick = () => { send({ type: 'event_build', id: b.closest('.evrow').dataset.id }); toast('📅 The Planner is splitting the work', 'plan'); });
  $('eventList').querySelectorAll('.evx').forEach(b => b.onclick = () => send({ type: 'event_remove', id: b.closest('.evrow').dataset.id }));
}
setInterval(() => panel === 'plan' && renderEvents(), 30000);
function pickFiles(cb) {
  const input = $('createRefFile');
  input.onchange = () => { const files = [...input.files]; input.value = ''; if (files.length) cb(files); };
  input.click();
}
function wireCreate() {
  document.querySelectorAll('#createKind button').forEach(b => b.onclick = () => { createKind = b.dataset.k; renderCreate(); });
  document.querySelectorAll('#promoFormat button').forEach(b => b.onclick = () => { promo.format = b.dataset.v; renderCreate(); });
  document.querySelectorAll('#promoLength button').forEach(b => b.onclick = () => { promo.length = b.dataset.v; renderCreate(); });
  $('createRef').onclick = () => pickFiles(files => uploadInto(createFiles, files, renderCreateTray));
  $('createPrompt').addEventListener('paste', e => { const f = pastedFiles(e); if (f.length) { e.preventDefault(); uploadInto(createFiles, f, renderCreateTray); } });
  dropZone($('createForm'), files => uploadInto(createFiles, files, renderCreateTray));
  // pasting a screenshot anywhere in the Create panel (not inside another box) also attaches it
  document.addEventListener('paste', e => {
    if (panel !== 'create' || e.defaultPrevented || e.target.closest?.('textarea, input')) return;
    const f = pastedFiles(e); if (f.length) { e.preventDefault(); uploadInto(createFiles, f, renderCreateTray); }
  });
  $('createForm').onsubmit = e => {
    e.preventDefault();
    if (!editorOnly()) return;
    const prompt = $('createPrompt').value.trim();
    if (!prompt) { $('createPrompt').focus(); return; }
    if (createFiles.some(f => f.busy)) { toast('Still uploading…', 'blk'); return; }
    const opts = createKind === 'promos' ? { ...promo } : createKind === 'thumbnails' ? { words: $('thumbWords').value.trim() } : {};
    send({ type: 'create_new', kind: createKind, prompt, files: forUpload(createFiles), opts });
    $('createPrompt').value = ''; $('thumbWords').value = ''; createFiles = []; renderCreateTray();
    toast(`✨ Sent to the ${CREATE_INFO[createKind][2]}`, 'plan');
  };
  const cv = $('markupCanvas'); let drawing = null;
  cv.onpointerdown = e => { drawing = { c: penColor, p: [markupPoint(e)] }; strokes.push(drawing); cv.setPointerCapture(e.pointerId); drawMarkup(); };
  cv.onpointermove = e => { if (drawing) { drawing.p.push(markupPoint(e)); drawMarkup(); } };
  cv.onpointerup = () => { drawing = null; };
  document.querySelectorAll('#markupPens [data-c]').forEach(b => { b.style.background = b.dataset.c; b.onclick = () => { penColor = b.dataset.c; document.querySelectorAll('#markupPens [data-c]').forEach(x => x.classList.toggle('on', x === b)); }; });
  $('markupUndo').onclick = () => { strokes.pop(); drawMarkup(); };
  $('markupClear').onclick = () => { strokes = []; drawMarkup(); };
  $('markupCancel').onclick = () => $('markupModal').classList.add('hidden');
  $('markupSave').onclick = saveMarkup;
  // live events form: default to this Saturday 10:00 → Sunday 22:00 local time
  const sat = new Date(); sat.setDate(sat.getDate() + ((6 - sat.getDay() + 7) % 7 || 7)); sat.setHours(10, 0, 0, 0);
  const sun = new Date(sat); sun.setDate(sat.getDate() + 1); sun.setHours(22, 0, 0, 0);
  const local = d => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  $('evStart').value = local(sat); $('evEnd').value = local(sun);
  $('eventForm').onsubmit = e => {
    e.preventDefault();
    if (!editorOnly()) return;
    const name = $('evName').value.trim(), start = new Date($('evStart').value).getTime() / 1000, end = new Date($('evEnd').value).getTime() / 1000;
    if (!name) { $('evName').focus(); return; }
    if (!(end > start)) { toast('The end has to be after the start', 'blk'); return; }
    send({ type: 'event_new', name, kind: $('evKind').value, what: $('evWhat').value.trim(), start, end, build: $('evBuild').checked });
    $('evName').value = ''; $('evWhat').value = '';
    toast('📅 Event scheduled', 'plan');
  };
}
function wireGames() {
$('gameMenuBtn').onclick = e => { e.stopPropagation(); const open = $('gameMenu').classList.toggle('hidden') === false; $('gameMenuBtn').setAttribute('aria-expanded', open); };
document.addEventListener('click', e => { if (!e.target.closest('#gameMenu, #gameMenuBtn')) { $('gameMenu').classList.add('hidden'); $('gameMenuBtn').setAttribute('aria-expanded', 'false'); } });
$('ngCancel').onclick = () => $('newGameModal').classList.add('hidden');
$('newGameCard').onsubmit = e => {
  e.preventDefault();
  const name = $('ngName').value.trim();
  if (!name) { $('ngName').focus(); return; }
  $('newGameModal').classList.add('hidden');
  if (DEMO) { toast(`Demo: on your PC this makes "${name}" with its own folder and switches to it`, 'plan'); return; }
  toast(`🎮 Making ${name}…`, 'plan');
  send({ type: 'game_new', name, pitch: $('ngPitch').value.trim() });
};
}
wireGames();
wireCreate();
boot();

function submitForm(id) { $(id)?.querySelector('button:not([type=button])')?.click(); }
// Sandboxed frames (like the hosted demo) can block form submission entirely, so the submit event never fires.
// Run each form's onsubmit handler from its submit button instead. preventDefault on the click also stops the
// normal submit in regular browsers, so a handler never runs twice. Pressing Enter in an input "clicks" the button.
document.addEventListener('click', e => {
  const b = e.target.closest('form button:not([type=button])');
  if (!b) return;
  const f = b.form;
  if (!f || typeof f.onsubmit !== 'function') return;
  e.preventDefault();
  if (f.reportValidity && !f.reportValidity()) return;
  f.onsubmit({ preventDefault() {}, target: f, currentTarget: f, submitter: b });
});
