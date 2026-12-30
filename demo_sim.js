
// ---- fake backend for demo mode (same events as the real server) ----
const stats = {};
AGENTS.forEach(a => stats[a.id] = { status: 'idle', tasks: 0, tools: 0, errors: 0, blocked: 0, cost: 0, current: '', queue: 0, perf: 60 });
const perf = s => Math.max(0, Math.min(100, 60 + s.tasks * 6 + Math.min(s.tools, 30) / 3 | 0));
let board = [], plan = null, assets = [];
const engines = { scout: 'codex' };

export function demoState() {
  return { agents: AGENTS, stats, history: Object.fromEntries(AGENTS.map(a => [a.id, []])), board, plan,
    mission: { text: 'Ship the first playable version', deadline: Date.now() / 1000 + 3 * 86400 },
    assets, engines, setup: { codex: true, ffmpeg: true, studio_mcp: true, mcp_servers: ['Roblox_Studio', 'robloxstudio'], rojo: true, selene: true, stylua: true, profilestore: true, project_written: true, password: true },
    project: 'Demo Obby Tycoon', events: liveEvents, creations,
    games: [{ slug: 'main', name: 'Demo Obby Tycoon', active: true, plan: 'pending', open: 0 }, { slug: 'fishing', name: 'Fishing Sim', active: false, plan: 'done', open: 2 }, { slug: 'td', name: 'Tower Defense', active: false, plan: 'running', open: 5 }] };
}
export function demoSkills() { return SKILLS; }
export function demoMemory(id) { return `# ${id} log\n- (demo) set up my desk\n- read my skills`; }

const wait = ms => new Promise(r => setTimeout(r, ms));
let quick = { at_once: 0, paused: false };
const creations = [];
const liveEvents = [{ id: 'E1', name: '2x Coins Weekend', kind: 'double_coins', what: 'Every coin counts double', start: Date.now() / 1000 - 3600, end: Date.now() / 1000 + 86400, built: true }];
const demoPic = (label, a, b) => 'data:image/svg+xml;utf8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="240" height="180"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="240" height="180" fill="url(#g)"/><text x="120" y="100" text-anchor="middle" font-family="sans-serif" font-size="15" fill="#fff" opacity=".9">DEMO · ${label}</text></svg>`);
const demoOwn = [
  { source: 'uploaded', id: '1', name: 'Coin icon', kind: 'pictures', creator: 'you', thumb: demoPic('coin icon', '#f59e0b', '#fde68a'), description: '' },
  { source: 'file', id: 'models/LavaRock.fbx', name: 'LavaRock', kind: 'models', creator: 'your helpers', thumb: demoPic('Blender export', '#7c2d12', '#f97316'), description: 'Made in Blender' },
  { source: 'installer', id: 'coin-shop', name: 'coin shop', kind: 'models', creator: 'approved build', thumb: '', description: '' },
  { source: 'uploaded', id: '2', name: 'Coin pickup sound', kind: 'audio', creator: 'you', thumb: '', description: '' }];
const demoStore = q => ['Autumn tree', 'Low poly rock', 'Wooden fence', 'Market stall', 'Treasure chest', 'Lamp post'].map((n, i) => ({
  source: 'store', id: String(900 + i), name: `${q} · ${n}`, kind: 'models', creator: 'Demo creator', description: 'Demo result',
  thumb: demoPic(n, ['#2563eb', '#16a34a', '#a16207', '#be185d', '#7c3aed', '#0891b2'][i], '#0f172a') }));
let emit = () => {};
const push = () => { for (const s of Object.values(stats)) s.perf = perf(s); emit({ type: 'stats', stats: JSON.parse(JSON.stringify(stats)) }); };
const pushBoard = () => emit({ type: 'board', board: JSON.parse(JSON.stringify(board)) });
const pushPlan = () => emit({ type: 'plan', plan: plan && JSON.parse(JSON.stringify(plan)) });
const T = (name, input) => [name, JSON.stringify(input)];
const pushAssets = () => emit({ type: 'assets', assets: JSON.parse(JSON.stringify(assets)) });
// labelled placeholder "screenshots" so the demo can show the feature without a real Studio
const shot = (label, color) => 'data:image/svg+xml;utf8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="480" height="270"><rect width="480" height="270" fill="#7cc8f0"/><rect y="170" width="480" height="100" fill="#6fdc3c"/><rect x="170" y="105" width="140" height="80" fill="${color}" stroke="#1b1b2b" stroke-width="5"/><polygon points="160,108 240,60 320,108" fill="#f4ead5" stroke="#1b1b2b" stroke-width="5"/><rect x="0" y="0" width="480" height="30" fill="#1b1b2b"/><text x="12" y="21" fill="#fff" font-family="sans-serif" font-size="15">DEMO screenshot · ${label}</text></svg>`);

async function work(id, task, steps, reply) {
  const s = stats[id];
  s.status = 'working'; s.current = task; s.since = Date.now() / 1000; push();
  for (const [name, input] of steps) {
    await wait(900 + Math.random() * 900);
    s.tools++; s.cost += 0.004;
    emit({ type: 'tool', agent: id, name, input }); push();
  }
  await wait(700);
  if (steps.some(([n]) => /screenshot/.test(n))) {
    const a = AGENTS.find(x => x.id === id);
    emit({ type: 'image', agent: id, url: shot(task, a ? a.color : '#3b82f6') });
  }
  emit({ type: 'text', agent: id, text: reply });
  s.tasks++; s.status = 'idle'; s.current = ''; push();
  emit({ type: 'done', agent: id });
}

