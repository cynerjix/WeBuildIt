// guide.js - "Your first game": one small step at a time, and the app checks every step itself (guide.py).
// Texts are for someone who never made a game. One action per line, the words on the buttons are Studio's own.
const LINKS = { studio: 'https://create.roblox.com/', rokit: 'https://github.com/rojo-rbx/rokit/releases/latest', claude: 'https://claude.com/pricing' };
const IDEAS = [
  ['🌱', 'Tiny Garden', 'Plant seeds, wait for them to grow, sell the vegetables and buy better seeds and more garden plots. Bright and cartoony.'],
  ['🗼', 'Sky Climb', 'Jump up a tower of floating platforms with 10 checkpoints. Coins on the way buy fun trails. Fall down and you start at your last checkpoint.'],
  ['🐾', 'Pet Pond', 'Collect coins around a pond, open eggs to hatch pets, and pets collect coins for you. Two areas, the second one opens with coins.'],
  ['📦', 'Delivery Dash', 'Pick up boxes and run them to the right house before the time is up. Earn money for faster shoes and a bigger backpack.'],
];
// a small drawing of a Studio window; the glowing part is where to click
const win = (bar, body, side = '') => `<div class="gpic" aria-hidden="true"><div class="gbar"><i></i><i></i><i></i>${bar}</div><div class="gbody">${side}<div class="gview">${body}</div></div></div>`;
const hot = (t, n = '') => `<span class="ghot">${n ? `<b>${n}</b>` : ''}${t}</span>`;
const tabs = on => ['Home', 'Model', 'UI', 'Script', 'Plugins'].map(t => t === on ? hot(t, '2') : `<span>${t}</span>`).join('');
const PIC = {
  claude: `<div class="gpic term" aria-hidden="true"><div class="gbar"><i></i><i></i><i></i><span>A black window</span></div><pre>Installing Claude Code...\n██████████░░░  80%\n\n<em>Wait until it stops moving.</em></pre></div>`,
  rokit: `<div class="gpic term" aria-hidden="true"><div class="gbar"><i></i><i></i><i></i><span>A black window</span></div><pre>Installing Rokit...\n████████░░░░░  60%\n\n<em>Wait until it stops moving.</em></pre></div>`,
  login: `<div class="gpic term" aria-hidden="true"><div class="gbar"><i></i><i></i><i></i><span>A black window</span></div><pre>&gt; ${hot('/login', '2')}  <em>type this, press Enter</em>\n\nYour browser opens. ${hot('Allow', '3')}\n\nLogin successful</pre></div>`,
  studio: win('<span>create.roblox.com</span>', `${hot('Download Studio', '1')}<small>then open the file you downloaded</small>`),
  tools: `<div class="gpic term" aria-hidden="true"><div class="gbar"><i></i><i></i><i></i><span>A black window</span></div><pre>Trust rojo-rbx/rojo? ${hot('y', '2')}\nTrust JohnnyMorganz/StyLua? ${hot('y', '')}\n\n<em>Type y and press Enter each time.</em></pre></div>`,
  link: win(`<span>Home</span><span>Model</span><span class="gsp"></span>${hot('Assistant', '2')}`, `<div class="gmenu"><span>${hot('⋯', '3')} › ${hot('Manage MCP Servers', '3')}</span><span class="gtog">Enable Studio as MCP server ${hot('<u></u>', '4')}</span></div>`),
  place: win(`${hot('File', '3')}<span>Edit</span><span>View</span>`, `<div class="gcards">${hot('New Experience', '1')}<span>${hot('Baseplate', '2')}</span></div><div class="gmenu"><span>${hot('Save to Roblox', '3')}</span></div>`),
  sync: win(tabs('Plugins'), `<div class="gmenu"><span>${hot('Rojo', '3')}</span><span class="gbtn">${hot('Connect', '4')}</span></div>`),
  test: win('<span>Home</span><span>Model</span>', '<div class="gblock"><span>It works!</span></div>'),
  plan: `<div class="gpic flow" aria-hidden="true"><span>💡<b>Your idea</b></span><i>→</i><span>🧭<b>Planner writes a plan</b></span><i>→</i><span class="ghot">👍<b>You say yes</b></span><i>→</i><span>🧱<b>Helpers build</b></span></div>`,
};
const STEPS = [
  { id: 'claude', part: 'Get ready', name: 'Install Claude', title: 'Install the brain of your helpers', why: 'Your helpers think with Claude Code, a free program. It uses your own Claude account.',
    act: ['claude_cli', 'Install it for me'], again: 'Install again', do: ['Press the button. A black window opens and installs it.', 'Wait until the window stops moving, then close it.'],
    help: ['Windows asks for permission? Say yes.', 'Nothing opens? Look behind this window, or restart the app and press the button again.', 'Still not found after a minute? Close the app, start it again with start.bat, and this step checks itself.'] },
  { id: 'login', part: 'Get ready', name: 'Sign in', title: 'Sign in to Claude', why: `Your helpers work on your Claude plan. You need a paid one (<a href="${LINKS.claude}" target="_blank" rel="noopener">see plans</a>).`,
    act: ['claude_login', 'Open sign-in'], again: 'Open it again', do: ['Press the button. A black window opens.', 'It asks how to sign in: pick your Claude account. (No question? Type <code>/login</code> and press Enter.)', 'Your browser opens: press Allow. Then close the black window.'],
    help: ['It asks for a colour theme first? Press Enter.', 'No browser? Copy the link from the black window into your browser.', 'It wants a code? Copy it from the browser page and paste it into the black window (right-click pastes).'] },
  { id: 'studio', part: 'Get ready', name: 'Roblox Studio', title: 'Install Roblox Studio', why: 'Studio is the free Roblox program where your game lives. The helpers build inside it.',
    url: [LINKS.studio, 'Open the download page'], do: ['Press the button and download Roblox Studio.', 'Open the downloaded file and wait.', 'Start Studio once and sign in with your Roblox account.'],
    help: ['Already have Studio, but this step stays open? Start Studio once and let it update.', 'No Roblox account yet? Make one at roblox.com first.'] },
  { id: 'tools', part: 'Get ready', name: 'Tools', title: 'Install the small tools', why: 'They carry the code your helpers write into Studio, and check it for mistakes.', do: [], help: [] },   // text depends on what is there
  { id: 'link', part: 'Get ready', name: 'Connect Studio', title: 'Let the helpers into Studio', why: 'Two switches: one in this app, one in Studio. Only programs on your own computer can use it.',
    act: ['studio_mcp', 'Switch it on in this app'], again: 'Do it again', do: ['Press the button.', 'In Studio, click <b>Assistant</b> at the top right.', 'Click <b>⋯</b> and then <b>Manage MCP Servers</b>.', 'Turn on <b>Enable Studio as MCP server</b>.'],
    note: 'I can check your Studio switch in step 7, once a place is open.', help: ['No Assistant button? Open any place first (New Experience › Baseplate), then look at the top right again.', 'No Manage MCP Servers? Close Studio and open it again so it updates.'] },
  { id: 'game', part: 'Make your game', name: 'Your game', title: 'What is your game?', why: 'Small is best for a first game: one place, one thing to do again and again, one reason to come back.', do: [], help: ['You can change everything later. The name too.', 'Think of one sentence: “You ___ to get ___, and buy ___.”'] },
  { id: 'place', part: 'Make your game', name: 'Make the place', title: 'Make an empty place in Studio', why: 'A place is the empty world your helpers fill.', do: ['In Studio, click <b>New Experience</b>.', 'Pick <b>Baseplate</b>.', 'Click <b>File › Save to Roblox</b>.', 'Give it your game\'s name and press <b>Create</b> or <b>Save</b>.', 'Keep Studio open.'],
    note: 'Saving does not publish it. Nobody can play it until you decide so.', help: ['“Studio isn\'t answering”? Do step 5 again: the switch in Studio has to be on.', 'Several places open? Close the other Studio windows.', 'Studio is thinking? A first answer can take a minute.'] },
  { id: 'sync', part: 'Make your game', name: 'Connect the code', title: 'Connect the code', why: 'From now on, code your helpers write appears in Studio by itself.', act: ['rojo_serve', 'Start the sync'], again: 'Start it again',
    do: ['Press the button.', 'In Studio, click the <b>Plugins</b> tab.', 'Click <b>Rojo</b>. A small window opens.', 'Press <b>Connect</b>. Say yes if it lists changes.'],
    help: ['No Rojo in the Plugins tab? Close Studio, open your place again, and look once more.', 'Rojo says it can\'t connect? Press “Start it again” here, then Connect.', 'You do this step each time you open Studio.'] },
  { id: 'test', part: 'Make your game', name: 'Test it', title: 'Try it: a gold block', why: 'This proves everything works, without using your Claude plan.', act: ['block_on', 'Put a gold block in my place'], again: 'Do it again', do: ['Press the button.', 'Look at Studio. Do you see a big gold block that says “It works!”?'],
    help: ['Can\'t see it? Zoom out in Studio with the mouse wheel, or press the button again: it appears in front of the camera.', 'Is a playtest running? Press Stop in Studio first.'] },
  { id: 'plan', part: 'Make your game', name: 'Start building', title: 'Give your idea to the Planner', why: 'The Planner writes a plan. <b>Nothing is built until you say yes to it.</b>', act: ['plan', 'Send my idea'], do: ['Read your idea once more and change what you like.', 'Press the button. The plan takes a few minutes.'],
    note: 'This is the first step that uses your Claude plan.', help: ['The Planner asks something? Your answer buttons pop up on the left.', 'It says you\'ve hit a limit? Wait until your Claude plan resets, your idea is saved.'] },
];

