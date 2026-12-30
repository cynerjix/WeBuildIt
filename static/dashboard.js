// 📊 Dashboard: My games (player stats) · Research (evidence-backed game studies) · Compare · Plan (ideas + briefs)
// Everything here talks to app.py's dash_* messages. No AI runs in the page.
export function createDashboard({ $, esc, send, toast, upload, demo }) {
  const st = { tab: 'research', games: [], jobs: [], ideas: [], briefs: [], questions: [], moments: {}, areas: {}, sources: {}, roles: {},
    game: null, gid: null, inline: null, area: '', shortlist: null, compare: null, cmp: { moment: 'first_reward', device: '', source: '', genre: '', mechanic: '', games: [] },
    mygames: null, brief: null, open: false, refs: null, rq: { query: '', kind: '', collection: '' } };
  const root = $('dash');
  const fmtN = n => n == null ? '?' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'K' : String(n);
  const ago = t => { if (!t) return ''; const s = Date.now() / 1000 - t; return s < 120 ? 'just now' : s < 7200 ? Math.round(s / 60) + ' min ago' : s < 172800 ? Math.round(s / 3600) + ' h ago' : new Date(t * 1000).toLocaleDateString(); };
  const fmtT = t => t == null ? '' : `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
  const SRC_ICON = { live_playtest: '🎮', user_recording: '🎞️', public_footage: '📺', documentation: '📖', roblox_data: '🟦' };
  const STATUS = { observed: ['👁️', 'Observed'], inferred: ['💭', 'Inferred'], unknown: ['❔', 'Unknown'] };

  function open(tab) {
    st.open = true; if (tab) st.tab = tab;
    root.classList.remove('hidden'); document.body.classList.add('in-dash');
    send({ type: 'dash_state' });
    if (st.tab === 'mine') send({ type: 'dash_mygames' });
    if (st.tab === 'refs') send({ type: 'dash_refs', ...st.rq });
    if (st.gid) send({ type: 'dash_game', gid: st.gid });
    render();
  }
  function close() { st.open = false; root.classList.add('hidden'); document.body.classList.remove('in-dash'); }
  function go(tab) { st.tab = tab; if (tab === 'mine') send({ type: 'dash_mygames' }); if (tab === 'refs') { send({ type: 'dash_refs', ...st.rq }); send({ type: 'dash_vaults' }); } if (tab === 'compare') runCompare(); render(); }
  function runCompare() { send({ type: 'dash_compare', ...st.cmp, games: st.cmp.games.length ? st.cmp.games : null }); }

  // ---------- pieces
  const evThumb = e => `<button type="button" class="dev" data-ev="${esc(e.id)}" title="${esc((e.label || '') + (e.t != null ? ' @ ' + fmtT(e.t) : '') + ': ' + (e.caption || ''))}">
    ${e.src ? `<img src="${esc(e.src)}" alt="" loading="lazy">` : `<span class="devtxt">${esc((e.caption || '').slice(0, 70))}</span>`}
    <i>${SRC_ICON[e.source_kind] || '📄'}${e.t != null ? ' ' + fmtT(e.t) : ''}</i>${(e.notes || []).length ? '<b class="devmark">▣</b>' : ''}</button>`;
  const evById = id => (st.game?.evidence || []).concat(st.compare?.rows?.flatMap(r => r.evidence) || []).find(e => e.id === id);
  const chips = (list, on, attr) => list.map(([k, n]) => `<button type="button" class="chip ${on === k ? 'on' : ''}" ${attr}="${esc(k)}">${esc(n)}</button>`).join('');
  const sel = (id, opts, val, all) => `<select id="${id}">${all ? `<option value="">${esc(all)}</option>` : ''}${opts.map(([k, n]) => `<option value="${esc(k)}" ${val === k ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>`;

  function header() {
    const tabs = [['mine', '🏝️ My games'], ['research', '🔭 Research'], ['compare', '⚖️ Compare'], ['plan', '💡 Plan'], ['refs', '📚 References']];
    const running = st.jobs.filter(j => j.status === 'running' || j.status === 'queued').length;
    return `<header class="dhead"><b><i class="ico">📊</i> Dashboard</b><nav class="seg">${tabs.map(([k, n]) => `<button type="button" data-tab="${k}" class="${st.tab === k ? 'on' : ''}">${n}${k === 'research' && running ? ' <i class="badge">' + running + '</i>' : ''}</button>`).join('')}</nav>
      <button type="button" class="ghost sm" id="dashClose" aria-label="Close the dashboard">✕ Back to the village</button></header>`;
  }

  // ---------- My games
  function renderMine() {
    if (!st.mygames) return '<p class="dim">Loading your games…</p>';
    return `<div class="dgrid">${st.mygames.map(g => {
      const s = g.stats, m = s?.metrics || {};
      const met = ['ForwardD1Retention', 'ForwardD7Retention', 'AverageSessionLengthMinutes', 'DailyActiveUsers', 'DailyRevenue']
        .filter(k => m[k]).map(k => `<li><span>${esc(m[k].label)}</span><b>${m[k].this_week ?? '?'}${esc(m[k].unit || '')}</b>${m[k].change_pct != null ? `<i class="${m[k].change_pct >= 0 ? 'up' : 'down'}">${m[k].change_pct >= 0 ? '▲' : '▼'} ${Math.abs(m[k].change_pct)}%</i>` : ''}</li>`).join('');
      return `<article class="dcard"><h3>${esc(g.name)} ${g.active ? '<span class="pill">open now</span>' : ''}</h3>
        <p class="small dim">Plan: ${esc(g.plan || 'none')} · ${g.open} open tasks</p>
        ${s ? `<ul class="dstats"><li><span>Players now</span><b>${fmtN(s.latest?.playing)}</b></li><li><span>Visits this week</span><b>${fmtN(s.visits_week)}</b></li>
          <li><span>Likes</span><b>${s.like_ratio ?? '?'}%</b></li>${met}</ul>
          ${(s.markers || []).slice(-2).map(k => `<p class="small">🚩 ${esc(k.text)}: ${esc(k.basis)} ${k.before ?? '?'} → ${k.after ?? '?'}</p>`).join('')}
          <p class="small dim">Checked ${ago(s.checked)}${s.has_analytics ? '' : ' · add a Roblox analytics key in Setup for retention and revenue'}</p>`
        : `<p class="small">Not linked to a published Roblox game yet.</p>${g.active ? `<div class="row"><input id="dashUni" placeholder="Roblox game link or universe id"><button type="button" class="gold sm" id="dashUniGo">Link</button></div>` : '<p class="small dim">Open this game in the village to link it.</p>'}`}
      </article>`; }).join('') || '<p class="dim">No games yet.</p>'}</div>`;
  }

  // ---------- Research
  function jobsHtml() {
    const live = st.jobs.slice().reverse().slice(0, 6);
    if (!live.length) return '';
    return `<div class="djobs">${live.map(j => `<div class="djob ${esc(j.status)}"><b>${j.kind === 'question' ? '❓' : '🔭'} ${esc(j.title || '')}</b>
      <span class="small">${esc(j.status)}${j.step ? ' · ' + esc(j.step) : ''}${j.message ? ' · ' + esc(j.message) : ''}</span>
      ${j.status === 'running' || j.status === 'queued' ? `<button type="button" class="linkish" data-cancel="${esc(j.id)}">cancel</button>` : ''}</div>`).join('')}</div>`;
  }
  function shortlistHtml() {
    if (!st.shortlist) return '';
    if (st.shortlist.loading) return '<p class="small dim">Reading Roblox\'s charts…</p>';
    return `<div class="dshort"><p class="small dim">Top playing now on Roblox (${esc(ago(st.shortlist.at))}). Games with public evidence of AI involvement first.${st.shortlist.error ? ' ⚠️ ' + esc(st.shortlist.error) : ''}</p>
      ${st.shortlist.rows.map(r => `<div class="drow"><span>${r.ai ? '<b class="pill ai" title="Public evidence of AI involvement in the library">AI</b> ' : ''}${esc(r.name)}</span>
        <span class="small" title="${esc(r.ccu_source)}">${fmtN(r.ccu)} playing</span><span class="small dim">${esc(r.genre || '')}</span>
        <button type="button" class="ghost sm" data-analyze="${esc(r.url)}">Analyze</button></div>`).join('')}</div>`;
  }
  function gamesListHtml() {
    return st.games.map(g => `<button type="button" class="dgame ${st.gid === g.id ? 'on' : ''}" data-game="${esc(g.id)}">
      <b>${esc(g.name)}</b><span class="small dim">${g.ccu != null ? fmtN(g.ccu) + ' playing · ' : ''}${g.findings} findings · ${g.evidence} evidence${g.open_questions ? ' · ❓' + g.open_questions : ''}</span>
      ${(g.ai_evidence || []).length ? '<b class="pill ai">AI</b>' : ''}</button>`).join('') || '<p class="small dim">No studies yet. Analyze a game to start.</p>';
  }
  function coverageHtml(c) {
    const key = ['spawn', 'first_action', 'first_reward', 'loop_repeat', 'shop_open', 'cant_afford', 'first_upgrade'];
    return `<div class="dcov">${key.map(k => `<span class="mchip ${c.journey.includes(k) ? 'on' : ''}">${esc(st.moments[k] || k)}</span>`).join('')}</div>
      <p class="small">${c.findings} findings · <b>${c.with_evidence}</b> with evidence you can open · ${c.observed} observed · ${c.unknowns} with open unknowns · ${c.actionable} ready for a brief</p>`;
  }
  function oldVsNew(v) {
    const o = v.old?.score; if (!o || (!o.findings && !(v.old.entries || []).length)) return '';
    const c = v.coverage;
    const row = (n, a, b) => `<tr><td>${n}</td><td>${a}</td><td><b>${b}</b></td></tr>`;
    return `<details class="dold"><summary>🆚 Old "Research a game" vs this study</summary><table class="dtable"><tr><th></th><th>Old research</th><th>This study</th></tr>
      ${row('Player-journey moments', `${o.journey_mentions.length}/7 mentioned`, `${c.journey.length}/7 with steps or findings`)}
      ${row('Journey steps (sees → does → response)', 0, v.steps.length)}
      ${row('Findings', o.findings, c.findings)}
      ${row('Findings with a screenshot/frame you can open', o.with_screenshot, v.findings.filter(f => f.evidence.some(id => evById(id)?.src)).length)}
      ${row('Findings with any source', o.with_any_source, c.with_evidence)}
      ${row('Unknowns recorded', o.unknowns, c.unknowns)}
      ${row('Ready for a brief (idea + role + test)', 0, c.actionable)}</table>
      <p class="small dim">Old entries: ${(v.old.entries || []).map(e => esc(e.title)).slice(0, 6).join(' · ')}</p></details>`;
  }
  function findingHtml(f, opts = {}) {
    const ev = f.evidence.map(evById).filter(Boolean);
    const [si, sn] = STATUS[f.status] || ['', f.status];
    return `<article class="dfind" data-f="${esc(f.id)}"><header><span class="pill">${esc(st.areas[f.area] || f.area)}</span><span class="pill m">${esc(st.moments[f.moment] || f.moment)}</span>
      <span class="pill s-${esc(f.status)}" title="${esc(sn)}">${si} ${esc(sn)}</span>${f.device !== 'unknown' ? `<span class="pill">${esc(f.device)}</span>` : ''}${opts.game ? `<span class="pill g">${esc(opts.game)}</span>` : ''}</header>
      <h4>${esc(f.title)}</h4>${f.question ? `<p class="small dim">Q: ${esc(f.question)}</p>` : ''}
      <p><b>Saw:</b> ${esc(f.observed)}${f.result ? ` <b>→</b> ${esc(f.result)}` : ''}</p>
      ${ev.length ? `<div class="devs">${ev.map(evThumb).join('')}</div>` : '<p class="small warn">No evidence attached: treat as a guess.</p>'}
      <details><summary class="small">Interpretation, unknowns and an idea to test</summary>
        ${f.interpretation ? `<p><b>Means:</b> ${esc(f.interpretation)}</p>` : ''}${f.uncertainty ? `<p><b>Unsure:</b> ${esc(f.uncertainty)}</p>` : ''}
        ${f.resolve ? `<p><b>Would settle it:</b> ${esc(f.resolve)}</p>` : ''}${f.idea ? `<p><b>💡 Original idea:</b> ${esc(f.idea)}</p>` : ''}
        ${f.role ? `<p><b>Who:</b> ${esc(st.roles[f.role] || f.role)}</p>` : ''}${f.evaluate ? `<p><b>Test it by:</b> ${esc(f.evaluate)}</p>` : ''}
        ${f.kb_id ? `<p class="small dim">In the shared library as ${esc(f.kb_id)}</p>` : ''}</details>
      <footer class="row"><button type="button" class="ghost sm" data-pin="${esc(f.id)}">📌 Pin to idea</button>
        <button type="button" class="ghost sm" data-deeper="${esc(f.id)}">🔍 Dig deeper</button>
        ${inlineHtml(f)}<span class="dbrief">📝 Brief for <button type="button" class="linkish" data-brief="ui" data-fid="${esc(f.id)}">UI</button> · <button type="button" class="linkish" data-brief="scripter" data-fid="${esc(f.id)}">Scripter</button> · <button type="button" class="linkish" data-brief="builder" data-fid="${esc(f.id)}">Builder</button></span></footer></article>`;
  }
  const findF = id => (st.game?.findings || []).concat(st.compare?.rows?.flatMap(r => r.findings) || []).find(f => f.id === id);
  function inlineHtml(f) {
    const i = st.inline; if (!i || i.fid !== f.id) return '';
    if (i.kind === 'pin') return `<div class="dinline">${sel('inlIdea', st.ideas.map(x => [x.id, x.title]), '', '➕ New idea…')}<input id="inlNew" placeholder="New idea name"><button type="button" class="gold sm" id="inlGo">Pin</button><button type="button" class="linkish" id="inlX">cancel</button></div>`;
    return `<div class="dinline"><input id="inlText" value="${esc(`About "${f.title}": ${f.resolve || 'what exactly happens next?'}`)}"><button type="button" class="gold sm" id="inlGo">Ask the Scout</button><button type="button" class="linkish" id="inlX">cancel</button></div>`;
  }
  function gameHtml() {
    const v = st.game;
    if (!v) return `<div class="dempty"><h2><i class="ico">🔭</i> Study how a Roblox game works</h2><p>Paste a game link or pick one from the shortlist. The Scout reconstructs the player journey from wikis, guides, Roblox's public data and your recordings, and every finding links to its evidence.</p></div>`;
    const g = v.game, areas = Object.entries(st.areas);
    const fs = v.findings.filter(f => !st.area || f.area === st.area);
    return `<section class="dgame-view"><header><h2>${esc(g.name)}</h2>${g.url ? `<a href="${esc(g.url)}" target="_blank" rel="noopener" class="small">Roblox page ↗</a>` : ''}
        <p class="small">${g.ccu != null ? `<b>${fmtN(g.ccu)}</b> playing · source: ${esc(g.ccu_source)}, ${esc(ago(g.ccu_at))}` : 'Player count not read yet'}${g.genre ? ' · ' + esc(g.genre) : ''}</p>
        <div class="dai">${(g.ai_evidence || []).length ? '<b>🤖 Public evidence of AI involvement</b>' + g.ai_evidence.map(a => `<p class="small">${esc(a.claim)} <a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.title || 'source')} ↗</a></p>`).join('') : '<p class="small dim">🤖 No public evidence of AI involvement saved for this game.</p>'}</div>
        <div class="row"><button type="button" class="gold sm" id="dashReanalyze">🔭 Study it again (fill the gaps)</button></div></header>
      ${coverageHtml(v.coverage)}${oldVsNew(v)}
      <h3><i class="ico">🧭</i> Player journey</h3>
      <ol class="djourney">${v.steps.map(s => `<li><span class="mchip on">${esc(st.moments[s.moment] || s.moment)}</span>${s.elapsed ? ` <span class="small dim">${esc(s.elapsed)}</span>` : ''}
        <p><b>Sees</b> ${esc(s.sees)}</p><p><b>Does</b> ${esc(s.action)}</p><p><b>Game</b> ${esc(s.response)}</p>${s.unlocks ? `<p><b>Next</b> ${esc(s.unlocks)}</p>` : ''}${s.unclear ? `<p class="warn small">❓ Unclear: ${esc(s.unclear)}</p>` : ''}
        ${s.evidence.length ? `<div class="devs">${s.evidence.map(evById).filter(Boolean).map(evThumb).join('')}</div>` : ''}</li>`).join('') || '<p class="small dim">No journey steps yet.</p>'}</ol>
      <h3><i class="ico">🔎</i> Findings</h3><div class="row wrap">${chips([['', 'All'], ...areas], st.area, 'data-area')}</div>
      <div class="dfinds">${fs.map(f => findingHtml(f)).join('') || '<p class="small dim">No findings in this area.</p>'}</div>
      <h3><i class="ico">❓</i> Questions</h3>
      <div class="row"><input id="dashQ" placeholder="e.g. What happens when the player closes the first reward popup?"><button type="button" class="gold sm" id="dashQGo">Ask</button></div>
      <ul class="dqs">${v.questions.map(q => `<li class="${esc(q.status)}"><b>${q.status === 'answered' ? '✅' : '⏳'} ${esc(q.text)}</b>${q.answer ? `<p class="small">${esc(q.answer)}</p>` : '<p class="small dim">Not answered by the evidence yet: kept for the next playtest or recording.</p>'}</li>`).join('')}</ul>
      <h3><i class="ico">🖼️</i> All evidence (${v.evidence.length})</h3><div class="devs big">${v.evidence.map(evThumb).join('')}</div>
      <p class="small dim">Sources: ${v.sources.map(s => `${SRC_ICON[s.kind] || ''} ${esc(st.sources[s.kind] || s.kind)}: ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a>` : esc(s.title)}`).join(' · ')}</p></section>`;
  }
  function renderResearch() {
    return `<div class="dsplit"><aside class="dside">
      <form class="dform" id="dashAnalyze" onsubmit="return false"><b>🔭 Analyze a game</b>
        <input id="dashRef" placeholder="Roblox game link or name">
        <input id="dashRefQ" placeholder="Optional: what should it focus on?">
        <div class="row"><button type="button" class="gold sm" id="dashGo">Start</button><button type="button" class="ghost sm" id="dashShort">🔥 High-CCU shortlist</button></div></form>
      ${shortlistHtml()}
      <form class="dform" onsubmit="return false"><b>📺 Study a gameplay video</b><small class="dim">A public YouTube/TikTok link. Frames at scene changes + captions become evidence labelled "Public footage" (the downloaded video is deleted after). Pick beginner or phone videos.</small>
        <input id="dashVidGame" placeholder="Which game? (name)" value="${esc(st.game?.game?.name || '')}">
        <input id="dashVidUrl" placeholder="https://www.youtube.com/watch?v=…">
        <div class="row"><input id="dashVidStart" placeholder="from 0:00" size="6"><input id="dashVidEnd" placeholder="to 10:00" size="6"><input id="dashVidNote" placeholder="Focus (optional)"></div>
        <button type="button" class="ghost sm" id="dashVidGo">Study this video</button></form>
      <form class="dform" onsubmit="return false"><b>🎞️ Import a recording</b><small class="dim">Your own gameplay video (phone or PC, up to 80 MB). Frames every 2 s + scene changes become evidence labelled "Your recording".</small>
        <input id="dashRecGame" placeholder="Which game? (name)" value="${esc(st.game?.game?.name || '')}">
        <div class="row">${sel('dashRecDev', [['phone', 'Phone'], ['desktop', 'PC'], ['tablet', 'Tablet'], ['console', 'Console']], 'phone')}<input id="dashRecNote" placeholder="What does it show? (optional)"></div>
        <button type="button" class="ghost sm" id="dashRecBtn">Choose video…</button><input type="file" id="dashRecFile" accept="video/*" hidden></form>
      ${jobsHtml()}
      <b class="small">Studied games</b><div class="dgames">${gamesListHtml()}</div></aside>
      <main class="dmain">${gameHtml()}</main></div>`;
  }

  // ---------- References (roblox-ai library)
  const COLS = { approved: '👍 Your approved picks', models: 'Free 3D models', 'model-refs': 'Model pictures & rig sheets', 'ui-styles': 'UI styles', previews: 'Previews', 'visual-refs': 'Icons & studs UI', 'style-refs': 'Style mockups', 'game-refs': 'Game icons & thumbnails',
    thumbnails: 'Thumbnails', logos: 'Logos', vfx: 'VFX', animations: 'Animations', cutscenes: 'Cutscenes', 'motion-references': 'Motion', 'roblox-docs': 'Roblox docs', sfx: 'Sounds' };
  function refCard(r) {
    const name = r.path.split('/').slice(-2).join(' / ');
    if (r.kind === 'audio') return `<div class="dref aud"><span class="ico">🔊</span><small title="${esc(r.path)}">${esc(name)}</small>
      <audio controls preload="none" src="${esc(r.url)}"></audio>${r.cc0 ? '<i class="badge ok">CC0 free to use</i>' : ''}</div>`;
    if (r.kind === 'video') return `<div class="dref"><video controls preload="none" src="${esc(r.url)}"></video><small>${esc(name)}</small></div>`;
    const ok = `<button type="button" class="drefok${r.ok ? ' on' : ''}" data-refok="${esc(r.path)}" aria-pressed="${!!r.ok}" title="${r.ok ? 'Approved: helpers must match this level. Click to take it off.' : 'Approve: helpers must match this level'}">👍</button>`;
    if (r.kind === 'model') return `<div class="dref">${ok}<a class="mdl" href="${esc(r.url)}" download title="${esc(r.path)}"><span class="ico">🧊</span>Download .glb</a><small>${esc(name)}</small><i class="badge ok">CC0 free to use</i></div>`;
    return `<div class="dref">${ok}<a href="${esc(r.url)}" target="_blank" rel="noopener" title="${esc(r.why || r.path)}"><img src="${esc(r.url)}" alt="${esc(r.name || name)}" loading="lazy"></a><small>${r.ok > 1 ? '⭐ ' : ''}${esc(r.name || name)}</small></div>`;
  }
  function vaultsHtml() {
    const v = st.vaults; if (!v) return '';
    return `<details class="dvaults" ${st.vaultsOpen ? 'open' : ''}><summary>🗃️ Knowledge vaults (${v.sources.length}, ${v.notes.toLocaleString()} notes)</summary>
      <form class="dform row" onsubmit="return false"><input id="vaultRepo" placeholder="GitHub link of a vault to check" aria-label="GitHub link of a vault"><button type="button" class="gold sm" id="vaultGo">Score it</button></form>
      <p class="small" id="vaultMsg" role="status">${esc(st.vaultMsg || '')}</p>
      ${st.vaultQ ? `<div class="cbtns"><button type="button" class="gold sm" data-vaultans="Add it">Add it</button><button type="button" class="ghost sm" data-vaultans="Skip">Skip</button></div>` : ''}
      <p class="small dim">The app reads it, scores it, and asks you before adding anything. The 🔭 Scout can also look for new ones: "find more vaults about VFX".</p>
      <ul>${v.sources.map(s => `<li><a href="${esc(s.repo)}" target="_blank" rel="noopener">${esc(s.title)}</a> <small class="dim">${s.count.toLocaleString()} notes · ${esc(s.license)}${s.score ? ' · score ' + s.score : ''}</small>${/^my/.test(s.file) ? ` <button type="button" class="ghost sm" data-vaultrm="${esc(s.file)}">Remove</button>` : ''}</li>`).join('')}</ul></details>`;
  }
  function renderRefs() {
    const R = st.refs;
    if (!R) return '<p class="dim">Loading the reference library…</p>';
    if (!R.ready) return `<section class="dcard"><h3><i class="ico">📚</i> Reference library</h3><p>${esc(R.msg)}</p>
      <p class="small dim">12,000+ real Roblox UI styles, HUDs, shops, icons, thumbnails, logos, VFX and cutscene frames, plus 2,210 CC0 sound effects
      (github.com/isaiahagi/roblox-ai). It's downloaded once (about 1 GB) as a version that was checked for malware, and every file is checked again on your PC.
      Set it up in <b>Setup → Reference library</b>.</p></section>`;
    const cols = Object.entries(R.stats).map(([k, n]) => [k, `${COLS[k] || k} (${n.toLocaleString()})`]);
    return `<form class="dform row" onsubmit="return false" id="refForm">
        <input id="refQ" placeholder="Search: pet shop, settings menu, hit spark, simulator thumbnail, coin pickup…" value="${esc(st.rq.query)}">
        ${sel('refKind', [['image', 'Images'], ['audio', 'Sounds'], ['video', 'Videos'], ['model', '3D models']], st.rq.kind, 'Everything')}
        ${sel('refCol', cols, st.rq.collection, 'All collections')}
        <button type="button" class="gold sm" id="refGo">Search</button></form>
      <p class="small dim">${R.total.toLocaleString()} references. Images are references (take layout, spacing and colour, never copy artwork).
        Sounds and 3D models marked CC0 are free to put in your game. <b>👍 sets the bar:</b> helpers see your approved picks first and have to match them.</p>
      <p class="small dim">${esc(R.msg)} ${R.local ? '<button type="button" class="sm" id="refFree">☁️ Use the cloud and free about 1 GB</button>' : ''}</p>
      ${vaultsHtml()}
      <div class="drefs">${R.results.map(refCard).join('') || '<p class="dim">No matches; try other words.</p>'}</div>`;
  }

  // ---------- Compare
  function renderCompare() {
    const c = st.cmp;
    const rows = st.compare?.rows || [];
    return `<div class="dcmpbar row wrap">${sel('cmpMoment', Object.entries(st.moments), c.moment)}
      ${sel('cmpDevice', [['phone', 'Phone'], ['desktop', 'PC'], ['tablet', 'Tablet']], c.device, 'Any device')}
      ${sel('cmpSource', Object.entries(st.sources), c.source, 'Any evidence')}
      ${sel('cmpGenre', [...new Set(st.games.map(g => g.genre).filter(Boolean))].map(x => [x, x]), c.genre, 'Any genre')}
      <input id="cmpMech" placeholder="Mechanic tag (e.g. egg-hatch)" value="${esc(c.mechanic)}"><button type="button" class="gold sm" id="cmpGo">Compare</button></div>
      <div class="row wrap small">${st.games.map(g => `<label><input type="checkbox" data-cg="${esc(g.id)}" ${!c.games.length || c.games.includes(g.id) ? 'checked' : ''}> ${esc(g.name)}</label>`).join(' ')}</div>
      <div class="dcmp">${rows.map(r => `<section><h3>${esc(r.game.name)}</h3>
        <ol class="djourney mini">${r.steps.map(s => `<li><p><b>Sees</b> ${esc(s.sees)}</p><p><b>Does</b> ${esc(s.action)}</p><p><b>Game</b> ${esc(s.response)}</p></li>`).join('') || '<li class="dim small">No journey steps at this moment.</li>'}</ol>
        <div class="devs">${r.evidence.map(evThumb).join('')}</div>
        ${r.findings.map(f => findingHtml(f, { game: r.game.name })).join('')}</section>`).join('') || `<p class="dim">No game has evidence for “${esc(st.moments[c.moment] || c.moment)}” with these filters yet.</p>`}</div>`;
  }

  // ---------- Plan
  function renderPlan() {
    const allF = id => (st.game?.findings || []).concat(st.compare?.rows?.flatMap(r => r.findings) || []).find(f => f.id === id);
    return `<div class="dplan"><section><h3><i class="ico">💡</i> Ideas</h3>
      <form class="dform" onsubmit="return false"><input id="ideaTitle" placeholder="New idea (e.g. phone-first egg shop)"><textarea id="ideaNote" rows="2" placeholder="Notes"></textarea><button type="button" class="gold sm" id="ideaGo">Save idea</button></form>
      ${st.ideas.map(i => `<article class="dcard"><h4>${esc(i.title)}</h4>${i.note ? `<p class="small">${esc(i.note)}</p>` : ''}
        <p class="small dim">📌 ${i.pins.length} pinned findings${i.pins.length ? ': ' + i.pins.map(p => esc(allF(p)?.title || p)).join(' · ') : ''}</p>
        ${i.pins.length ? `<div class="row small">Make a brief from it: <button type="button" class="linkish" data-ibrief="ui" data-idea="${esc(i.id)}">UI</button> · <button type="button" class="linkish" data-ibrief="scripter" data-idea="${esc(i.id)}">Scripter</button> · <button type="button" class="linkish" data-ibrief="builder" data-idea="${esc(i.id)}">Builder</button></div>` : ''}</article>`).join('') || '<p class="small dim">Pin findings from Research or Compare to start an idea.</p>'}</section>
      <section><h3><i class="ico">📝</i> Implementation briefs</h3>${st.briefs.map(b => `<article class="dcard"><h4>${esc(b.title)}</h4>
        <p class="small dim">For the ${esc(st.roles[b.role] || b.role)} · ${esc(b.status)} · in the library as ${esc(b.kb_id || '…')}</p>
        <div class="row"><button type="button" class="ghost sm" data-bopen="${esc(b.id)}">Open</button><button type="button" class="ghost sm" data-bsend="${esc(b.id)}">Send to the Planner</button></div></article>`).join('') || '<p class="small dim">No briefs yet. Make one from any finding.</p>'}</section>
      <section><h3><i class="ico">⏳</i> Open questions (for the next playtest or recording)</h3><ul class="dqs">${st.questions.map(q => `<li><b>${esc(q.text)}</b> <span class="small dim">${esc((st.games.find(g => g.id === q.game_id) || {}).name || '')}</span>${q.answer ? `<p class="small">${esc(q.answer)}</p>` : ''}</li>`).join('') || '<li class="small dim">None.</li>'}</ul></section></div>`;
  }

  // ---------- modals
  function evModal(e) {
    const m = $('dashModal');
    m.innerHTML = `<div class="dmodal" role="dialog" aria-label="Evidence"><button type="button" class="ghost sm dmx" data-x>✕</button>
      <p><b>${SRC_ICON[e.source_kind] || ''} ${esc(e.label || '')}</b>${e.device && e.device !== 'unknown' ? ' · ' + esc(e.device) : ''}${e.t != null ? ' · at ' + fmtT(e.t) : ''} · ${esc(e.source_title || '')}</p>
      ${e.src ? `<div class="devbig"><img src="${esc(e.src)}" alt="${esc(e.caption || '')}">${(e.notes || []).map(n => `<div class="dbox" style="left:${n.x * 100}%;top:${n.y * 100}%;width:${n.w * 100}%;height:${n.h * 100}%"><span>${esc(n.label)}</span></div>`).join('')}</div>` : ''}
      <p>${esc(e.caption || '')}</p>${e.link ? `<a href="${esc(e.link)}" target="_blank" rel="noopener">Open the source ↗</a>` : ''}</div>`;
    wireModal(m);
  }
  function briefModal(b) {
    const m = $('dashModal');
    const md = esc(b.body).replace(/^# (.*)$/gm, '<h3>$1</h3>').replace(/^## (.*)$/gm, '<h4>$1</h4>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
    m.innerHTML = `<div class="dmodal wide" role="dialog" aria-label="Brief"><button type="button" class="ghost sm dmx" data-x>✕</button>
      <div class="dbriefbody">${md}</div><p class="small dim">Saved in the shared library as ${esc(b.kb_id)}: the ${esc(st.roles[b.role] || b.role)} finds it with search_knowledge.</p>
      <div class="row"><button type="button" class="gold sm" data-bsend="${esc(b.id)}">Send to the Planner (you approve before anything is built)</button></div></div>`;
    wireModal(m);
  }
  function wireModal(m) {
    m.classList.remove('hidden');
    m.querySelectorAll('[data-x]').forEach(b => b.onclick = () => m.classList.add('hidden'));
    m.querySelectorAll('[data-bsend]').forEach(b => b.onclick = () => { send({ type: 'dash_brief_send', id: b.dataset.bsend }); m.classList.add('hidden'); });
    m.onclick = e => { if (e.target === m) m.classList.add('hidden'); };
    m.querySelector('[data-x]')?.focus();
  }

  // ---------- render + wire
  function render() {
    if (!st.open) return;
    const body = { mine: renderMine, research: renderResearch, compare: renderCompare, plan: renderPlan, refs: renderRefs }[st.tab]();
    root.innerHTML = header() + `<div class="dbody">${body}</div><div id="dashModal" class="dmodalwrap hidden"></div>`;
    wire();
  }
  function wire() {
    const tab = root.querySelector('.dhead .seg .on'); if (tab) tab.parentElement.scrollLeft = tab.offsetLeft - tab.parentElement.offsetLeft - 40;
    const q = s => root.querySelectorAll(s);
    const on = (id, fn) => { const el = $(id); if (el) el.onclick = fn; };
    $('dashClose').onclick = close;
    q('[data-tab]').forEach(b => b.onclick = () => go(b.dataset.tab));
    q('[data-ev]').forEach(b => b.onclick = () => { const e = evById(b.dataset.ev); if (e) evModal(e); });
    q('[data-game]').forEach(b => b.onclick = () => { st.gid = b.dataset.game; st.area = ''; send({ type: 'dash_game', gid: st.gid }); render(); });
    q('[data-area]').forEach(b => b.onclick = () => { st.area = b.dataset.area; render(); });
    q('[data-cancel]').forEach(b => b.onclick = () => send({ type: 'dash_cancel', id: b.dataset.cancel }));
    q('[data-analyze]').forEach(b => b.onclick = () => { send({ type: 'dash_analyze', reference: b.dataset.analyze }); });
    q('[data-pin]').forEach(b => b.onclick = () => { st.inline = { fid: b.dataset.pin, kind: 'pin' }; render(); });
    q('[data-deeper]').forEach(b => b.onclick = () => { st.inline = { fid: b.dataset.deeper, kind: 'deeper' }; render(); });
    on('inlX', () => { st.inline = null; render(); });
    on('inlGo', () => {
      const i = st.inline; if (!i) return;
      if (i.kind === 'pin') { const v = $('inlIdea').value; const t = $('inlNew').value.trim(); if (!v && !t) return toast('Pick an idea or name a new one');
        send({ type: 'dash_pin', finding: i.fid, idea: v, title: v ? '' : t }); }
      else { const t = $('inlText').value.trim(); if (!t) return; const f = findF(i.fid); send({ type: 'dash_ask', gid: f?.game_id || st.gid, text: t }); }
      st.inline = null; render();
    });
    q('[data-brief]').forEach(b => b.onclick = () => send({ type: 'dash_brief', kind: b.dataset.brief, findings: [b.dataset.fid] }));
    q('[data-ibrief]').forEach(b => b.onclick = () => { const i = st.ideas.find(x => x.id === b.dataset.idea); if (i) send({ type: 'dash_brief', kind: b.dataset.ibrief, findings: i.pins, idea: i.id }); });
    q('[data-bopen]').forEach(b => b.onclick = () => send({ type: 'dash_brief_get', id: b.dataset.bopen }));
    q('[data-bsend]').forEach(b => b.onclick = () => send({ type: 'dash_brief_send', id: b.dataset.bsend }));
    q('[data-x]').forEach(b => b.onclick = () => $('dashModal').classList.add('hidden'));
    const mw = $('dashModal'); if (mw) mw.onclick = e => { if (e.target === mw) mw.classList.add('hidden'); };
    on('dashGo', () => { const ref = $('dashRef').value.trim(); if (!ref) return toast('Paste a Roblox game link or name'); send({ type: 'dash_analyze', reference: ref, question: $('dashRefQ').value.trim() }); });
    on('dashShort', () => { st.shortlist = { loading: true }; render(); send({ type: 'dash_shortlist', refresh: false }); });
    on('dashReanalyze', () => send({ type: 'dash_analyze', gid: st.gid }));
    on('dashQGo', () => { const t = $('dashQ').value.trim(); if (t) { send({ type: 'dash_ask', gid: st.gid, text: t }); $('dashQ').value = ''; } });
    on('dashVidGo', () => {
      const url = $('dashVidUrl').value.trim(), game = $('dashVidGame').value.trim();
      if (!/^https?:\/\//i.test(url)) return toast('Paste a video link (https://…)');
      if (!game && !st.gid) return toast('Type which game the video is from');
      const same = st.game && game.toLowerCase() === st.game.game.name.toLowerCase();
      send({ type: 'dash_video', url, gid: same || !game ? st.gid : '', reference: same ? '' : game, start: $('dashVidStart').value.trim(), end: $('dashVidEnd').value.trim(), note: $('dashVidNote').value.trim() });
    });
    on('dashRecBtn', () => $('dashRecFile').click());
    const rf = $('dashRecFile'); if (rf) rf.onchange = async () => {
      const file = rf.files[0]; rf.value = ''; if (!file) return;
      const game = $('dashRecGame').value.trim(); if (!game && !st.gid) return toast('Type which game the recording is from');
      toast('Uploading ' + file.name + '…');
      const up = await upload(file); if (!up?.path) return toast('Upload failed, try again');
      const same = st.game && game.toLowerCase() === st.game.game.name.toLowerCase();
      send({ type: 'dash_recording', path: up.path, gid: same || !game ? st.gid : '', reference: same ? '' : game, device: $('dashRecDev').value, note: $('dashRecNote').value.trim() });
    };
    on('dashUniGo', () => send({ type: 'kb_gamestats_link', ref: $('dashUni').value.trim() }));
    on('cmpGo', () => { Object.assign(st.cmp, { moment: $('cmpMoment').value, device: $('cmpDevice').value, source: $('cmpSource').value, genre: $('cmpGenre').value, mechanic: $('cmpMech').value.trim(),
      games: [...q('[data-cg]')].filter(x => x.checked).map(x => x.dataset.cg) }); if (st.cmp.games.length === st.games.length) st.cmp.games = []; runCompare(); });
    const refSearch = () => { st.rq = { query: $('refQ').value.trim(), kind: $('refKind').value, collection: $('refCol').value }; send({ type: 'dash_refs', ...st.rq }); };
    on('refGo', refSearch);
    on('vaultGo', () => { const r = $('vaultRepo').value.trim(); if (r) { send({ type: 'dash_vault_try', repo: r }); $('vaultRepo').value = ''; } });
    q('.dvaults').forEach(d => { d.ontoggle = () => { st.vaultsOpen = d.open; }; });
    q('[data-vaultans]').forEach(b => { b.onclick = () => { send({ type: 'question_answer', id: st.vaultQ, choice: b.dataset.vaultans }); st.vaultQ = ''; st.vaultMsg = b.dataset.vaultans === 'Skip' ? 'Skipped.' : 'Adding it…'; render(); }; });
    q('[data-vaultrm]').forEach(b => { b.onclick = () => { if (confirm('Remove this vault from the library?')) send({ type: 'dash_vault_remove', file: b.dataset.vaultrm }); }; });
    on('refFree', () => { if (confirm('Delete the full copy on this PC (about 1 GB)? Pictures then load from GitHub one at a time.')) { send({ type: 'dash_refs_free' }); setTimeout(refSearch, 4000); } });
    q('[data-refok]').forEach(b => { b.onclick = () => { b.disabled = true; send({ type: 'dash_refs_ok', path: b.dataset.refok, on: !b.classList.contains('on') }); }; });
    const rq = $('refQ'); if (rq) rq.onkeydown = e => { if (e.key === 'Enter') refSearch(); };
    on('ideaGo', () => { const t = $('ideaTitle').value.trim(); if (t) send({ type: 'dash_idea', title: t, note: $('ideaNote').value.trim() }); });
  }

  function onMessage(m) {
    switch (m.type) {
      case 'dash_state': Object.assign(st, { games: m.games, jobs: m.jobs, ideas: m.ideas, briefs: m.briefs, questions: m.questions, moments: m.moments, areas: m.areas, sources: m.source_kinds, roles: m.roles });
        if (!st.gid && m.games[0]) { st.gid = m.games[0].id; send({ type: 'dash_game', gid: st.gid }); } render(); return true;
      case 'dash_jobs': st.jobs = m.jobs; render(); return true;
      case 'dash_changed': if (st.open) { send({ type: 'dash_state' }); if (m.gid && (m.gid === st.gid || !st.gid)) { st.gid = m.gid; send({ type: 'dash_game', gid: m.gid }); } } return true;
      case 'dash_game': if (m.game?.id === st.gid) { st.game = m; render(); } return true;
      case 'dash_shortlist': st.shortlist = m; render(); return true;
      case 'dash_compare': st.compare = m; render(); return true;
      case 'dash_refs': st.refs = m; render(); return true;
      case 'dash_vault_msg': st.vaultMsg = m.text; st.vaultQ = m.qid || ''; render(); return true;
      case 'dash_vaults': st.vaults = m; render(); return true;
      case 'dash_refs_ok':
        if (m.error) toast(m.error, 'error');
        else { const r = st.refs && st.refs.results.find(x => x.path === m.path); if (r) r.ok = m.on ? 1 : 0; toast(m.on ? '👍 Approved: helpers will match this level' : 'Taken off your approved list', 'plan'); }
        render(); return true;
      case 'dash_mygames': st.mygames = m.games; render(); return true;
      case 'dash_brief': st.brief = m.brief; if (st.open) { briefModal(m.brief); toast('📝 Brief saved to the library: the helper can find it', 'plan'); } return true;
    }
    return false;
  }
  window.addEventListener('keydown', e => { if (e.key === 'Escape' && st.open) { const m = $('dashModal'); if (m && !m.classList.contains('hidden')) m.classList.add('hidden'); else close(); } });
  return { open, close, onMessage, isOpen: () => st.open, analyze: ref => { open('research'); setTimeout(() => { const r = $('dashRef'); if (r) { r.value = ref || ''; r.focus(); } }, 50); } };
}