const PLANS = {
  scripter: ['Coins + ProfileStore data + remotes', [T('Read', {file: '.claude/skills/profilestore-data/SKILL.md'}), T('Write', {file: 'src/server/services/CoinService.luau'}), T('team__run_checks', {}), T('Roblox_Studio__start_playtest', {}), T('Roblox_Studio__read_output', {})],
    'CoinService in, coins save with ProfileStore, CoinsChanged remote. run_checks: rojo OK, selene OK, stylua OK. Playtest clean.\nDONE: coins + saving'],
  modeler: ['Spawn island + 3 tycoon plots blockout', [T('Roblox_Studio__run_code', {code: 'print(#workspace:GetChildren())'}), T('Roblox_Studio__create_instance', {class: 'Model', name: 'SpawnIsland'}), T('Roblox_Studio__create_instance', {class: 'Model', name: 'Plot1'}), T('robloxstudio__capture_screenshot', {})],
    'Spawn island + 3 plots in Workspace/Map, anchored, 240 parts. Screenshot checked.\nDONE: map blockout'],
  economy: ['Prices + upgrade curve', [T('Read', {file: '.claude/skills/game-economy/SKILL.md'}), T('Write', {file: 'vault/economy.md'}), T('Write', {file: 'src/shared/config/Economy.luau'})],
    'First upgrade at 40s, unlock every ~3 min, cost growth 1.25x, rebirth ~25 min.\nDONE: economy v1'],
  ui: ['Coin HUD + shop screen', [T('Write', {file: 'src/client/controllers/HudController.luau'}), T('Roblox_Studio__create_instance', {class: 'ScreenGui', name: 'Hud'}), T('team__run_checks', {}), T('robloxstudio__capture_screenshot', {})],
    'Coin counter + shop, scales on phone. Screenshot checked.\nDONE: HUD + shop'],
  gamepass: ['2x Coins pass + coin packs', [T('Read', {file: '.claude/skills/roblox-gamepasses/SKILL.md'}), T('Write', {file: 'src/server/services/MonetizationService.luau'}), T('Write', {file: 'src/shared/config/Products.luau'}), T('team__run_checks', {})],
    'ProcessReceipt with PurchaseId dedupe. Create on Dashboard: 2x Coins (199 R$), packs 25/99/399 R$.\nDONE: purchases'],
  sound: ['Coin, buy and lobby music', [T('Roblox_Studio__create_instance', {class: 'SoundGroup', name: 'SFX'}), T('Write', {file: 'src/client/controllers/SoundController.luau'})],
    'SoundGroups Music/SFX/UI, coin pling, buy cha-ching, lobby loop.\nDONE: audio'],
  vfx: ['Coin pickup sparkle', [T('Write', {file: 'src/client/controllers/CoinFx.luau'}), T('robloxstudio__capture_screenshot', {})],
    'Gold sparkle burst on coin gain, 12 particles, client-side.\nDONE: coin fx'],
  cinematic: ['Intro flyover cutscene', [T('Roblox_Studio__create_instance', {class: 'Folder', name: 'Cinematics/Intro'}), T('Write', {file: 'src/client/controllers/CutsceneController.luau'}), T('robloxstudio__capture_screenshot', {})],
    '4-shot intro (9s), letterbox + skip, first join only.\nDONE: intro'],
  security: ['Exploit review of remotes', [T('Grep', {pattern: 'OnServerEvent'}), T('Edit', {file: 'src/shared/networking/Packets.luau'})],
    'RequestPurchase rate-limited 2/s, itemId validated. No client-trusted amounts.\nDONE: remotes locked'],
  bugtester: ['Bug hunt, 2 players', [T('robloxstudio__multiplayer_playtest', {players: 2}), T('robloxstudio__read_logs', {}), T('Write', {file: 'vault/bugs.md'})],
    '1 bug: leaving mid-cutscene leaves camera Scriptable → Cinematic. 0 errors otherwise.\nDONE: 1 bug'],
  playtester: ['Play like a new player', [T('robloxstudio__solo_playtest', {}), T('robloxstudio__send_input', {key: 'W'}), T('robloxstudio__capture_screenshot', {}), T('Write', {file: 'vault/playtests/day1.md'})],
    'First 10s clear (8/10). Bored at minute 4, nothing new to buy → Economy. Coin sound is great.\nDONE: fun 7/10'],
  artist: ['Asset list + prompts (icons, coin flipbook)', [T('Read', {file: '.claude/skills/vfx-flipbooks/SKILL.md'}), T('Write', {file: 'vault/assets.md'}), T('team__request_asset', {kind: 'flipbook', name: 'CoinSparkle'}), T('team__request_asset', {kind: 'icon', name: 'TwoXCoinsIcon'})],
    'Asset list in vault/assets.md. Requested 2 assets (see Assets panel); builders use placeholders until ids arrive.\nDONE: asset requests'],
  scout: ['Research top tycoons', [T('WebSearch', {query: 'site:devforum.roblox.com tycoon retention'}), T('Write', {file: 'vault/research/tycoons.md'})],
    'Top tycoons sell 2x cash, auto-collect, VIP. Rebirths keep players 3x longer.\nDONE: research'],
};
const DONE_WHEN = {   // demo: what the Bug Tester checks before a task counts
  ui: ['Pressing Shop on a phone opens the shop panel', 'All buttons are at least 44 px and nothing is off-screen on a phone'],
  scripter: ['Buying deducts coins on the server, not the client', 'Coins survive leaving and rejoining'],
};
const DEFAULT_PLAN = [[1, 'artist'], [1, 'scripter'], [1, 'modeler'], [1, 'economy'], [2, 'ui'], [2, 'gamepass'], [2, 'sound'], [2, 'vfx'], [2, 'cinematic'], [3, 'security'], [3, 'bugtester'], [3, 'playtester']];

let autoTimer = null;
async function planner(text, round) {
  const s = stats.planner;
  s.status = 'working'; s.current = 'Planning: ' + text.slice(0, 50); push();
  for (const step of [T('Read', {file: 'vault/project.md'}), T('Roblox_Studio__get_children', {path: 'Workspace'}), T('Read', {file: '.claude/skills/roblox-game-design/SKILL.md'}), T('Write', {file: 'vault/plan.md'})]) {
    await wait(900); s.tools++; emit({ type: 'tool', agent: 'planner', name: step[0], input: step[1] }); push();
  }
  emit({ type: 'text', agent: 'planner', text: 'Plan written to vault/plan.md. Sent for your review.' });
  plan = { id: 'P1', round, status: 'pending', feedback: '',
    summary: `Round ${round}: a playable obby tycoon. Players earn coins on a plot, buy upgrades, and see a short intro. Includes 2x Coins pass + coin packs, saving with ProfileStore, and a full test pass. Out of scope: trading, rebirth UI.`,
    tasks: DEFAULT_PLAN.map(([phase, agent]) => ({ agent, phase, task: PLANS[agent][0], ...(DONE_WHEN[agent] ? { done_when: DONE_WHEN[agent] } : {}) })) };
  s.status = 'idle'; s.current = ''; s.tasks++; push();
  emit({ type: 'arc', from: 'planner', to: 'director', text: 'Plan ready for review' });
  pushPlan();
  clearTimeout(autoTimer);
  autoTimer = setTimeout(() => { if (plan.status === 'pending') { emit({ type: 'text', agent: 'planner', text: '(demo) Auto-approving so you can watch it build.' }); approve(); } }, 25000);
}
async function approve() {
  clearTimeout(autoTimer);
  if (!plan || plan.status !== 'pending') return;
  plan.status = 'running'; pushPlan();
  const phases = [...new Set(plan.tasks.map(t => t.phase))].sort();
  for (const ph of phases) {
    if (plan.status === 'stopping') break;
    plan.phase = ph;
    const tasks = plan.tasks.filter(t => t.phase === ph);
    for (const t of tasks) { const it = { id: 'T' + (board.length + 1), title: t.task, owner: t.agent, by: 'planner', status: 'todo', note: '', updated: Date.now() / 1000 }; board.push(it); t.board = it.id; }
    pushBoard(); pushPlan();
    await Promise.all(tasks.map(async (t, i) => {
      await wait(i * 600);
      const it = board.find(b => b.id === t.board); it.status = 'doing'; it.started = Date.now() / 1000; pushBoard();
      emit({ type: 'arc', from: 'planner', to: t.agent, text: t.task });
      const [task, steps, reply] = PLANS[t.agent];
      if (t.agent === 'artist') setTimeout(() => {
        assets.push({ id: 'A1', name: 'CoinSparkle', kind: 'flipbook', by: 'artist', status: 'requested', assetId: '', t: Date.now() / 1000, notes: 'coin pickup VFX',
          prompt: '4x4 flipbook sprite sheet, 512x512, 16 frames of 128px. White star sparkle on transparent background: grows in, bursts into 6 points, fades. Keep every frame 4px away from its cell edge. No glow haze in the background. Style: clean cartoon, thick shapes.' });
        assets.push({ id: 'A2', name: 'TwoXCoinsIcon', kind: 'icon', by: 'artist', status: 'requested', assetId: '', t: Date.now() / 1000, notes: 'game pass icon, must read at 150px',
          prompt: 'Roblox game pass icon 512x512: two stacked gold coins with a big bold "2x", thick dark outline, bright sky-blue background, cartoon style, no text other than 2x.' });
        pushAssets(); emit({ type: 'asset_req', agent: 'artist', text: 'flipbook CoinSparkle' });
      }, 2500);
      await work(t.agent, task, steps, reply);
      it.status = 'done'; it.note = reply.split('DONE:')[1].trim(); pushBoard(); pushPlan();
      emit({ type: 'arc', from: t.agent, to: 'director', text: it.note });
    }));
  }
  if (plan.status === 'stopping') { plan.status = 'stopped'; pushPlan(); return; }
  plan.status = 'done'; pushPlan();
  await work('director', 'Summarizing the round', [T('Read', {file: 'vault/board.json'})], 'Round done: 12/12 tasks finished, 1 bug open (camera after cutscene → Cinematic). Next: fix it, then add rebirths?');
}