export function createGuide({ esc, send, demo, toast, isHost, onTour, onPlan, openPanel }) {
  const el = document.createElement('div');
  el.id = 'guide'; el.className = 'hidden'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', 'gTitle');
  document.body.append(el);
  let at = 'hello', st = null, busy = '', note = null, timer = 0, waiting = false, wasOk = {}, draft = { name: '', idea: '' }, back = null, help = false, blockShown = false, pressed = {}, last = '';
  const fake = {};      // demo: every button "works"
  const i = () => STEPS.findIndex(s => s.id === at), ok = id => !!st?.steps?.[id]?.ok;
  const firstOpen = () => STEPS.find(s => !ok(s.id))?.id || 'end';

  function ask() {
    if (el.classList.contains('hidden')) return;
    if (demo()) { got(demoState()); return; }
    if (waiting) return;
    waiting = true; send({ type: 'guide_get', step: at }); setTimeout(() => { waiting = false; }, 45000);
  }
  function tick() { clearInterval(timer); timer = setInterval(() => { if (i() >= 0 && !ok(at) && !document.hidden) ask(); }, 3500); }
  function demoState() {
    const steps = {}; for (const s of STEPS) steps[s.id] = { ok: !!fake[s.id], msg: fake[s.id] ? 'Done (demo).' : 'Demo: press the button to see what happens.', rokit: true, rojo: false };
    return { steps, saved: st?.saved || {}, games: [], win: true };
  }
  function doIt(what, more = {}) {
    if (busy) return;
    note = null; pressed[what] = true;
    if (demo()) { fake[at] = true; note = { ok: true, text: 'Demo: on your computer this really happens.' }; if (what === 'block_on') { fake.test = false; blockShown = true; } got(demoState()); if (what === 'game') go('place'); return; }
    busy = what; paint(); send({ type: 'guide_do', do: what, step: at, ...more });
    setTimeout(() => { if (busy === what) { busy = ''; paint(); } }, 60000);
  }
  function save(x) { if (!demo()) send({ type: 'guide_do', do: 'save', ...x }); }
  function go(id) { keep(); at = id; note = null; help = false; blockShown = false; save({ step: id }); paint(true); ask(); }
  function keep() { const n = el.querySelector('#gName'), d = el.querySelector('#gIdea'); if (n) draft.name = n.value; if (d) draft.idea = d.value; }

  function got(m) {      // a fresh check result
    waiting = false;
    const first = !st, t0 = st?.steps?.tools, t1 = m.steps.tools; st = m;
    if (t0 && (t0.rokit !== t1.rokit || t0.rojo !== t1.rojo)) note = null;      // next small tool: the last message is old
    if (first) { draft.idea ||= m.saved?.idea || ''; for (const s of STEPS) wasOk[s.id] = ok(s.id); }
    if (i() >= 0 && ok(at) && !wasOk[at]) { note = { ok: true, text: st.steps[at].msg }; wasOk[at] = true; paint(false, true); return; }
    for (const s of STEPS) wasOk[s.id] = ok(s.id);
    if (!typing()) paint();
  }
  const typing = () => el.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName);
  function said(m) { busy = ''; note = { ok: m.ok, text: m.text }; if (pressed.block_on && m.ok && at === 'test' && !ok('test')) blockShown = /should be/.test(m.text); if (!typing()) paint(); }

  function toolsStep(s) {
    const t = st?.steps?.tools || {};
    if (!t.rokit && !t.rojo) return { ...s, pic: 'rokit', act: ['rokit_get', 'Install Rokit for me'], again: 'Install again', do: ['Rokit is a free installer for Roblox tools. Press the button.', 'Wait until the black window stops moving, then close it.'],
      help: ['Nothing opens? Look behind this window.', `It failed? Get it by hand from <a href="${LINKS.rokit}" target="_blank" rel="noopener">its download page</a>: on most PCs the zip with <b>windows-x86_64</b> in its name. Open it and double-click rokit.`] };
    if (!t.rojo) return { ...s, act: ['rokit', 'Install the tools'], again: 'Try again', do: ['Rokit is there. Now press this button.', 'A black window asks if you trust each tool. Type <code>y</code> and press Enter each time.', 'Close the window when it is done.'],
      help: ['Nothing to type? Wait, it is downloading.', 'It failed? Check your internet and press Try again.'] };
    return { ...s, pic: '', act: ['rojo_plugin', 'Add the Studio plugin'], again: 'Try again', do: ['Last one: press this button.', 'Is Studio open? Close it and open it again, so it finds the plugin.'], help: ['It failed? Close Studio first, then press Try again.'] };
  }
  function gameStep() {
    const old = (st?.games || []).filter(g => g.slug !== st?.saved?.game).slice(0, 6);
    return `<div class="gideas">${IDEAS.map((x, n) => `<button type="button" data-idea="${n}" ${draft.idea === x[2] ? 'class="on"' : ''}><b>${x[0]} ${esc(x[1])}</b><span>${esc(x[2].split('. ')[0])}.</span></button>`).join('')}</div>
      <label>Name<input id="gName" maxlength="60" value="${esc(draft.name)}" placeholder="e.g. Tiny Garden" autocomplete="off"></label>
      <label>Your idea, in your own words<textarea id="gIdea" rows="3" maxlength="2000" placeholder="You ___ to get ___, and buy ___.">${esc(draft.idea)}</textarea></label>
      <button type="button" class="gold gbig" data-make ${busy ? 'disabled' : ''}>${busy ? 'Making it…' : 'Make this game'}</button>
      ${old.length ? `<p class="gsmall">Or carry on with one you have: ${old.map(g => `<button type="button" class="glink" data-use="${esc(g.slug)}">${esc(g.name)}</button>`).join(' ')}</p>` : ''}`;
  }
  function hello() {
    const done = STEPS.filter(s => ok(s.id)).length;
    return `<div class="ghello"><div class="gwave">👋</div><h2 id="gTitle" tabindex="-1">Let's make your first game</h2>
      <p>10 small steps. I check every one, so you can't get it wrong. You can stop any time and carry on later.</p>
      <ul class="gneed"><li>💻 This computer, with Windows or Mac</li><li>🎮 A Roblox account (free)</li><li>🧠 A Claude account with a paid plan</li></ul>
      ${isHost() ? '' : '<p class="gwarn">You opened the app from another device. The windows I open appear on the computer where the app runs, so do these steps there.</p>'}
      <button type="button" class="gold gbig" data-start>${done ? `Continue (${done} of ${STEPS.length} done)` : 'Start'}</button>
      <p class="gsmall"><button type="button" class="glink" data-tour>Just show me around the app</button></p></div>`;
  }
  function end() {
    const left = STEPS.filter(s => !ok(s.id));
    if (left.length) return `<div class="ghello"><div class="gwave">🔧</div><h2 id="gTitle" tabindex="-1">Almost there</h2><p>You skipped ${left.length === 1 ? 'one step' : left.length + ' steps'}. Your helpers need ${left.length === 1 ? 'it' : 'them'} to build your game:</p>
      <div class="gleft">${left.map(s => `<button type="button" class="ghost" data-go="${s.id}">${STEPS.indexOf(s) + 1}. ${s.name}</button>`).join('')}</div><p class="gsmall"><button type="button" class="glink" data-finish>I'm sure, close the guide</button></p></div>`;
    return `<div class="ghello"><div class="gwave">🎉</div><h2 id="gTitle" tabindex="-1">Your first game has started</h2>
      <ol class="gnext"><li><b>Say yes to the plan.</b> It pops up when it is ready. Read it, then press Approve & build.</li>
        <li><b>Watch.</b> The helpers build in your Studio window. Leave it open.</li>
        <li><b>Play it.</b> When they are done, press <kbd>F5</kbd> in Studio. Press Stop to leave.</li>
        <li><b>Say what to change,</b> in normal words: “the coins are too small”.</li></ol>
      <div class="gtips"><p><b>Next time you open Studio:</b> open your place, then Plugins › Rojo › Connect.</p>
        <p><b>Made a mess?</b> Every job in Activity has an Undo button.</p>
        <p><b>Saving players' progress in tests:</b> in Studio, File › Experience Settings › Security › Enable Studio Access to API Services. Use it for a test game, not one with real players.</p></div>
      <button type="button" class="gold gbig" data-plan>Show me the plan</button></div>`;
  }
  function stepHtml() {
    let s = STEPS[i()]; if (s.id === 'tools' && !ok('tools')) s = toolsStep(s);
    const good = ok(s.id), r = st?.steps?.[s.id], n = i() + 1;
    const act = s.act && !good && !(s.id === 'test' && blockShown) ? `<button type="button" class="gold gbig" data-act="${s.act[0]}" ${busy ? 'disabled' : ''}>${busy ? 'Working…' : pressed[s.act[0]] ? s.again || s.act[1] : s.act[1]}</button>` : '';
    const url = s.url && !good ? `<a class="gold gbig" href="${s.url[0]}" target="_blank" rel="noopener">${s.url[1]} ↗</a>` : '';
    const idea = s.id === 'plan' && !good ? `<textarea id="gIdea" rows="5" maxlength="2000" aria-label="Your idea">${esc(draft.idea || st?.saved?.idea || '')}</textarea>` : '';
    const saw = s.id === 'test' && blockShown && !good ? `<div class="gyes"><button type="button" class="gold gbig" data-act="saw_block" ${busy ? 'disabled' : ''}>Yes, I see it!</button><button type="button" class="ghost" data-act="block_on">No, try again</button></div>` : '';
    const steps = good && s.id !== 'link' ? '' : `<ol class="gdo">${s.do.map(x => `<li>${x}</li>`).join('')}</ol>`;
    const wait = !st ? 'Checking…' : r?.msg || '';
    return `<p class="gpart">${s.part} · step ${n} of ${STEPS.length}</p><h2 id="gTitle" tabindex="-1">${s.title}</h2><p class="gwhy">${s.why}</p>
      ${s.id === 'game' ? (good ? '' : gameStep()) : steps + (good && s.id !== 'link' ? '' : PIC[s.pic ?? s.id] || '') + idea + act + url + saw}
      ${s.note && !good ? `<p class="gsmall">${s.note}</p>` : s.id === 'link' && good ? `<p class="gsmall">${s.note}</p>` : ''}
      ${note && !(good && note.ok) ? `<p class="gmsg ${note.ok ? '' : 'bad'}">${esc(note.text)}</p>` : ''}
      <div class="gstate ${good ? 'ok' : ''}" role="status"><span class="gico">${good ? '✅' : '<i class="gspin"></i>'}</span><span>${good ? `${s.id === 'link' ? '<b>This app is ready.</b> Now do 2 to 4 in Studio, then press Next.' : `<b>Done.</b> ${esc(wait)}`}` : esc(wait)}</span></div>
      ${s.help.length && !good ? `<details class="ghelp" ${help ? 'open' : ''}><summary>Stuck? Try this</summary><ul>${s.help.map(x => `<li>${x}</li>`).join('')}</ul></details>` : ''}`;
  }
  function paint(focus = false, cheer = false) {
    const n = i(), inside = n >= 0, y = el.querySelector('.gmain')?.scrollTop || 0;
    keep(); if (st) help = el.querySelector('.ghelp')?.open ?? help;
    const rail = STEPS.map((s, k) => `${k === 0 || STEPS[k - 1].part !== s.part ? `<li class="gsec">${s.part}</li>` : ''}<li><button type="button" data-go="${s.id}" class="${s.id === at ? 'on' : ''} ${ok(s.id) ? 'ok' : ''}" ${s.id === at ? 'aria-current="step"' : ''}><i>${ok(s.id) ? '✓' : k + 1}</i>${s.name}</button></li>`).join('');
    const html = `<div class="gcard ${cheer ? 'cheer' : ''}"><button type="button" class="x gx" data-close aria-label="Close, carry on later">✕</button>
      ${inside ? `<ol class="grail">${rail}</ol>` : ''}
      <div class="gright"><div class="gprog" aria-hidden="true"><i style="width:${Math.round(100 * STEPS.filter(s => ok(s.id)).length / STEPS.length)}%"></i></div>
        <div class="gmain">${at === 'hello' ? hello() : at === 'end' ? end() : stepHtml()}</div>
        ${inside ? `<div class="gfoot"><button type="button" class="ghost" data-back>Back</button><span class="grow"></span>${ok(at) ? '' : '<button type="button" class="glink" data-next>Skip this step</button>'}<button type="button" class="gold" data-next ${ok(at) ? '' : 'disabled'}>${n === STEPS.length - 1 ? 'Finish' : 'Next'}</button></div>` : ''}</div></div>`;
    if (html === last && !focus && !cheer) return;      // nothing new: leave the buttons alone, someone may be pressing one
    const a = document.activeElement, was = el.contains(a) && a.tagName === 'BUTTON' && [...a.attributes].find(x => x.name.startsWith('data-'));
    last = html; el.innerHTML = html;
    if (was && !focus && !cheer) (el.querySelector(`button[${was.name}="${CSS.escape(was.value)}"]`) || el.querySelector('#gTitle'))?.focus({ preventScroll: true });
    const m = el.querySelector('.gmain'); if (focus) { m.scrollTop = 0; el.querySelector('#gTitle')?.focus({ preventScroll: true }); } else m.scrollTop = y;
    if (cheer) el.querySelector('.gfoot .gold')?.focus();
  }
  el.addEventListener('click', e => {
    const b = e.target.closest('button,a'); if (!b) { if (e.target === el) close(); return; }
    const d = b.dataset;
    if ('close' in d) return close();
    if ('tour' in d) { close(); onTour(); return; }
    if ('start' in d) return go(firstOpen());
    if ('plan' in d) { save({ done: true, open: false, step: 'end' }); hide(); onPlan(); return; }
    if ('finish' in d) { save({ done: true, open: false, step: 'end' }); hide(); return; }
    if (d.go) return go(d.go);
    if ('back' in d) return go(i() > 0 ? STEPS[i() - 1].id : 'hello');
    if ('next' in d) { if (at === 'test' && blockShown && !demo()) send({ type: 'guide_do', do: 'block_off', step: at }); return go(i() < STEPS.length - 1 ? STEPS[i() + 1].id : 'end'); }
    if (d.idea) { keep(); const x = IDEAS[d.idea]; draft.idea = x[2]; if (!draft.name || IDEAS.some(z => z[1] === draft.name)) draft.name = x[1]; el.querySelector('#gName').value = draft.name; el.querySelector('#gIdea').value = draft.idea; paint(); return; }
    if ('make' in d) { keep(); if (!draft.name.trim()) { note = { ok: false, text: 'Give your game a name first.' }; paint(); el.querySelector('#gName').focus(); return; }
      if (draft.idea.trim().length < 8) { note = { ok: false, text: 'Pick an idea above, or write one or two sentences.' }; paint(); el.querySelector('#gIdea').focus(); return; }
      return doIt('game', { name: draft.name.trim(), idea: draft.idea.trim() }); }
    if (d.use) return doIt('game_use', { slug: d.use });
    if (d.act) { keep(); return doIt(d.act, d.act === 'plan' ? { idea: draft.idea } : {}); }
  });
  el.addEventListener('keydown', e => {
    if (e.key === 'Escape') { e.stopPropagation(); close(); return; }
    if (e.key !== 'Tab') return;      // stay inside
    const f = [...el.querySelectorAll('button:not([disabled]),a[href],input,textarea,summary')].filter(x => x.getClientRects().length), a = document.activeElement;
    if (e.shiftKey && (a === f[0] || !f.includes(a))) { e.preventDefault(); f.at(-1).focus(); } else if (!e.shiftKey && a === f.at(-1)) { e.preventDefault(); f[0].focus(); }
  });
  function hide() { clearInterval(timer); el.classList.add('hidden'); back?.focus?.(); }
  function close() { keep(); save({ open: false }); hide(); if (at !== 'hello' && at !== 'end') toast('Saved. Carry on any time with 🚀 First game in the menu.'); }
  function open(step) {
    if (el.classList.contains('hidden')) back = document.activeElement;
    at = step && (STEPS.some(s => s.id === step) || step === 'end') ? step : 'hello';
    el.classList.remove('hidden'); save({ open: true }); paint(true); ask(); tick();
  }
  return { open, got, said, isOpen: () => !el.classList.contains('hidden') };
}
