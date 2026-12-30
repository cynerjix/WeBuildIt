// join.js - the page behind an invite link. The secret sits after the # so it never reaches a server log; it is wiped from the address bar right away.
const box = document.getElementById('box');
const secret = location.hash.slice(1);
history.replaceState(null, '', '/join');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const COLORS = ['#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6'];
const NAMES = { viewer: 'Viewer', reviewer: 'Reviewer', editor: 'Editor' };
const pc = () => (/iPhone|iPad/.test(navigator.userAgent) ? 'iPhone or iPad' : /Android/.test(navigator.userAgent) ? 'Android phone' : /Mac/.test(navigator.userAgent) ? 'Mac' : /Win/.test(navigator.userAgent) ? 'Windows PC' : 'Computer');

async function post(path, data) {
  const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw Error(d.error || 'The host PC didn\'t answer.');
  return d;
}
function stop(title, text) { box.innerHTML = `<h1>${esc(title)}</h1><p>${esc(text)}</p>`; }

async function open_() {
  if (!secret) return stop('You need an invite', 'Ask the owner for a link. If you joined before on this browser, open the main address again.');
  if (secret.startsWith('run.')) return stop('This link is for a terminal', 'Download runner.py from Team, then run: python runner.py "<this link>". Go back to copy the whole command.');
  let d;
  try { d = await post('/team/look', { secret }); } catch (e) { return stop('This link doesn\'t work', e.message); }
  if (d.kind === 'pair') return pair(d);
  if (d.known?.owner) return stop('You own this project', 'Open this link on your friend\'s computer. It wasn\'t used up.');
  const hours = Math.max(1, Math.round((d.expires - Date.now() / 1000) / 3600));
  box.innerHTML = `<h1>${esc(d.by)} invited you to ${esc(d.game)}</h1>
    <dl><dt>Your role</dt><dd><b>${NAMES[d.role]}</b></dd><dt>That means</dt><dd>${esc(d.role_text)}</dd><dt>Host</dt><dd>${esc(d.host || location.host)}</dd><dt>Link ends</dt><dd>in ${hours} hour${hours === 1 ? '' : 's'}</dd></dl>
    ${d.known ? `<p>You're signed in as <b>${esc(d.known.name)}</b>.</p>` : `<form id="f" style="display:grid;gap:14px"><label>Your name<input id="n" maxlength="24" required autocomplete="nickname" value="${esc(d.label === 'Friend' ? '' : d.label)}"></label>
      <div class="colors" role="group" aria-label="Your color">${COLORS.map((c, i) => `<button type="button" style="background:${c}" data-c="${c}" aria-label="Color ${i + 1}" aria-pressed="false"></button>`).join('')}</div></form>`}
    <button class="go" id="go">Join ${esc(d.game)}</button><p class="err hidden" id="err" role="alert"></p>`;
  let color = COLORS[Math.random() * COLORS.length | 0];
  const mark = () => box.querySelectorAll('.colors button').forEach(b => { b.classList.toggle('on', b.dataset.c === color); b.setAttribute('aria-pressed', b.dataset.c === color); });
  box.querySelectorAll('.colors button').forEach(b => b.onclick = () => { color = b.dataset.c; mark(); }); mark();
  const go = document.getElementById('go'), n = document.getElementById('n');
  const join = async () => {
    if (n && !n.value.trim()) return n.focus();
    go.disabled = true;
    try { await post('/team/accept', { secret, name: n?.value, color, device: pc() }); location.replace('/'); }
    catch (e) { const er = document.getElementById('err'); er.textContent = e.message; er.classList.remove('hidden'); go.disabled = false; }
  };
  go.onclick = join; document.getElementById('f')?.addEventListener('submit', e => { e.preventDefault(); join(); });
}
function pair(d) {
  if (d.state === 'allowed') return wait();       // approved already (for example a new sign-in link made on the host PC)
  box.innerHTML = `<h1>Add this computer to ${esc(d.name)}</h1><p>It gets the same role as your other computer. Your helpers don't start twice.</p>
    <label>Name of this computer<input id="n" maxlength="40" value="${esc(pc())}"></label><button class="go" id="go">Ask my other computer</button>`;
  document.getElementById('go').onclick = async () => {
    try {
      const r = await post('/team/pair/ask', { secret, device: document.getElementById('n').value });
      box.innerHTML = `<h1>Check your other computer</h1><p>Open Team there and allow the request that shows this number.</p><div class="code">${esc(r.code)}</div>`;
      wait();
    } catch (e) { stop('That didn\'t work', e.message); }
  };
}
async function wait() {
  for (;;) {
    try { if ((await post('/team/pair/finish', { secret })).ok) return location.replace('/'); }
    catch (e) { return stop('Not added', e.message); }
    await new Promise(r => setTimeout(r, 1500));
  }
}
open_();