// two pretend teammates walking around the village
const BOTS = [{ id: 'bot1', name: 'Sam', color: '#ef4444', role: 'editor', path: (t) => ({ x: Math.cos(t * 0.25) * 11, z: Math.sin(t * 0.25) * 11 }) },
  { id: 'bot2', name: 'Ava', color: '#a855f7', role: 'viewer', path: (t) => { const k = (Math.sin(t * 0.12) + 1) / 2; return { x: -22 - k * 20, z: 1 + k * 8 }; } }];
let lastBot = {};
function botTick() {
  const t = performance.now() / 1000;
  for (const b of BOTS) {
    const p = b.path(t), q = b.path(t + 0.1), r = Math.atan2(q.x - p.x, q.z - p.z);
    let y = 0; if (b.id === 'bot2' && p.x < -23 && p.x > -36) { const k = (p.x + 23) / -12.5; y = Math.cos((k - 0.5) * Math.PI) * 0.9; }
    emit({ type: 'pos', id: b.id, pos: { x: p.x, y, z: p.z, r, m: 1 } });
  }
}
export function demoSocket(handler, me) {
  emit = handler;
  setTimeout(() => {
    emit({ type: 'welcome', id: 'me', role: 'editor' });
    emit({ type: 'presence', users: [{ id: 'me', name: me?.name || 'You', color: me?.color || '#3b82f6', role: 'editor', pos: null }, ...BOTS.map(b => ({ id: b.id, name: b.name, color: b.color, role: b.role, pos: null }))] });
    setInterval(botTick, 120);
  }, 30);
  setTimeout(() => emit({ type: 'note', agent: 'planner', text: '👋 Sam and Ava (view only) joined the studio' }), 1500);
  setTimeout(push, 50);
  setTimeout(() => planner('make an obby tycoon', 1), 2200);
  return {
    send(raw) {
      const m = JSON.parse(raw);
      if (m.type === 'hello' || m.type === 'pos') return;
      if (m.type?.startsWith('dash_')) { demoDash(m, emit); return; }
      const specEmit = () => emit({ type: 'creations', creations: JSON.parse(JSON.stringify(creations)) });
      const specJob = (c, owner, title, tools, say, after) => {
        c.status = 'making'; c.helper = owner; specEmit();
        const it = { id: 'K' + Date.now(), title, owner, by: me?.name || 'You', status: 'doing', note: '', updated: Date.now() / 1000, started: Date.now() / 1000 };
        board.push(it); pushBoard();
        work(owner, title, tools, say).then(() => { after(); it.status = 'done'; it.updated = Date.now() / 1000; pushBoard(); specEmit(); });
      };
      const drawRefs = (c, r) => specJob(c, 'artist', 'Model references: ' + c.prompt.slice(0, 40), [T('Write', 'refs/hero.svg'), T('Write', 'refs/turnaround.svg'), T('Write', 'refs/exploded.svg')],
        'Drew the hero, turnaround and exploded sheets. They wait for your approval.', () => {
          c.ref_imgs = { hero: shot('HERO 3/4' + (r > 1 ? ' v' + r : ''), '#f59e0b'), turnaround: shot('FRONT SIDE BACK TOP', '#0ea5e9'), exploded: shot('EXPLODED 1-12', '#a855f7') };
          c.status = 'approve'; });
      if (m.type === 'create_new' && m.kind === 'assets') {
        const c = { id: 'C' + Date.now(), kind: 'assets', flow: 'spec', stage: 'refs', prompt: m.prompt, refs: m.files || [], opts: {}, status: 'making', helper: 'artist', outputs: [], version: 1, notes: [], ref_imgs: {}, ref_round: 1 };
        creations.push(c); drawRefs(c, 1); return; }
      if (m.type === 'create_refs_redo') { const c = creations.find(x => x.id === m.id); if (c) { c.ref_round++; drawRefs(c, c.ref_round); } return; }
      if (m.type === 'create_ref_set') { const c = creations.find(x => x.id === m.id); if (c) { c.ref_imgs[m.view] = (m.files[0] || {}).url; specEmit(); } return; }
      if (m.type === 'create_refs_ok') { const c = creations.find(x => x.id === m.id); if (!c) return;
        c.stage = 'spec'; c.approved = { by: me?.name || 'You' };
        specJob(c, 'artist', 'Model spec: ' + c.prompt.slice(0, 40), [T('Read', 'refs/hero.svg'), T('Read', 'refs/exploded.svg'), T('Write', 'spec.md')],
          'Spec written: 13 feathers x 4 colour steps, corn rails 40% of the length, 8-ring mag at 15 degrees, 4 hex colours, 2 glow parts.', () => {
            c.outputs.push({ url: 'data:text/plain,' + encodeURIComponent('# DEMO spec\n2. Proportions 3.2 : 1.4 : 0.9\n3. Feather fan: exactly 13 feathers, 4 stepped colour segments\n4. Colours: tips #FFD54F (glow)'), kind: 'file', name: 'spec.md', v: 1 });
            c.stage = 'model';
            specJob(c, 'modeler', 'Build model: ' + c.prompt.slice(0, 40), [T('run_code', 'build from spec.md in Workspace.Create_' + c.id), T('capture_screenshot', { angle: 'hero' }), T('capture_screenshot', { angle: 'front' })],
              'Built from the spec: 41 parts. check.md lists 0 differences left.', () => {
                c.outputs.push({ url: shot('BUILD hero', '#ea580c'), kind: 'image', name: 'render', v: 1 }, { url: shot('BUILD front/side', '#ea580c'), kind: 'image', name: 'render', v: 1 });
                c.status = 'ready'; });
          });
        return; }
      if (m.type === 'create_new' || m.type === 'create_change') {
        const helper = { assets: 'modeler', vfx: 'vfx', thumbnails: 'artist', promos: 'cinematic' }[m.kind || (creations.find(c => c.id === m.id) || {}).kind];
        let c = creations.find(x => x.id === m.id);
        if (!c) { c = { id: 'C' + Date.now(), kind: m.kind, prompt: m.prompt, refs: m.files || [], opts: m.opts || {}, status: 'making', helper, outputs: [], version: 1, notes: [] }; creations.push(c); }
        else { c.version++; c.status = 'making'; c.notes.push({ text: m.text, markup: m.markup }); }
        emit({ type: 'creations', creations: JSON.parse(JSON.stringify(creations)) });
        const it = { id: 'K' + Date.now(), title: (c.version > 1 ? 'Changes: ' : 'Create: ') + c.prompt.slice(0, 50), owner: helper, by: me?.name || 'You', status: 'doing', note: '', updated: Date.now() / 1000, started: Date.now() / 1000 };
        board.push(it); pushBoard();
        const a = AGENTS.find(x => x.id === helper), v = c.version;
        work(helper, it.title, [T('run_code', 'build it in Workspace.Create_' + c.id), T('capture_screenshot', {}), T('capture_screenshot', { angle: 2 })], 'Made it. Take a look!').then(() => {
          c.outputs.push({ url: shot(c.prompt.slice(0, 28) + (v > 1 ? ' v' + v : ''), a.color), kind: 'image', name: 'screenshot', v }, { url: shot('another angle' + (v > 1 ? ' v' + v : ''), '#0ea5e9'), kind: 'image', name: 'screenshot', v });
          if (c.kind === 'promos' && v === 1) c.outputs.push({ url: 'data:text/plain,' + encodeURIComponent('DEMO script\nHook: 1 IN 10,000...\n#roblox #robloxfyp'), kind: 'file', name: 'script.md', v });
          c.status = 'ready'; it.status = 'done'; it.updated = Date.now() / 1000; pushBoard(); emit({ type: 'creations', creations: JSON.parse(JSON.stringify(creations)) }); });
        return; }
      if (m.type === 'create_add') { const c = creations.find(x => x.id === m.id); if (c) { c.status = 'added'; emit({ type: 'creations', creations: JSON.parse(JSON.stringify(creations)) }); } return; }
      if (m.type === 'create_remove') { const i = creations.findIndex(x => x.id === m.id); if (i >= 0) creations.splice(i, 1); emit({ type: 'creations', creations: JSON.parse(JSON.stringify(creations)) }); return; }
      if (m.type === 'event_new') { liveEvents.push({ id: 'E' + Date.now(), name: m.name, kind: m.kind, what: m.what, start: m.start, end: m.end, built: !!m.build }); emit({ type: 'events', events: JSON.parse(JSON.stringify(liveEvents)) }); return; }
      if (m.type === 'event_build') { const e = liveEvents.find(x => x.id === m.id); if (e) e.built = true; emit({ type: 'events', events: JSON.parse(JSON.stringify(liveEvents)) }); return; }
      if (m.type === 'event_remove') { const i = liveEvents.findIndex(x => x.id === m.id); if (i >= 0) liveEvents.splice(i, 1); emit({ type: 'events', events: JSON.parse(JSON.stringify(liveEvents)) }); return; }
      if (m.type === 'quick_set') { if ('at_once' in m) quick.at_once = m.at_once; if ('paused' in m) quick.paused = m.paused; emit({ type: 'quick', quick: { ...quick } }); return; }
      if (m.type === 'library_list') return emit({ type: 'library_own', items: demoOwn });
      if (m.type === 'library_search') return setTimeout(() => emit({ type: 'library_results', query: m.query, items: m.kind === 'models' ? demoStore(m.query) : [] }), 600);
      if (m.type === 'library_save') { if (!demoOwn.some(o => o.id === m.item.id)) demoOwn.unshift({ ...m.item, saved: true }); return emit({ type: 'library_changed' }); }
      if (m.type === 'library_unsave') { const i = demoOwn.findIndex(o => o.id === m.id && o.source === m.source); if (i >= 0) demoOwn.splice(i, 1); return emit({ type: 'library_changed' }); }
      if (m.type === 'library_add') { const helper = { audio: 'sound', pictures: 'ui' }[m.item.kind] || 'modeler';
        const it = { id: 'L' + Date.now(), title: `Add ${m.item.name} to the game`, owner: helper, by: me?.name || 'You', status: 'doing', note: '', updated: Date.now() / 1000, started: Date.now() / 1000 };
        board.push(it); pushBoard();
        work(helper, it.title, [T('insert_model', { id: m.item.id }), T('run_code', 'remove hidden scripts, anchor, scale to style guide'), T('capture_screenshot', {})], `Added ${m.item.name}. Removed 0 hidden scripts, anchored it and matched the style guide.`)
          .then(() => { it.status = 'done'; it.updated = Date.now() / 1000; pushBoard(); });
        return; }
      if (m.type === 'verify') { emit({ type: 'verify_start' });
        const steps = [['mcp:Roblox_Studio', 'Roblox Studio (built-in MCP)', 'ok', 'DEMO: 6 tools, get_studio_mode answered: Edit mode'],
          ['studio_rw', 'Studio: make + delete a test part', 'ok', 'DEMO: helpers can build in your open place.'],
          ['audit', 'Phone + performance audit', 'partial', 'DEMO: 1 thing to fix: tiny button ShopGui.Close: 30x30 px'],
          ['build', 'Code build + lint (Rojo, Selene, StyLua)', 'ok', 'DEMO: all three passed.'],
          ['logic', 'Game logic tests (Luau)', 'ok', 'DEMO: every test in workspace/tests passed.']].slice(0, m.full ? 5 : 1);
        const items = [];
        steps.forEach(([id, label, status, detail], i) => setTimeout(() => { const it = { id, label, status, detail }; items.push(it); emit({ type: 'verify_item', item: it });
          if (i === steps.length - 1) emit({ type: 'verify_done', verify: { items, running: false, t: Date.now() / 1000 } }); }, 500 * (i + 1)));
        return; }
      if (m.type === 'night_start') { const n = { on: true, until: Date.now() / 1000 + (m.hours || 8) * 3600, budget: m.budget, max_tasks: m.max_tasks, spent: 0, done: 0 }; emit({ type: 'night', night: n }); emit({ type: 'note', agent: 'director', text: `🌙 ${me?.name || 'You'} started the night shift` }); return; }
      if (m.type === 'night_stop') { emit({ type: 'night', night: { on: false } }); emit({ type: 'note', agent: 'director', text: '☀️ Night shift stopped' }); return; }
      if (m.type === 'debate') { const d = { id: 'D' + Date.now(), question: m.question, team: m.agents, by: me?.name || 'You', status: 'arguing', args: {}, verdict: '' };
        emit({ type: 'debate', debate: d });
        const lines = { 0: 'Permanent unlocks tied to the core fantasy (like Blox Fruits): players pay once, feel it every session.', 1: 'Social troll items (like Steal a Brainrot): moments with other players sell themselves and spread.', 2: 'Start with a 2x Coins pass + one VIP cosmetic: cheap to build safely with our ProcessReceipt setup.' };
        m.agents.forEach((a, i) => setTimeout(() => { d.args[a] = '(demo) ' + lines[i % 3]; emit({ type: 'arc', from: 'director', to: a, text: 'Debate' }); emit({ type: 'debate', debate: { ...d, args: { ...d.args } } }); }, 1500 + i * 1200));
        setTimeout(() => { d.status = 'done'; d.verdict = '(demo) 1. Golden Gloves: permanent 2x grab speed (399 R$) · S\n2. Prank Kit: troll gear usable on other players (99 R$) · M\n3. VIP Porch: glowing cosmetic for your house (199 R$) · S'; emit({ type: 'debate', debate: { ...d } }); }, 6000);
        return; }
      if (m.type === 'set_engine_all') { AGENTS.forEach(a => engines[a.id] = m.engine); emit({ type: 'engines', engines: { ...engines } }); emit({ type: 'note', text: `${me?.name || 'You'} switched every helper to ${m.engine === 'codex' ? 'Codex (ChatGPT)' : 'Claude'}` }); return; }
      if (m.type === 'set_engine') { engines[m.agent] = m.engine; emit({ type: 'engines', engines: { ...engines } }); emit({ type: 'note', agent: m.agent, text: `${me?.name || 'You'} switched ${AGENTS.find(a => a.id === m.agent)?.name} to ${m.engine === 'codex' ? 'Codex (ChatGPT)' : 'Claude'}` }); return; }
      if (m.type === 'plan_approve') { emit({ type: 'note', agent: 'planner', text: `✅ ${me?.name || 'You'} approved the plan. Building starts!` }); return approve(); }
      if (m.type === 'plan_reject' && plan?.status === 'pending') { clearTimeout(autoTimer); plan.status = 'rejected'; plan.feedback = m.text; pushPlan(); return planner(m.text, plan.round + 1); }
      if (m.type === 'plan_stop' && plan?.status === 'running') { plan.status = 'stopping'; return pushPlan(); }
      if (m.type === 'asset_fill') { const a = assets.find(x => x.id === m.id); if (a) { a.assetId = m.assetId; a.status = 'ready'; pushAssets();
        work(a.by, 'Wiring in ' + a.name, [T('Edit', {file: 'src/client/controllers/CoinFx.luau'}), T('robloxstudio__capture_screenshot', {})], `(demo) ${a.name} is in. Checked it in a playtest, edges look clean.`); } return; }
      if (m.type === 'asset_skip') { const a = assets.find(x => x.id === m.id); if (a) { a.status = 'skipped'; pushAssets(); } return; }
      if (m.type === 'checks') return setTimeout(() => emit({ type: 'checks', text: '[rojo] OK\n\n[selene] OK\n0 errors, 0 warnings\n\n[stylua] OK' }), 800);
      if (m.type === 'board_clear') { board = board.filter(b => b.status !== 'done'); return pushBoard(); }
      if (m.type !== 'chat') return;
      if (m.agent === 'planner') { if (!['running', 'stopping'].includes(plan?.status)) planner(m.text, (plan?.round || 0) + 1); return; }
      const p = PLANS[m.agent];
      if ((m.files || []).length) return work(m.agent, 'Looking at your attachment', [T('Read', {file: m.files[0].path})], '(demo) Got it, I can see what you attached. In the real app I would look at it and act on it.');
      if (p) work(m.agent, m.text.slice(0, 60), p[1], '(demo) ' + p[2].split('\nDONE')[0]);
      else work(m.agent, m.text.slice(0, 60), [T('Read', {file: 'vault/board.json'})], '(demo) On it. In the real app I would coordinate this with the team.');
    },
  };
}
// ---------- demo knowledge library (no server: a few labelled sample entries) ----------
const KB_CATS = [['mechanics', 'Mechanics', '#e76f51'], ['monetization', 'Monetization', '#2a9d8f'], ['retention', 'Retention', '#e9c46a'],
  ['ui-ux', 'UI & UX', '#457b9d'], ['scripting', 'Scripting', '#6d597a'], ['building', 'Building', '#8d6e63'], ['economy', 'Economy', '#43aa8b']].map(([id, title, color]) => ({ id, title, color }));
const now = () => Date.now() / 1000;
const kbEntries = [
  { id: 'Kdemo00001', book_id: 'cat-mechanics', category: 'mechanics', scope: 'global', status: 'tested_sim', kind: 'mechanic', title: 'Egg hatching with pity timer',
    summary: 'Hatch eggs for pets; after 40 misses the next hatch is guaranteed rare.', body: '## How it works\n- Server rolls the pet\n- Pity counter saves with the player', created_by: 'scout', rev: 1 },
  { id: 'Kdemo00002', book_id: 'cat-retention', category: 'retention', scope: 'global', status: 'observed', kind: 'note', title: 'Daily reward streak (7 days)',
    summary: 'Seen in 4 of 5 researched simulators: a 7-day streak with a big day-7 prize.', body: '', created_by: 'librarian', rev: 2 },
  { id: 'Kdemo00003', book_id: 'cat-monetization', category: 'monetization', scope: 'global', status: 'inferred', kind: 'note', title: '2x luck gamepass',
    summary: 'The most common first gamepass in pet games.', body: '', created_by: 'gamepass', rev: 1 },
  { id: 'Kdemo00004', book_id: 'research-demo', category: 'mechanics', scope: 'global', status: 'observed', kind: 'report', title: 'Research report: Demo Pet Simulator',
    summary: 'DEMO data: zones unlock with coins, eggs per zone, rebirths double coins.', body: '', created_by: 'scout', rev: 1 },
  { id: 'Kdemo00005', book_id: 'cat-scripting', category: 'scripting', scope: 'agent', status: 'verified_live', kind: 'lesson', title: 'Use ProfileStore session locking',
    summary: 'Saves broke when two servers loaded the same player; session locking fixed it.', body: '', created_by: 'scripter', rev: 1 },
].map(e => ({ ...e, updated: now() - 3600, sources: [], links: [], usage: [], revisions: [{ rev: e.rev, by: e.created_by, at: now() - 3600 }], fields: {} }));
function kbBooksDemo() {
  const books = KB_CATS.map(c => ({ id: 'cat-' + c.id, kind: 'category', title: c.title, color: c.color, n: kbEntries.filter(e => e.book_id === 'cat-' + c.id).length }));
  books.push({ id: 'research-demo', kind: 'research', title: 'Demo Pet Simulator', color: '#7c3aed', n: 1, meta: {} });
  books.push({ id: 'game-demo', kind: 'game', title: 'Obby Tycoon (this game)', color: '#3b82f6', n: 0 });
  return books;
}
let demoNodes = [];
export function demoKb(m) {
  const send = x => setTimeout(() => emit && emit(x), 120);
  const stats = { entries: kbEntries.length, books: kbBooksDemo().length, mechanics: 1, verified: 1, preferences: 0, fts: true };
  if (m.type === 'kb_books') return send({ type: 'kb_books', books: kbBooksDemo(), categories: KB_CATS, stats, game: 'demo', games: [{ slug: 'demo', name: 'Obby Tycoon' }], research: [] });
  if (m.type === 'kb_search') {
    const q = (m.query || '').toLowerCase();
    const items = kbEntries.filter(e => (!m.book_id || e.book_id === m.book_id) && (!m.category || e.category === m.category) && (!m.status || e.status === m.status)
      && (!m.scope || e.scope === m.scope) && (!q || (e.title + ' ' + e.summary).toLowerCase().includes(q)));
    return send({ type: 'kb_results', req: m.req, items });
  }
  if (m.type === 'kb_graph') {   // demo stars: the sample entries plus labelled filler so the map has shape
    const nodes = kbEntries.map(e => ({ id: e.id, book_id: e.book_id, title: e.title, category: e.category, status: e.status, kind: e.kind, uses: 3 }));
    KB_CATS.forEach((c, k) => { for (let i = 0; i < 6 + k * 5; i++) nodes.push({ id: `Kdemo-${c.id}-${i}`, book_id: 'cat-' + c.id, title: `${c.title} idea ${i + 1} (demo)`, category: c.id, status: 'observed', kind: 'note', uses: i % 4 }); });
    const links = [{ a: 'Kdemo00001', b: 'Kdemo00003' }, { a: 'Kdemo00001', b: 'Kdemo00004' }, { a: 'Kdemo00002', b: 'Kdemo00001' }];
    demoNodes = nodes;
    return send({ type: 'kb_graph', nodes, links });
  }
  if (m.type === 'kb_get') return send({ type: 'kb_entry', entry: kbEntries.find(e => e.id === m.id) || { id: m.id, title: (demoNodes.find(n => n.id === m.id) || {}).title || m.id, summary: 'Demo star: on your PC every star is a real library page.', body: '', category: (demoNodes.find(n => n.id === m.id) || {}).category || 'mechanics', scope: 'global', status: 'observed', rev: 1, created_by: 'scout', updated: now(), sources: [], links: [], usage: [], revisions: [], fields: {} } });
  if (m.type === 'kb_fav') { const e = kbEntries.find(x => x.id === m.id); if (e) e.favorite = !!m.on; return send({ type: 'kb_entry', entry: e }); }
  if (m.type === 'kb_activity') return send({ type: 'kb_activity_list', items: [{ agent: 'scout', kind: 'add', text: 'Egg hatching with pity timer', at: now() - 600 }] });
  if (m.type === 'kb_analytics') return send({ type: 'kb_analytics', stats, retrieval: { packets: 9, empty: 2, avg_chars: 610, approx_tokens_avg: 152, max_chars: 1420, budget_chars: 1800, avg_ms: 1.2, max_ms: 3.1, tidy_runs: 1, tidy_skipped: 3, enabled: true },
    analytics: { by_category: KB_CATS.map((c, i) => ({ category: c.id, n: kbEntries.filter(e => e.category === c.id).length })).filter(x => x.n),
      by_status: [{ status: 'observed', n: 2 }, { status: 'tested_sim', n: 1 }, { status: 'inferred', n: 1 }, { status: 'verified_live', n: 1 }],
      by_author: [{ agent: 'scout', n: 2 }, { agent: 'librarian', n: 1 }, { agent: 'gamepass', n: 1 }, { agent: 'scripter', n: 1 }],
      readers: [{ agent: 'scripter', n: 6 }, { agent: 'economy', n: 3 }], top_used: [{ id: 'Kdemo00001', title: 'Egg hatching with pity timer', uses: 6 }],
      applications: [{ id: 'Kdemo00001', title: 'Egg hatching with pity timer', requested: 1, applied: 1, failed: 0 }],
      recent: kbEntries.map(e => ({ id: e.id, title: e.title, created_by: e.created_by, updated: e.updated })), db_bytes: 98304 } });
  if (m.type === 'exam_status') {
    const r = (id, title, agent, status, points, rounds = 0) => ({ id, title, agent, status, points, rounds });
    const results = [r('coins-touch', 'Coin giver', 'scripter', 'passed', 100), r('shop-panel', 'Shop button and panel', 'ui', 'passed', 80, 1),
      r('spawn-plaza', 'Spawn plaza', 'modeler', 'passed', 100), r('buy-remote', 'Safe buy remote', 'security', 'passed', 100),
      r('coins-hud', 'Coins counter', 'ui', 'failed', 20, 2), r('lava-brick', 'Lava brick with spawn protection', 'scripter', 'passed', 100)];
    return send({ type: 'exam', status: 'idle', current: '', run: null, exam_game: 'agent-exam', in_exam_game: false, studio: false, history: [],
      last: { id: 'exam-demo', which: 'quick', started: now() - 2 * 86400, status: 'finished', results,
        summary: { tasks: 6, graded: 6, passed: 5, first_try: 4, score: 83.3, cost: 1.42, minutes: 38, fix_rounds: 3 },
        compare: { score_change: 6.7, verdict: 'better', changed_setup: ['learned_rules', 'rules_count'] } } });
  }
  if (m.type === 'kb_improve_status') return send({ type: 'kb_improve_status', enabled: true, every_days: 7, last_review: now() - 3 * 86400, next_review: now() + 4 * 86400, running: false,
    rules: [{ id: 'Kdemorule1', agent: 'scripter', rule: 'Run run_checks before saying DONE (demo)', why: 'Two jobs were marked done and then failed the logic gate.' },
      { id: 'Kdemorule2', agent: 'team', rule: 'Read vault/project.md once per job, not before every step (demo)', why: 'Re-reading it cost ~6k tokens per job.' }],
    reports: [{ at: now() - 3 * 86400, runs: 64, issues: 9, result: 'Learned 2 rule(s), fixed 0, retired 0. (demo)',
      metrics: { scripter: { jobs: 30, failed: 3, corrected: 1, cost: 0, tokens: 540000 } }, previous: { scripter: { jobs: 28, failed: 6, corrected: 3, cost: 0, tokens: 610000 } } }] });
  if (m.type === 'kb_gamestats') {
    const ser = (base, k) => Array.from({ length: 28 }, (_, i) => [`2026-11-${String(i + 1).padStart(2, '0')}`, Math.round((base + i * k + Math.sin(i) * base * 0.08) * 10) / 10]);
    return send({ type: 'kb_gamestats', universe_id: 1234567, has_key: true, errors: [], summary: { name: 'Obby Tycoon (demo)', checked: now(),
      latest: { at: now(), visits: 182400, playing: 37, favorites: 2210, up: 940, down: 118 }, visits_week: 9100, like_ratio: 88.8,
      metrics: { DailyActiveUsers: { label: 'Daily players', unit: '', this_week: 1310, last_week: 1150, change_pct: 13.9, series: ser(1000, 12) },
        ForwardD1Retention: { label: 'Day-1 retention', unit: '%', this_week: 24.1, last_week: 21.7, change_pct: 11.1, series: ser(20, 0.15) },
        AverageSessionLengthMinutes: { label: 'Avg session', unit: 'min', this_week: 14.2, last_week: 14.9, change_pct: -4.7, series: ser(15, -0.03) } },
      markers: [{ at: now() - 9 * 86400, text: 'Plan finished: daily reward streak (demo)', basis: 'daily players', before: 1120, after: 1290, days_after: 9 }] } });
  }
  if (m.type === 'kb_digest') return send({ type: 'kb_digest', title: '📰 Weekly digest · Nov 23–Nov 30', sections: [
    ['✅ Done', ['14 tasks finished in the last 7 days.', '• **Scripter**: coin saving; daily rewards; shop remotes (+2 more)', '• **UI Builder**: shop screen; reward popup']],
    ['🛠️ Work and cost', ['61 helper jobs (▲ 12% vs the week before); 4 failed (7%) (▼ 43% vs the week before); you corrected them 2 times.', '540,000 tokens used, about 8,852 per job (▼ 11% vs the week before).']],
    ['🧠 Learned', ['2 new rules, 0 fixed, 0 retired; 2 rules in force.', 'The Library gained 57 pages.', '3 playtests recorded.']],
    ['📈 Obby Tycoon (real players)', ['+9,100 visits this week; 37 playing at the last check.', 'Daily players: 1310 (▲ 13.9%)']],
    ['⏳ Waiting on you', ['🧭 A plan is waiting for your approval: Add a pet shop']]] });
  if (m.type === 'kb_recordings') return send({ type: 'kb_recordings', items: [], problem: '', enabled: true, windows: true });
  if (m.type === 'kb_dups') return send({ type: 'kb_dups', groups: [], stale: [] });
  if (m.type === 'kb_backups') return send({ type: 'kb_backups', items: [] });
  send({ type: 'note', agent: 'librarian', text: 'Demo: on your PC this changes your real library' });
}
// in the demo, helpers visit the Library now and then so you can see it come alive
export function demoKbVisits() {
  const who = ['scout', 'scripter', 'librarian', 'gamepass'], kinds = ['read', 'add', 'search', 'update'];
  let i = 0;
  return setInterval(() => { const e = kbEntries[i % kbEntries.length];
    emit && emit({ type: 'kb_activity', agent: who[i % who.length], kind: kinds[i % kinds.length], ref: e.id, book: e.book_id, text: e.title + ' (demo)', at: now() }); i++; }, 7000);
}

// ---- 📊 Dashboard demo: a SAMPLE study. Text facts quote real public guides (linked); pictures are placeholders. ----
const D = (() => {
  const now = Date.now() / 1000, gid = 'u10765288803';
  const moments = { spawn: 'Spawn / first look', first_prompt: 'First prompt or hint', first_action: 'First action', first_reward: 'First reward', loop_repeat: 'Loop repeats', shop_open: 'Opening a shop', cant_afford: 'Not enough currency', first_upgrade: 'First upgrade', new_area: 'New area unlocked', rebirth: 'Rebirth / prestige', daily_reward: 'Daily / return reward', social_prompt: 'Social prompt', event: 'Event / limited-time', other: 'Other' };
  const areas = { onboarding: 'Onboarding & core loop', progression: 'Progression & economy', ui: 'UI & interaction', models: 'Models & world design', social: 'Multiplayer & return incentives', monetization: 'Monetization' };
  const sources = { live_playtest: 'Live playtest', user_recording: 'Your recording', public_footage: 'Public footage', documentation: 'Wiki / docs', roblox_data: 'Roblox public data' };
  const roles = { ui: 'UI Designer', scripter: 'Scripter', builder: 'Builder', modeler: 'Modeler', vfx: 'VFX & Animation', planner: 'Planner', sound: 'Sound Designer' };
  const ev = (id, kind, caption, url, src, extra = {}) => ({ id, game_id: gid, kind, caption, url, source_kind: src, source_title: extra.title || '', source_url: url, label: sources[src], device: extra.device || 'unknown', t: extra.t ?? null, notes: extra.notes || [], src: kind === 'text' ? '' : shot(extra.shot || caption.slice(0, 28), extra.color || '#f59e0b'), link: url });
  const E = [
    ev('e_eggs', 'text', 'Eggs by zone with HP ranges: Forest 2-30, Desert 60-200, Snowy 800-5K, Candy 15K-90K, Swamp 300K-3M, Ocean 8M-60M', 'https://www.eldorado.gg/blog/break-and-steal-an-egg/break-and-steal-an-egg-eggs-list/', 'documentation', { title: 'Eldorado: complete egg list' }),
    ev('e_loop', 'text', 'Progression loop described as: train, break, steal, escape, deposit, upgrade', 'https://roonby.com/?p=148512', 'documentation', { title: 'Roonby progression guide' }),
    ev('e_trails', 'text', 'Trails multiply treadmill speed: White starts at 2x for $500, Moonlight ends at a 10k boost', 'https://bloxodes.com/wiki/break-and-steal-an-egg', 'documentation', { title: 'Bloxodes wiki' }),
    ev('e_ccu', 'text', 'Peak CCU 1.3M, 238.4M visits, 94 developer products, 0 game passes (tracker snapshot)', 'https://www.rotrends.com/game/10765288803/Break-and-Steal-an-Egg', 'documentation', { title: 'RoTrends tracker' }),
    ev('e_img_shop', 'image', 'DEMO placeholder: a real run saves the wiki\'s shop screenshot here', 'https://bloxodes.com/wiki/break-and-steal-an-egg', 'documentation', { title: 'Bloxodes wiki', shot: 'shop screen (placeholder)', notes: [{ x: .62, y: .4, w: .3, h: .22, label: 'price + rarity colour' }, { x: .03, y: .12, w: .18, h: .12, label: 'close button' }] }),
    ev('e_img_egg', 'image', 'DEMO placeholder: a real run saves the egg/pet pictures from the egg list', 'https://www.eldorado.gg/blog/break-and-steal-an-egg/break-and-steal-an-egg-eggs-list/', 'documentation', { title: 'Eldorado: complete egg list', shot: 'egg HP bar (placeholder)', color: '#a855f7', notes: [{ x: .35, y: .38, w: .3, h: .3, label: 'HP shown on the egg' }] }),
  ];
  const step = (seq, moment, sees, action, response, unlocks, evid, extra = {}) => ({ id: 'j' + seq, game_id: gid, analysis_id: 'a1', seq, moment, sees, action, response, unlocks, elapsed: extra.elapsed || '', unclear: extra.unclear || '', device: 'unknown', evidence: evid, source_id: '' });
  const steps = [
    step(1, 'spawn', 'Your pen in the base; biomes beyond it', 'Walk toward the first biome', 'Eggs sit in the Forest zone', 'The Forest eggs (2-30 HP)', ['e_eggs'], { unclear: 'Whether a prompt or arrow points to the Forest (no screenshot of spawn yet)' }),
    step(2, 'first_action', 'A low-HP Forest egg', 'Hit it with the pickaxe', 'Egg HP drops, it breaks and reveals a pet', 'Carry the pet home', ['e_eggs', 'e_img_egg']),
    step(3, 'first_reward', 'A pet you\'re carrying', 'Run back and deposit it in your pen', 'The pet earns money in your pen', 'Money for upgrades', ['e_loop']),
    step(4, 'first_upgrade', 'Trails for sale', 'Buy the first trail ($500)', 'Treadmill speed is multiplied 2x', 'Faster runs to harder biomes', ['e_trails', 'e_img_shop'], { unclear: 'What the shop shows when you can\'t afford it' }),
  ];
  const F = (id, area, moment, title, observed, result, evidence, more = {}) => ({ id, game_id: gid, analysis_id: 'a1', area, moment, title, observed, result, evidence, question: more.q || '', device: 'unknown', interpretation: more.means || '', uncertainty: more.unsure || '', resolve: more.resolve || '', idea: more.idea || '', role: more.role || '', evaluate: more.test || '', status: evidence.length ? 'observed' : 'inferred', mechanics: more.mech || [], kb_id: 'K-demo', created: now, game_name: 'Break and Steal an Egg (DEMO sample)', genre: 'Simulation' });
  const findings = [
    F('f1', 'progression', 'loop_repeat', 'Egg HP climbs ~10x per zone', 'Guides list egg HP ranges per zone: Forest 2-30 up to Ocean 8M-60M', 'Each new zone needs a much stronger setup', ['e_eggs'],
      { q: 'How fast does difficulty ramp between zones?', means: 'Zones act as hard gates; HP is the visible number that says "come back stronger".', unsure: 'Exact HP per egg and whether HP scales per server', resolve: 'A recording that shows the HP bar on one egg in each zone', idea: 'Show the next zone\'s egg HP on a sign at its entrance so players know their target', role: 'builder', test: 'Players reach zone 2 in a playtest without asking where to go', mech: ['egg-break', 'zone-gates'] }),
    F('f2', 'onboarding', 'first_reward', 'Break → carry → deposit is the core loop', 'Guides describe train, break, steal, escape, deposit, upgrade', 'The reward only pays out after you bring the pet home', ['e_loop', 'e_eggs'],
      { q: 'What is the first meaningful reward and how long does it take?', means: 'Making the player carry the reward creates a short risky trip every loop.', unsure: 'Time to first deposit is unknown', resolve: 'A first-session recording with a timer from spawn to first deposit', idea: 'Original loop: crack a crystal, carry the shard home before it melts', role: 'scripter', test: 'New players finish the first loop in under 60 s', mech: ['carry-home'] }),
    F('f3', 'ui', 'shop_open', 'Trail shop sells speed multipliers', 'Trails multiply treadmill speed; first one 2x for $500, last one a 10k boost', 'Players buy speed to reach farther biomes', ['e_trails', 'e_img_shop'],
      { q: 'How does the shop communicate value?', means: 'A single number (the multiplier) makes upgrades easy to compare.', unsure: 'Screen layout, how rarity colours are used, what happens without enough money', resolve: 'Screenshots of the trail shop open, with and without enough money', idea: 'Phone-first shop that shows "×2 speed" big and the price small, with a clear "need $120 more" state', role: 'ui', test: '5 testers can say which trail is best value in under 5 s', mech: ['speed-upgrade'] }),
    F('f4', 'monetization', 'other', '94 developer products, no game passes', 'A tracker lists 94 developer products and 0 game passes', '', ['e_ccu'],
      { means: 'Revenue comes from repeatable purchases (boosts, eggs) rather than one-time perks.', unsure: 'Which products sell; prices', resolve: 'Roblox public data on product prices (the analysis reads it on your PC)', idea: 'Start with 3 repeatable boosts instead of permanent passes', role: 'planner', test: 'Compare purchase rate of a boost vs a pass in an A/B week' }),
  ];
  const game = { id: gid, name: 'Break and Steal an Egg (DEMO sample)', universe_id: 10765288803, place_id: null, url: 'https://www.rotrends.com/game/10765288803/Break-and-Steal-an-Egg', genre: 'Simulation', tags: [],
    ccu: 1300000, ccu_source: 'DEMO: peak CCU from the RoTrends tracker (a real run reads Roblox live)', ccu_at: now - 3600, ai_evidence: [], kb_book: '', updated: now, findings: findings.length, evidence: E.length, steps: steps.length, open_questions: 1 };
  const questions = [{ id: 'q1', game_id: gid, text: 'What happens when the player closes the first reward popup?', status: 'open', answer: 'The saved evidence (guides) never shows the popup. Next recording: capture the first deposit and the screen right after it.', finding_id: '', by: 'demo', created: now, updated: now }];
  const view = { type: 'dash_game', game, analyses: [], steps, findings, evidence: E, questions,
    sources: [{ kind: 'documentation', title: 'Eldorado egg list', url: E[0].url }, { kind: 'documentation', title: 'Roonby guide', url: E[1].url }, { kind: 'documentation', title: 'Bloxodes wiki', url: E[2].url }, { kind: 'documentation', title: 'RoTrends', url: E[3].url }],
    coverage: { journey: ['spawn', 'first_action', 'first_reward', 'first_upgrade', 'loop_repeat', 'shop_open'], journey_missing: ['cant_afford'], areas: ['onboarding', 'progression', 'ui', 'monetization'], findings: 4, with_evidence: 4, observed: 4, unknowns: 4, actionable: 4 },
    old: { score: { journey_mentions: ['loop', 'shop_open'].slice(0, 2), findings: 5, with_screenshot: 0, with_any_source: 5, unknowns: 2, briefs: 0, steps: 0 }, entries: [{ id: 'K1', title: 'Break and Steal an Egg: how it plays', kind: 'note' }, { id: 'K2', title: 'Break and Steal an Egg: why it took off', kind: 'note' }] } };
  return { gid, game, view, moments, areas, sources, roles, ideas: [], briefs: [], jobs: [], questions };
})();
function demoDash(m, emit) {
  const state = () => emit({ type: 'dash_state', games: [D.game], jobs: D.jobs, ideas: D.ideas, briefs: D.briefs, questions: D.questions, moments: D.moments, areas: D.areas, source_kinds: D.sources, roles: D.roles });
  switch (m.type) {
    case 'dash_state': state(); break;
    case 'dash_refs': emit({ type: 'dash_refs', ready: false, busy: false, stats: {}, total: 0, results: [], query: '', msg: 'DEMO: the reference library (12k Roblox UI/VFX refs + 2k CC0 sounds) downloads on your PC from Setup → Reference library.' }); break;
    case 'dash_game': emit(JSON.parse(JSON.stringify(D.view))); break;
    case 'dash_mygames': emit({ type: 'dash_mygames', games: [{ slug: 'main', name: 'Demo Obby Tycoon', active: true, plan: 'pending', open: 0, universe_id: 1, stats: { latest: { playing: 212 }, visits_week: 18400, like_ratio: 91.2, checked: Date.now() / 1000 - 1800, has_analytics: true, markers: [{ text: 'Update: daily rewards', basis: 'daily players', before: 820, after: 1010 }],
      metrics: { ForwardD1Retention: { label: 'D1 retention', unit: '%', this_week: 24.1, change_pct: 6.2 }, AverageSessionLengthMinutes: { label: 'Session length', unit: ' min', this_week: 14.8, change_pct: -2.1 }, DailyActiveUsers: { label: 'Daily players', unit: '', this_week: 1010, change_pct: 23.2 } } } },
      { slug: 'fishing', name: 'Fishing Sim', active: false, plan: 'done', open: 2, universe_id: 0, stats: null }] }); break;
    case 'dash_shortlist': emit({ type: 'dash_shortlist', at: Date.now() / 1000, error: 'DEMO: on your PC this reads Roblox\'s live "top playing now" chart', rows: [{ name: 'Break and Steal an Egg', ccu: 1300000, genre: 'Simulation', url: 'https://www.roblox.com/games/demo', ai: 'K-ai', ccu_source: 'DEMO' }] }); break;
    case 'dash_compare': emit({ type: 'dash_compare', moment: m.moment, rows: D.view.steps.some(s => s.moment === m.moment) || D.view.findings.some(f => f.moment === m.moment) ? [{ game: D.game, steps: D.view.steps.filter(s => s.moment === m.moment), findings: D.view.findings.filter(f => f.moment === m.moment), evidence: D.view.evidence.filter(e => D.view.findings.some(f => f.moment === m.moment && f.evidence.includes(e.id)) || D.view.steps.some(s => s.moment === m.moment && s.evidence.includes(e.id))) }] : [] }); break;
    case 'dash_pin': { let i = D.ideas.find(x => x.id === m.idea); if (!i) { i = { id: 'i' + Date.now(), title: m.title || 'New idea', note: '', pins: [] }; D.ideas.unshift(i); } if (!i.pins.includes(m.finding)) i.pins.push(m.finding); state(); emit({ type: 'note', text: '📌 Pinned to the idea.' }); break; }
    case 'dash_idea': D.ideas.unshift({ id: 'i' + Date.now(), title: m.title, note: m.note, pins: [] }); state(); break;
    case 'dash_brief': { const fs = D.view.findings.filter(f => (m.findings || []).includes(f.id)); if (!fs.length) break;
      const role = { ui: 'ui', scripter: 'scripter', builder: 'builder' }[m.kind];
      const steps = D.view.steps.filter(s => fs.some(f => f.moment === s.moment || f.evidence.some(e => s.evidence.includes(e))));
      const evs = D.view.evidence.filter(e => fs.some(f => f.evidence.includes(e.id)));
      const body = [`# ${m.kind === 'ui' ? 'UI' : m.kind === 'scripter' ? 'Scripter' : 'Builder'} brief: ${fs[0].title}`, '', 'Studied in: Break and Steal an Egg (DEMO sample). Build an ORIGINAL version for our game.', '', '## What we observed', ...fs.map(f => `- **${f.title}**: ${f.observed} → ${f.result}`),
        ...(m.kind === 'ui' ? ['', '## Interaction sequence', ...steps.map(s => `${s.seq}. Sees: ${s.sees} → does: ${s.action} → game: ${s.response}`)] : []),
        '', '## Evidence', ...evs.map(e => `- [${e.id}] ${e.label}: ${e.caption} ${e.url}`), '', '## Acceptance tests', ...fs.map(f => `- ${f.evaluate}`), '', '## Still unknown', ...fs.map(f => `- ${f.resolve}`)].join('\n');
      const b = { id: 'b' + Date.now(), kind: m.kind, role, title: body.split('\n')[0].slice(2), body, kb_id: 'K-brief-' + D.briefs.length, status: 'new', findings: m.findings, created: Date.now() / 1000 };
      D.briefs.unshift(b); state(); emit({ type: 'dash_brief', brief: b, kb_id: b.kb_id }); break; }
    case 'dash_brief_get': { const b = D.briefs.find(x => x.id === m.id); if (b) emit({ type: 'dash_brief', brief: b, kb_id: b.kb_id }); break; }
    case 'dash_brief_send': { const b = D.briefs.find(x => x.id === m.id); if (b) b.status = 'sent to Planner'; state(); emit({ type: 'note', text: '📝 Sent to the Planner (demo).' }); break; }
    case 'dash_ask': D.questions.unshift({ id: 'q' + Date.now(), game_id: D.gid, text: m.text, status: 'open', answer: '' }); D.view.questions = D.questions; emit({ type: 'note', text: '❓ Demo: on your PC the Scout checks the evidence for that.' }); state(); emit(JSON.parse(JSON.stringify(D.view))); break;
    case 'dash_analyze': case 'dash_recording': emit({ type: 'note', text: '🔭 Demo: on your PC this starts a real study.' }); break;
  }
}
