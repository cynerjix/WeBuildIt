# WeBuildIt 🏝️

A 3D village of AI agents that build your Roblox game in Studio.
| Agent | Job | Studio |
|---|---|---|
| 🧭 Planner | turns your idea into a phased plan **you approve** | read |
| 👑 Director | runs approved plans, follow-ups, unblocking | read |
| 🧱 Modeler | maps, props, terrain, lighting | build |
| 📜 Scripter | systems, remotes, ProfileStore data | build |
| 🖼️ UI Builder | HUD, menus, shop screens | build |
| ✨ VFX & Animation | particles, animations, tweens | build |
| 🔊 Sound Designer | music, SFX, ambience | build |
| 🎬 Cinematic Builder | cutscenes, camera paths, trailer shots | build |
| 💎 Gamepass Maker | passes, dev products, safe ProcessReceipt | build |
| ⚖️ Economy Designer | prices, rewards, pacing | read |
| 🛡️ Security Guard | anti-exploit review of remotes | test |
| 🐛 Bug Tester | errors, edge cases, multiplayer tests | test |
| 🎮 Playtester | plays like a new player: is it fun? | test |
| 🔭 Scout | DevForum + market research | read |
| 🎨 Asset Artist | blueprints, AI texture/icon/3D model prompts, preview pages | build |
| 🧐 Critic | reviews animations, VFX, UI, models frame by frame (pass/fix) | test |
| 📚 Librarian (Library Isle) | organizes the shared Library: merges duplicates, flags stale or conflicting notes | none |


## 🚀 First time here? Your first game, step by step

Open the app and press **🚀 First game** (it also opens by itself the first time). Ten small steps take you from "nothing installed" to
"the Planner is planning my game". Each step shows one thing to do, a drawing of where to click, and checks itself. Stop any time, it carries on where you were.
Steps 1 to 9 don't use your Claude plan.

## Two views
- **2D view**: helpers as cards on a dark canvas, light on the graphics card. Phones and small machines start here.
- **3D office**: walk through the building. Menu › **3D office** opens it, **☰ More › 2D view** goes back. Your choice is remembered.

![2D view](docs/screenshots/2d-view.png)

## Play together (up to 4 people)

One PC runs the village (the **host**). Friends join from their own browser: nothing to install, no password, and they only see the game you share.

1. On the host PC, open **Team** and press **Share**. That browser becomes the owner's.
2. Give the village an https address friends can open:
   - *To try it out:* start `share.bat` (Cloudflare Quick Tunnel) and paste the link it shows into **Web address**. It changes every time you start it.
   - *For real use:* a named Cloudflare Tunnel on your own domain, pointing at `http://localhost:8000`. The address then stays the same.
   Press **Test it**: it checks the address, https and the live connection.
3. **Invite a friend**: name, role, how long the link works. Each link works once, for one person.

| Role | Can |
| --- | --- |
| Viewer | Watch the board, reviews and people |
| Reviewer | + comment and vote on reviews |
| Editor | + ask helpers for work. You approve each request, or allow a number of jobs a day on your plan |
| Owner | Everything: people, approvals, installs, settings |

Good to know:
- While a game is shared, the old passwords don't work and the open game can't be switched.
- **Make solo again** ends it: guests and open links lose access right away. Finished work stays.
- **Reviews**: every change to a preview is a new version with its own votes, comments and decision. Approving and **Install in Studio** are two steps, and a version is installed at most once. Autopilot doesn't decide for you while others are in the project.
- **Friends' own helpers** (optional): in Team, open *Use this or another computer of mine*, pick helpers and limits, then run the shown command there (`runner.py`, needs Python and Claude Code). Jobs use that person's Claude plan and never move to anyone else's.
  - The helper works in a throwaway folder with only the game's text files: no Studio, no shell, no web. Their sign-in never leaves their computer.
  - What it makes comes back as a **proposal**. You see the exact differences and add it, or take it back later.
  - If the files changed meanwhile, nothing is overwritten: compare both, combine them, or ask for a new version.
- Lost connection: the page says so, keeps what you typed and catches up by itself. If you pressed something right as it dropped, it tells you afterwards whether it arrived.
- Your second PC: **Add another computer of mine**, then allow the number it shows.
- Lost your sign-in? On the host PC run `python app.py --owner-link`.
- Without a password and without sharing, the village only answers on the host PC itself. A tunnel to it shows nothing.
- People and invites live in `team/` (never in the repo, never touched by updates). Links and sign-ins are stored as hashes only.

## 📚 The Library: shared memory across all your games

Every helper now shares one **Library**: what the team learned (mechanics, lessons from real bugs, research on other
games, your stated likes and dislikes). It lives in `knowledge/library.db` and carries over to every game you make.

- **Open it:** the 📚 button at the top → **Knowledge** tab (the old model library is still there under **Assets**).
  Search, filter by topic / scope / evidence, open books and pages, ☆ save, edit, approve or reject, see history and
  restore an older version, link pages, add a note or a preference. Reading never uses AI.
- **Walk into the Library:** a 3D scene of its own (the village is hidden and paused while you're inside):
  - 🌌 **Star map** (main view): every page is a star, every book a constellation around 🧠 the house brain. Lines are
    real links between pages. Click a star to open the page. Comets and the **● Live now** list show helpers that are
    *actually* reading or writing the library right now (real events only, never decoration).
  - 📚 **Reading room**: wooden shelves where every book is a real library book (click to open), the Librarian's desk,
    reading table, ladder and red carpet. Helpers walk in when they really use the library.
  - **‹ Back to the village** or **Esc** returns you exactly where you were. Your choice of view is remembered.
- **↔ Side view:** a wide bookshelf panel next to the village, so you can read while you watch the helpers. On phones it
  becomes a full-screen drawer.
- **🔭 Research a game** (Scout card or the Knowledge tab): paste a Roblox game link or name. Public data is collected by
  scripts (no AI), the Scout writes a source-backed report (unknowns are marked *unknown*), and it becomes a research
  book with reusable mechanics. Research **never edits your game**: the Scout can't write files or touch Studio during it.
  Works for games **outside Roblox** too (Steam, mobile, console): tick **Not a Roblox game**, and give a store, wiki or
  gameplay-video link or attach a clip if you can. Plain names are checked against Roblox only when the switch is off, and a
  Roblox game whose name doesn't match what you typed is never used as evidence.
- **⚙️ Use in this game…** on any mechanic: the Planner adapts it to the current game and sends you a normal plan to
  approve. Nothing is built until you approve. The result (worked / failed) is recorded back on the mechanic.
- **Starter knowledge: the Roblox front page (Nov 2026).** The Library comes pre-filled with a sourced study of
  why the top games win: the top chart, how Roblox's home-page algorithm ranks games (long-term retention), shared
  design patterns, traffic patterns, how long hits last, the "Steal a ___" clone waves, monetization, a checklist for
  our games, 11 game studies (facts *observed*, explanations *inferred*) and 20 reusable mechanics. It loads by itself
  on start (`library/knowledge-seed/`), never duplicates, and pages you delete stay deleted.
  Rebuild it with `python tools/build_frontpage_pack.py`.
- **More starter knowledge (Dec 2026), 55 more sourced pages:**
  - **AI-made Roblox hits**: the games Roblox itself says were made almost entirely with AI (Break and Steal an
    Egg, Huss Valley) plus Paint To Hide as a cautionary example: numbers, how each plays, why it took off, the shared
    recipe, risks, and 6 build blueprints. `python tools/build_ai_hits_pack.py`
  - **📘 Handbooks** (own shelf): Roblox development (never trust the client, remotes, data store limits, session
    locking, ProcessReceipt, memory stores, performance budget, Parallel Luau, mobile safe areas, animation, 2026
    age-check rules, Studio's MCP), Blender for Roblox (FBX settings, 20K-triangle meshes, PBR, rigs, cages, kits,
    Blender MCP), Figma for Roblox UI (Figma MCP, mapping auto layout to Roblox, scaling, 9-slice, import tools,
    tokens) and Game design (core loops, onboarding, KPIs, live ops, economy, Roblox-friendly monetization, game
    feel). Each ends with a checklist. `python tools/build_dev_packs.py`
  - **📘 Roblox VFX & cinematics** (handbook): which effect object to use, ParticleEmitter settings that matter
    (additive glow, Squash, ZOffset, 400/s cap, 100/s on mobile), flipbook sizes, beams and trails, Highlights (255
    limit and cost), lighting and post effects, VFX on phones (`:Emit()` skips quality scaling), an impact-effect
    blueprint, cutscene camera (Scriptable + tweens), Moon Animator 2, a cutscene system blueprint and a checklist.
    Read by the VFX & Animation and Cinematic helpers. `python tools/build_vfx_pack.py`
  - **📘 Claude Design models** (handbook, from a creator's video): give the design AI Roblox's limits first, the
    two-pass baby/adult creature prompt, CONTEXT/REPORT memory files, a prototype viewer with part/joint budgets,
    feedback written as rules, and the handoff package. `python tools/build_design_pack.py`
  - Each helper gets the pages for its job (the Modeler gets Blender, the UI Builder gets Figma, the Scripter gets
    security/data/performance…). Packs link into each other (`pack:key`) and load in dependency order (`requires`).
- **📚 Librarian** (17th helper, Library Isle): organizes new research, merges duplicates, flags stale guesses.
  No Studio access; only it may merge or remove pages.
- **📊 Stats** and **📚 Ask the Librarian to tidy** (under *More*): stats are plain database counts. Tidy finds problems
  with code first; the Librarian is only woken if something actually needs judging.
- **Backups:** daily automatic backup (kept 14), ♻️ restore from any backup (your current library is backed up first,
  damaged backups are refused), ⬇️ export as a zip (JSON + one Markdown file per book). The updater never touches `knowledge/`.

How helpers use it: at the start of each job a small knowledge packet (max 1,800 characters, about 450 tokens; role-ranked,
verified first, this game's notes only) is added to the prompt by code, not AI. Helpers on Claude get library tools
(`search_knowledge`, `read_knowledge`, `save_mechanic`, `record_lesson`, …); helpers on Codex use `@learn`, `@mechanic`,
`@lesson`, `@pref`, `@applied`, `@research` lines and get a read-only snapshot in `vault/knowledge/`. The server checks
every change: helpers can't approve their own entries, "verified in Studio" needs a tester role plus evidence, game-only
notes never show up in other games, and anything that looks like a password or key is refused.

Settings (`config.json`, all optional): `knowledge_packets` (true), `knowledge_packet_chars` (1800), `librarian_auto`
(true), `research_parallel` (2), `research_public_data` (true), `knowledge_backups_kept` (14).

![Library star map](docs/screenshots/library-starmap-desktop.png)
![Library reading room](docs/screenshots/library-room-desktop.png)

*Screenshots are from demo mode (sample data, labelled "(demo)").*

## 🔁 Self-improvement loop (helpers stop repeating mistakes)

The village learns from its own runs, so helpers make fewer repeat mistakes and waste fewer tokens week by week.

1. **Every job is logged** (both Claude and Codex) to `knowledge/runs/`: what was asked, ok/failed, the error, cost,
   tokens, tool calls, the same call repeated over and over, tool errors, and whether **you corrected it** afterwards
   (a message like "no, that's wrong" or "it still doesn't work" right after a job, or a plan you sent back). The
   Critic's FIX verdicts count as lessons for the builder.
2. **Every week** (`improve_every_days`, default 7) code reads the logs and finds the failures, the wasted tokens
   (a job costing 3× that helper's usual), the going-in-circles and your corrections. No AI for this part.
3. **Only if it found something**, the Librarian gets one short job: turn each real lesson into a short rule *with the
   why*. A rule whose mistake happened again, or that a helper reported wrong, is sent back to be rewritten or retired.
   A clean week uses no AI at all.
4. **Every helper gets its rules at the start of each job** (its own first, then team rules, max 900 characters), and
   they're written to `vault/rules/*.md`. One line in the game's `CLAUDE.md` / `AGENTS.md` points every new helper at them.
   Rules are Library pages (topic *Learned rules*): read, edit or 👎 reject any of them in the Knowledge panel.
5. **Measured, not guessed:** each review shows jobs, failure rate, your corrections and tokens per job, compared with
   the week before. 📚 → More → **🔁 Self-improvement** shows the rules in force, the reviews and **Run review now**.

Settings: `self_improve` (true), `improve_every_days` (7), `rules_chars` (900).

![Self-improvement](docs/screenshots/self-improvement.png)

## 🎨 Figma for UI / UX (optional)

Connect Figma and the **UI Builder** and **Asset Artist** design every screen in Figma first (phone, tablet and
desktop frames, real components and auto layout). You approve it with one click, they build it in Roblox from the
Figma frame, and the **Critic** compares Studio against Figma before it's called done. The Director and Planner
can look at the designs; only the UI Builder and Asset Artist can change them. Each game keeps its own Figma file.

Setup: **Setup → "Figma for UI / UX" → Connect Figma**. A window opens: type `/mcp`, pick **figma**, choose
**Authenticate** and sign in to Figma in your browser, then `/exit`. Press **Test Figma** (one tiny job checks a
helper can really reach Figma). It uses Figma's official server (`https://mcp.figma.com/mcp`): reading works on
every plan; designing outside your drafts needs a **Full seat**, and Figma says writing is free during its beta
and will become a paid, usage-based feature later.

## 💬 Discord bot (optional): your village on your phone

DM the bot like you'd type in the village. It goes to the Director (or `@scripter …` / `scripter: …` for one
helper) and the answer comes back to Discord when the job is done. Say `status`, `plan`, `digest`, `stats`,
`recordings` or `help` (slash commands work too). It pings you when a plan needs approval (**✅ Approve /
✏️ Send back** buttons), when a helper asks you something (one button per option), when Studio needs opening,
when tasks fail, when a plan finishes, after self-improvement reviews, with playtest recordings, and with the
weekly digest. **It only obeys you**: everyone else is ignored.

Setup (about 5 minutes):
1. Go to **discord.com/developers/applications** → **New Application** (name it e.g. "My Village").
2. **Bot** tab → **Reset Token** → copy it → paste it into `config.json` as `"discord_bot_token": "…"`.
   Treat it like a password: never share it or paste it anywhere else.
3. **OAuth2 → URL Generator**: tick `bot` and `applications.commands`; bot permissions **Send Messages**,
   **Attach Files**, **Read Message History**. Open the link and add the bot to a server of yours (a private one is fine).
4. Restart the village. In Discord, right-click the bot → **Message**, and say `hi`. It answers with **your Discord
   user ID**: put it in `config.json` as `"discord_owner_id": "…"` and restart again. Done.
5. Optional: alerts in a server channel instead of DMs: turn on Discord Developer Mode, right-click the channel →
   **Copy Channel ID** → `"discord_channel_id": "…"`. Optional: `"discord_alerts"` to pick which pings you want
   (`plan`, `question`, `studio`, `failed`, `done`, `review`, `recording`, `digest`).

## 📈 Player stats, 🎬 playtest recordings, 📰 weekly digest

- **📈 Player stats** (📚 → More): paste your published game's link once. Every 6 hours the app saves its public
  numbers (visits, players online, favorites, likes). Add an Open Cloud key with **only**
  `universe-analytics → universe.analytics:read` as `roblox_analytics_key` for daily players, Day-1/Day-7 retention,
  session length, revenue and paying players. Each finished plan is marked on the chart so you see numbers before
  and after a change (after you publish it). Read-only: nothing is ever changed or published.
- **🎬 Recordings** (Windows): while the Playtester, Bug Tester or Critic works, the app grabs the **Roblox Studio
  window only** every few seconds (apps on top of it aren't captured), skips frames that didn't change, and makes an
  animated recording + contact sheet per job. No AI tokens. Off: `"record_playtests": false`.
- **📰 Weekly digest** (Sundays 6 pm by default; also 📚 → More and `digest` on Discord): tasks finished, jobs and
  failures, your corrections, cost and tokens per job vs the week before, rules learned, Library growth, player
  numbers and what's waiting on you. Built by code: no AI cost. Settings: `weekly_digest`, `digest_weekday` (0 = Monday),
  `digest_hour`.

## Phase saves, recovery, and job limits

These screenshots show a sample forest obby plan in the local app with simulated worker activity.

### Download a phase save

Open **Plan** and select **Download pre-phase save** under the phase you want to recover. The ZIP contains the source as it stood before that phase began, plus any saved workspace-root place files. When the team is idle, **Undo to start of phase** restores the saved files and creates a separate ZIP of the pre-undo state.

![Plan panel with the save download under Phase 1](docs/screenshots/phase-save.png)

### Resume interrupted work

After restarting the village, **Welcome back** shows how many jobs were interrupted and which phase was active. Select **Resume work** to continue using the existing board tasks.

![Welcome back dialog offering to resume two jobs interrupted in phase one](docs/screenshots/resume-work.png)

### Stop after the current phase

In **Plan**, select **Stop after this phase**. The status changes to **stopped** once the current jobs settle. In this example the second-phase playtest has no board status because it never started.

![Stopped plan with first-phase results and the second-phase playtest still waiting](docs/screenshots/phase-stopped.png)

### See when a helper reaches its daily limit

The **Board** shows the affected task under **Blocked / paused** with the reason. For this example the host set `"daily_helper_jobs": {"scripter": 1}` in `config.json`, and Scripter had already used its one job for the day.

![Task board with the checkpoint scripting task blocked by Scripter’s daily job limit](docs/screenshots/daily-job-limit.png)

## Game quality: style, first minute, phones 🎯
Three files in `workspace/vault/design/` keep the game good, not just working:
- **style-guide.md**: colors (hex), max 2 fonts, materials, UI kit, VFX + sound mood. The Asset Artist writes it in
  round 1 (the app adds that task automatically while it's still a template). Every helper follows it, and the
  Critic fails work that breaks it.
- **first-minute.md**: what a brand-new player does from 0 to 60 seconds (action in 5s, reward by 15s, upgrade by
  60s). The Planner writes it. Every plan automatically ends with the Playtester's **timed first-minute test**.
- **perf-budget.md**: phone-first limits (parts, physics parts, lights/shadows, particles, button and text sizes).
  `workspace/tools/quality_audit.luau` checks them inside Studio. It's read-only, and testers may run only that
  exact file. It also finds tiny buttons, small text and stray fonts/colors on a 667x375 phone.

## 📊 Dashboard: your games, research and planning
Top bar → **📊 Dashboard** (full screen, galaxy look). Five tabs:
- **🏝️ My games**: players now, visits this week, likes, retention/session/revenue (with a Roblox analytics key) and
  how each update moved them. (Player stats moved here from the Knowledge panel.)
- **🔭 Research**: paste a Roblox link or name (or pick from the **🔥 high-CCU shortlist**, games with public evidence of
  AI involvement first) and the Scout reconstructs the **player journey** (sees → does → game responds → what opens up)
  from wikis, guides, Roblox's public data and your recordings. Every finding links to its evidence (screenshots with
  boxes, video frames with timestamps, quoted facts) and is labelled *Your recording*, *Wiki / docs*, *Public footage*,
  *Live playtest* or *Roblox public data*. Player counts keep their source and time; AI-involvement claims are kept
  separately with links. Ask follow-up questions; if the evidence doesn't reach that moment, the question stays open
  for the next recording. **🎞️ Import a recording**: your own gameplay video becomes timestamped evidence.
  **📺 Study a gameplay video**: paste a YouTube/TikTok link; frames at scene changes + captions become "Public
  footage" evidence (uses [claude-video](https://github.com/bradautomates/claude-video); needs ffmpeg, yt-dlp and Deno,
  see Setup). Optional: add your own free `gemini_api_key` in config.json and Gemini's timestamped notes are added too;
  Setup tests the key with Google and shows ✓ *Gemini key for video notes* when it's accepted (**Test again** re-checks).
- **⚖️ Compare**: the same moment (first reward, opening a shop, not enough currency, first upgrade…) across games side
  by side, filtered by genre, mechanic, device and evidence source.
- **💡 Plan**: pin findings to ideas, turn them into **implementation briefs** for the UI Designer (interaction
  sequence + visual references), Scripter (behaviour, edge cases, acceptance tests) or Builder (annotated references).
  Briefs are saved in the shared library (helpers find them with `search_knowledge`) and can go to the Planner, which
  makes a plan you approve.
- **📚 References**: search and browse the [roblox-ai](https://github.com/isaiahagi/roblox-ai) library: 12,000+ real
  Roblox UI styles, HUDs, shops, icons, buttons, thumbnails, logos, VFX, animation/cutscene frames and Roblox docs
  screenshots, plus 2,210 sound effects you can play. Set it up once in **Setup → Reference library** (about 1 GB in
  `library/roblox-ai`, not in the repo). The UI Designer, Asset Artist, Critic, Modeler, VFX, Sound, Cinematic and
  Planner helpers search it with `find_references` before designing and look at picks with `use_reference`
  (skill `roblox-visual-refs`). Images are references only; sounds marked **CC0** are free to put in your game and
  helpers can save them for upload.
Studies never change your game. Build original versions: learn the behaviour, don't copy names, art, text or code.
Details: `docs/research-upgrade.md`.

## 🛡️ Safety of skills and downloaded code
- **Skill safety check** (Setup): every time the village starts or switches game, every skill in `.claude/skills` is
  scanned for cookie/password stealing, Roblox login cookies, webhooks, "download and run" installers, hidden
  PowerShell, Roblox backdoors (`require(<asset id>)`, `loadstring`), hidden instructions to the AI, invisible
  characters and program files. Anything suspicious moves to `.claude/skills-quarantine/` (with a `QUARANTINED.txt`
  saying why) so helpers stop loading it. Nothing is deleted. That covers skills `setup_skills` downloads too.
- **Reference library**: one audited commit is downloaded (never "whatever is on main"), links are never created, and
  every file is checked by its content to be the image/sound/video its name says before it's used. Its own Python
  tools are never run.
- **claude-video** (`vendor/watch`): its cookie options and its internet installer (`setup.py`) are removed; yt-dlp
  always runs with `--no-cookies --no-cookies-from-browser`.
- Audit of 2026-12-03: every bundled skill, `vendor/`, the game template's Luau, the static add-ons, the repos
  `setup_skills` installs and roblox-ai were checked. No malware, cookie loggers or backdoors were found.

## Import a Claude Design handoff 🧩
Designed your models in Claude Design? Ask it to "package everything for Claude Desktop", download the zip, then
☰ **More → 🧩 Import design handoff**. The village unzips it into `handoffs/<name>_<time>/` in the game folder (only
models, rig files, screenshots, pages, scripts and text; no paths outside the folder, max 80 MB zip / 250 MB unzipped)
and the **Planner** turns it into a plan for you to approve: one Modeler task per model (built from the rig file, inside
the part/joint budget, matching its screenshot), animation tasks with the README's rules in "done when", then a
playtest. Nothing is built until you approve the plan.

## Usage bar 📊
Top-left shows your **real Claude plan limit**, the same one Claude Code uses: "Claude 38% used (5-hour) · resets
6:46 PM". Claude reports it to the village during each job (5-hour and weekly windows); the bar shows whichever window
is closest to full. Green → orange when Claude warns you're close (or 80%+) → red "Claude limit reached · back at …".
Nothing to set. Until the first job runs it says "Claude usage shows after the first job". Hover for today's job count.

## All Claude or all Codex 🧠
Setup → **Brain for every helper** → *All Claude* or *All ChatGPT · Codex* switches the whole team at once
(or open any helper's card, pick its brain, and press **use for everyone**). One helper can still be set on its own
card. Helpers keep their memory for both engines, so switching back continues the old conversation. A busy helper
finishes its current job first. To start with everyone on Codex, set `"default_engine": "codex"` in config.json.

## The office 🏢
The 3D view is a six-floor building: **6** Leadership (Planner, Director) · **5** Economy (Economy Designer, Gamepass Maker) ·
**4** Quality (Critic, Bug Tester, Playtester, Security Guard) · **3** Creative (Asset Artist, VFX & Animation, Sound Designer,
Cinematic Builder) · **2** Engineering (Modeler, Scripter, UI Builder) · **1** Lobby and research (Scout, Librarian).

- **Enter office** walks you in where you left off. `WASD` or arrows walk, `Shift` runs, drag looks around, `E` uses what you're next to: a helper, the elevator, the roadmap wall (Plan), the test bench (Tasks), the screening room (reviews), the bookcases (Knowledge).
- **Find helper** takes you straight to a desk, or just opens the card. The same list works the elevator, and has a way back if you're stuck.
- Teammates show up only on your floor. **Team** has *Visit floor* and *Ask to come here*. Nobody can move your figure.
- It only draws when something changes. **☰ More › 3D quality** switches between Auto, Low and High. Reduced motion (a setting of your computer) skips the elevator ride.
- Who sits where is one table in `static/floors.js`.

## Game tabs 🎮
Every game is its own tab (top left; on phones tap the game name ▾). **＋ New game** copies a clean starter project
(`game-template/`) plus your installed skills into `games/<name>/`, switches to it, and hands your pitch to the Planner.
Each game has its own files, plan, tasks, chats, assets, creations and live events. The helpers and your usage budget are
shared. Switching waits until no helper is working in the current game. The main game stays in `workspace/`.
Point Rojo/Studio at the active game's folder (`workspace/` or `games/<name>/`).

## Create 🪄
**Assets** (Modeler), **VFX** (VFX & Animation), **Thumbnails** (Asset Artist) and **Promos** (Cinematic Builder). Describe
it, attach pictures or short videos that show what you mean (📎, paste a screenshot with Ctrl+V, or drag them in;
up to 8), and press Make it. The helper opens every attachment before it starts. The helper builds it in Studio in a `Create_<id>` folder away from
your map. Every screenshot it takes, plus any notes or scripts in `vault/create/<id>/`, shows up as a result.
**✏️ Ask for changes** (attach or paste more pictures, or **🖍️ Draw on it** to scribble on a screenshot) makes a new version; **＋ Add to game** has the
helper move it into the real game. Promos come with six styles (Hype rush, Fly-through, Rarity ladder, How to get it, Game
explainer, Story), 9:16 or 16:9 and a length: the helper writes the script, caption and hashtags, builds the camera path
and storyboards it. You record the final clip on your PC (OBS or Studio's video capture) while the path plays.

### 3D models use the Design Spec Method 📐
1. **References:** the Asset Artist has **ChatGPT** make three pictures of the same design: a **hero** shot (3/4
   view), a **turnaround** (front, side, back, top with a stud grid and an avatar for scale) and an **exploded diagram**
   (every part numbered; counts and hex colours in `refs/legend.md`). The other two are made from the hero so they
   match, and the Artist checks part counts and redoes a view that's off. Prompts are kept in `refs/prompts.md`.
   (With images turned off, it draws them as SVGs like before.)
2. **You approve** (the card says 👀 *Approve the references* and the needs-you counter counts it). Or **✏️ Change the
   references**, or **use mine** on any view to swap in your own picture. Nothing is specced or built before you approve.
3. **Spec:** the approved pictures become `spec.md`: overview, proportions as % of length, parts back to front with
   exact counts, a hex per material and glow, glow parts, moving parts, "trust the hero" for conflicts, size in studs.
4. **Model + render:** the Modeler builds from the spec (its numbers are the law), renders the hero angle and the
   turnaround views next to an R15 avatar, lists differences in `check.md`, fixes them, and the card shows
   references and build side by side. Then **✏️ Ask for changes** or **＋ Add to game** as usual.

## 🖼️ Images and mockups are made by ChatGPT
Every picture the helpers make comes from ChatGPT's image generator (gpt-image-2), not Claude: 3D reference sheets,
**UI mockups** (the UI Builder makes `vault/design/mockups/<screen>.png` before building a new screen, then matches it),
**thumbnails** (staged in Studio, then two polished 16:9 versions), icons, textures, flipbooks and UI layer images
(saved to `vault/art/`, then uploaded through the Assets flow). Helpers look at every result and redo it (max 3 tries).
- **Default: your ChatGPT plan.** It runs through Codex's built-in image generator, so install Codex
  (`npm i -g @openai/codex`) and sign in with ChatGPT. **Setup → ChatGPT for images and mockups** signs you in and
  **Make a test image** checks it. No key needed. Images use your ChatGPT/Codex limits about 3-5x faster than text.
- **Big batches:** set `"image_engine": "api"` and your own `"openai_api_key"` in config.json (pay per image,
  `"openai_image_model"` defaults to `gpt-image-2`). The key only goes to api.openai.com.
- `"image_engine": "off"` goes back to SVG drawings and copy-paste prompts.
- Who can make images: Asset Artist, UI Builder, VFX & Animation, Cinematic Builder, Modeler (`"image_access"`).
  Helpers on the Codex engine use `$imagegen` directly.

## Live events 📅
Plan panel → Live events: 2x coins weekends, limited-time items, holiday themes. The app writes the schedule to
`src/shared/config/LiveEvents.luau` (UTC times). With "build it" on, the Planner splits the work: an EventService that turns
events on and off by the clock (the server decides, never the client), a countdown banner, decorations. Publish once after
it's built; the schedule then runs itself.

## Day and night look ☀️🌃
The button next to your name at the top switches the look: **Auto** (follows your clock: night from 7pm to 7am),
**Day** or **Night**. Night turns the lights down in the office, and the panels
go dark. It's saved per device. (Not the same as 🌙 Night shift, which keeps helpers working while you sleep.)

## Setup checklist ✅ and the Studio check 🛑
Setup › **Setup checklist** checks everything for real (Claude Code + sign-in, the Studio connection in
config.json, Rojo/Selene/StyLua, the Rojo plugin, Rojo syncing, Blender, the upload folder, the update key) and gives
each problem a button: **Install**, **Open sign-in**, **Add it for me**, **Start syncing**, **Copy folder path**…
Before a Studio helper starts a job, the app checks that your place is open in Studio and Rojo has put your code in it.
If not, those helpers wait and one card tells you what to do (**Check again** / **Go ahead anyway**); they start by
themselves once it's fixed. Turn it off with `"studio_preflight": false` in config.json.
Talking to one helper directly? It now gets the team's open work and coordinates with the owners, the Director
hears about it, and **👑 Send to the Director instead** hands bigger requests to the Director.

## Questions are buttons 🙋
When a helper needs YOU to decide something, a card pops up on the left with 2-4 answers: click one (or
"Something else…" to type). The helper gets your answer and carries on; it keeps working on everything else
meanwhile. With 🤖 Autopilot on, the Director clicks for you (logged in vault/decisions.md).

## Helpers talk to each other 💬
Before asking you, helpers ask the teammate who owns it: `ask_teammate` gets a quick answer back right away
(a file path, a value, an asset id), `assign_task` hands over real work. When a teammate finishes a job another
helper gave them, the one who asked wakes up and carries on. You only get asked for what only you can do: your
Roblox account (publishing, Studio settings, an upload that keeps failing), Robux, or the game's direction
(and with 🤖 Autopilot on, the Director takes those too).

## Reverse-engineer a game 🔍 (rea-games)
Plan › Genre templates and references: paste a game link and/or screenshots, press **🔍 Reverse-engineer it**.
The Scout gathers how it plays (rules, timings, prices, each marked observed or estimated), the Planner writes
`vault/research/<game>/GAME.md`, then plans a clean rebuild: a pure Luau rules module + `tests/rea_<game>.luau`
that prove it matches the spec (and fail when broken on purpose), with your own name and look on top. You can also
just tell the Planner "rea this game". Behavior only: no art, names or code from the original.
Based on [erkamyaman/rea-games](https://github.com/erkamyaman/rea-games) (MIT, see THIRD_PARTY/). Their
frame-by-frame recorder is for open-source browser games and runs from a terminal; the skill explains it.

## Autopilot 🤖 (when you're away)
Press **🤖 Autopilot** at the top. While it's on, helpers stop asking you questions and make the sensible call
themselves (big calls go to the Director). The Director approves or sends back plans, reviews previews, and unblocks
stuck tasks every minute. Every decision is one line in `vault/decisions.md`, so you can check them later.
Still yours: uploads only your account can do, Robux, and publishing (never automatic). Turn it off when you're back.

## Updates ⬆️
Setup › **Updates** checks your GitHub repo (`update_repo` in config.json, private by default) every 6 hours.
When a newer version exists, a green **⬆️ Update** button shows next to the Studio line. One click downloads it,
replaces only app files, brings the newest **starter model library** (`library/`), backs up every replaced file into
`backups/<time>/`, and restarts the village (start.bat restarts on exit code 42).
Never touched: `config.json`, `workspace/` (your game), `games/`, saves, `checkpoints/`, `.venv`, and `library/mine/`.
**Blender animations upload too:** helpers export the animation's keyframes next to the FBX
(`models/anims/<Name>.anim.json`, blender-pipeline's `export_anim_json.py`), and the app turns them into a Roblox
KeyframeSequence (`<Name>.rbxmx`, `anim_rbxmx.py`) and uploads it as an Animation. Works for R15 rigs (bone names =
part names) and skinned meshes (bone names = the mesh's bones). The helper playtests it; if one ever looks mirrored or
twisted, import that one by hand in the Animation Editor.
Private repo: paste a read-only GitHub key in Setup › Updates › 🔑 Update key (fine-grained token, only this repo,
Contents: Read-only). It's saved in `.update-token` on this PC only.
**Library:** the Library's "Your assets" now also shows the starter pack (Luau scripts that build a model in Studio) and
anything you drop into `library/mine/` (.rbxm, .rbxmx, .fbx, .obj or .lua). Press Add and a helper puts it in the game.

## Tasks, Live now and Library 📋📦

- **Live now** (above the dock): every helper that's working right now, what it's on and for how long. Click one to
  open its live view. The ⏸️ button pauses everyone.
- **📋 Tasks**: one live list of every task: *Working*, *Up next*, *Needs a look* (blocked or paused) and *Done*, with
  who asked, when it started and an **Open** button. Search it, or set **Helpers at once** (Auto, 1, 2, 3, 5) to limit
  how many helpers work at the same time. Extra jobs wait in line. **Pause all** holds every new job; anything already
  running finishes first.
- **📦 Library**: *Your assets* (saved store finds, uploaded asset IDs, Blender exports in `workspace/models`, approved
  builds) and the **Creator Store** (Roblox's free models, pictures and audio, with Stud / Stylized / Realistic
  filters). Press **＋ Add to game**, optionally say where, and the right helper (Modeler, UI Builder or Sound
  Designer) inserts it. For store models the helper deletes any hidden scripts, anchors it and fits it to the style
  guide. ☆ saves a find to your assets.

## One-click Studio check 🧪
Setup → **🧪 Full Studio check** runs the connection test, then through your real Studio MCP: makes, finds and deletes
an invisible test part, runs the phone/performance audit, then Rojo build + Selene + StyLua and the Luau game logic
tests. Every step shows ✅ / 🟡 / ❌ with the reason. If everything is ✅, the helpers can really build in your place.

## Is everything connected? 🔌
Setup → **🔌 Test connections** (it also runs by itself when the app starts). For each MCP server it actually starts
the server, lists its tools and calls a harmless read-only tool (like `get_studio_mode` / `get_scene_info`), so:
✅ = Studio/Blender really answered, 🟡 = the server runs but Studio/Blender isn't open or its plugin is off,
❌ = not set up / not installed / crashed (the reason is shown). It also checks Rojo (and whether `rojo serve` is
running), Selene/StyLua and Codex sign-in. Tick "also ping Claude" to test your Claude sign-in (costs under a cent).
The header light uses this result. From a terminal: `python verify.py` (or `python verify.py --claude`).
Turn off the startup test with `"verify_on_start": false`.

## Closing and reopening 💾
Everything saves automatically (every few seconds, to `workspace/vault/state/session.json` + the vault):
chats, stats, the mission timer, the plan, the board, assets, previews, engines, and each helper's actual
conversation (Claude sessions and Codex threads are resumed, so they remember what you talked about).
If you close the app mid-job, the next time you open it you get **👋 Welcome back** → **Resume work** restarts
interrupted jobs and continues the plan from the phase it was in. **Not now** puts them back on the board as to-do.
(Only one rule: close the app, not Studio, while agents work. Studio changes they already made stay in your place.)

## Blender 🧊 (optional)
1. Install Blender and `uv`, then run `uvx mcp-for-blender==2.7.0 setup` (installs the Blender addon).
2. Copy the `blender` entry from `config.example.json` into `config.json` (`mcp_access` gives it to the Modeler,
   Asset Artist and VFX & Animation).
3. In Blender: Edit > Preferences > Add-ons, enable **Interface: MCP for Blender**. Its server starts whenever Blender
   opens, so just keep Blender open while the helpers work.
Agents then build meshes from blueprints, clean AI-generated models, rig/animate, take viewport screenshots for the
Critic, and export FBX to `workspace/models/`. Blender only handles one agent at a time, so the app makes them take
turns (you'll see "waiting for blender"). Importing an FBX into Studio and uploading it needs your account, so it
arrives as a request in 🎨 Assets with the file path.

## Night shift 🌙
Press **🌙 Night**, set hours, max spend and max tasks. The team keeps working the board while you sleep; when they run
out, the Director queues up to 3 small, safe jobs (bugs, polish, reviews, research). It stops at the first limit and
writes `vault/reports/<date>.md`. Agents never approve plans, upload assets or publish. Those pile up in **“need you”**.

## Debates 🗣️
Plan panel → **Team debate**. Pick a question (presets: monetization, core loop, art style) and 3 helpers. Each argues
one side, the Director judges and gives **3 buildable features**, saved in `vault/debates/`. **Send to Planner** turns it into a plan.

## Previews 👀 (preview first, install second)
For weapons, effects and characters, agents build `vault/previews/<Name>.html` (3D preview with a button per move)
and `installers/<Name>.lua`. Review them in **🎨 Assets → Previews**: approve (they install + playtest + critic review)
or ask for changes.

## Critic loop 🧐
Visual work goes builder → Critic → fix → Critic (max 3 rounds). Want a stronger critic? Put a model name in
`"agent_models": {"critic": "..."}` in config.json.

## Explore mode 🚶
Press **Explore** to spawn in as your own blocky avatar. `WASD` walk, `Shift` run, `Space` jump, drag to look,
`E` (or 💬 on phones) to talk to the helper you're standing next to. Phones get a joystick. The Planner is on floor 6.

## Build with friends 👥
1. In `config.json` set `"password"` (full control) and, optionally, `"viewer_password"` (watch + walk only).
2. Start the app, run `share.bat` / `./share.sh`, send the `https://….trycloudflare.com` link.
3. Everyone types a name and picks a color. You see each other walking around, the online bubbles in the top bar,
   and every message/approval shows who did it ("Sam approved the plan").
For the game files themselves, put `workspace/` in a private GitHub repo. In Studio, Team Create lets several
people edit the same place live.

## ChatGPT / Codex brain 🟢
Any helper can run on OpenAI Codex instead of Claude: open its card → **Brain: ChatGPT · Codex**.
Setup: `npm i -g @openai/codex`, run `codex` once and sign in with ChatGPT. Optional `"codex_model"` in config.json,
`"default_engine": "codex"` to make it the default, or `"agent_engines": {"scout": "codex"}` per agent.
Codex agents get the same persona, skills folder, Studio MCP servers and vault. Differences: their file lanes are
*flagged* (🚧) instead of hard-blocked (Codex's sandbox limits them to `workspace/`), and they do team actions by
writing `@assign`, `@asset`, `@board` lines that the app turns into real handoffs.

## Obsidian 📓
`workspace/vault/` is a plain-Markdown folder. In Obsidian: *Open folder as vault* → pick it → start at **Home**.
You can read and edit everything the agents write (plan, tasks, bugs, research, logs); they read your edits next turn.
The Obsidian Git plugin can sync it through the same GitHub repo.

## New here? Press ❓ Help
The first time you open the app, a 9-step tour walks you through it (team dock, Planner, approving plans,
the board, asset requests, attaching screenshots, connecting Studio). Replay it any time with **❓ Help**.
Every agent's chat also has example buttons, so you always know what to type.

## Screenshots and videos
- **You → agents:** press 📎 in any chat to attach screenshots or videos (references, bug clips).
  Videos are cut into 12 frames + a contact sheet (needs ffmpeg) so the agent can "watch" them.
- **Agents → you:** Studio screenshots agents take during playtests show up in their chat and the Feed.
  Click one to see it big.

## Assets panel (things only you can do)
Agents can't upload to Roblox or run paid AI generators. When they need a texture, flipbook, icon, sound,
3D model or animation they call `request_asset`, and it appears in **🎨 Assets** with a ready-to-paste prompt.
Generate it, upload it in Roblox, paste the id → it's written to `src/shared/config/AssetIds.luau`
and the agent that asked gets pinged to wire it in. Until then, code uses placeholders.

## How a round works
1. Open the **🧭 Planner** (floor 6, or the dock) and describe what you want.
2. It writes `vault/plan.md` and sends a plan: tasks per agent, in phases.
3. The **Plan** panel pops up. **Approve & build**, or type what to change and hit **Request changes**.
4. Approved plans run phase by phase (foundations → features → checks). Every task shows on the **Board**.
5. When it's done, the Director posts a summary. Talk to any agent directly for small stuff.

## What makes the agents actually do their jobs
- **Lanes are enforced in code**, not just asked nicely. Each agent can only write to its own folders
  (UI Builder → `src/client`, Scripter → `src/server` + `src/shared`, testers → only `vault/`…). Anything else is blocked
  and shows a 🚧 toast. See `writes` in `agents.py`.
- **Studio access levels:** *build* agents can create/edit, *test* agents can playtest/screenshot/send input but not build,
  *read* agents can only look. **Nobody can publish your live game.**
- **Team tools** every agent has: `assign_task` (real handoffs, max 4 deep, max 4 queued per agent), `board_update`,
  and `run_checks` (Rojo build + Selene + StyLua) so "done" means it builds and lints clean.
- **Skills:** each agent loads the skills for its job (Skills tab on its card). 57 bundled.

## Sounds 🔊 (SFXMint)
The Sound Designer, UI Builder, VFX and Cinematic helpers can search **SFXMint**, a library of 4,000+ free CC0
sound effects (button clicks, coins, explosions, weapons…), with no account or key. When one of them picks a sound,
`save_sound` downloads it into the game's `audio/` folder (sfxmint.com links only, max 10 MB) and adds an asset request,
so it gets uploaded to your Roblox account like any other asset (automatically if auto-upload is on). Each sound's
source link goes in `vault/sounds.md`. Optional: put an SFXMint key in `config.json` as `"sfxmint_key"` to let them
generate brand-new sounds from a description too. Turn it off with `"sfx_enabled": false`; choose who gets it with
`"sfx_access"`. It shows in Setup.

## Simple layout
The screen keeps only what you use most; everything else is one tap away and works the same underneath.
- **Top bar:** your game (▾ to switch or start a new game), what's working and what it costs, **need you** (only when
  something waits for you), **🧭 Plan**, **📚 Knowledge** and **☰ More** (Tasks, Asset requests, Create, Activity
  feed, Asset library, Night shift, Autopilot, Day/Night look, Setup, Help). A dot on More means something inside it
  has news.
- **Dock:** Walk around, the 🧭 Planner and 👑 Director, plus any helper that's working. **👥 All helpers** shows
  all 17.
- **Knowledge:** Walk into the Library, Research a game and Search up front; Player stats, Training & exam and the
  Weekly digest one tap below; filters and maintenance tools folded away; handbooks and game studies on top, the
  26 topic books folded at the bottom.

## Training the helpers 🎓
- **👍/👎 on finished jobs.** Under every job a helper finishes (in its chat, and on Discord for jobs you asked
  there) you can rate it. 👎 asks what was wrong; the next self-improvement review turns it into a rule for that
  helper. 👍 saves the job as a **good example** in the Library that this helper sees on similar tasks.
- **Learning from your own updates.** A week after each plan finishes, the app compares your game's real numbers
  (day-1/day-7 retention, playtime, players, revenue; visits if there's no analytics key) for the 7 days before vs the
  7 days after, and saves the result as a Library page for that game. The Planner and Director read these before
  planning the next update. Code only, no AI. Each page says what it can't prove (weekends, ads, other changes).
- **The agent exam.** Library → 🔁 Self-improvement → 🎓 Agent exam. 20 fixed small tasks (6 in the quick exam) in
  `evals/exam.json`, graded by code: the Studio quality check plus the Bug Tester's done-when checks. 100 points for
  a first-try pass, 20 less per fix round, up to 40 for a failed task's met checks; tasks the tester couldn't verify
  aren't counted. It shows the score, the change since last time and what changed in between (learned rules, AI
  models, helper instructions). It runs only in its own "Agent exam" game: press **Get exam game ready**, open an
  empty Baseplate in Studio, then **Quick exam**. A quick exam is 6 real jobs, so it costs what 6 jobs cost.

## Build quality checks ✅
Two things now stand between a builder saying "done" and the task counting as done.

**1. Automatic Studio check (no AI, no tokens).** Before and after every build job on the board, the app runs a
read-only Luau scan in Studio and compares the two. Only problems the job *added* count, and a problem is blamed on
one job only, even when helpers work in parallel.
- **Must fix** (the task goes back to the builder): parts that would fall when the game starts (`loose_part`, unless the
  part has an `AllowLoose` attribute or sits in a character/vehicle), exact duplicate parts stacked on each other, and UI
  that is off-screen on a phone (844×390 with the top bar).
- **Advice** (logged, never blocks): colors or materials outside `vault/style.json` (the Asset Artist writes it), tap
  targets under 40 px, UI under the top bar, TextScaled with no size limit, heavy particles, too many parts or lights.
- If Studio isn't open or the scan errors, the check is skipped. It never blocks because of itself.
- Setup → **Build quality check → Run check now** runs it once and shows what it found.

**2. "Done when" checks.** The Planner gives each build task 2–4 checks a person could verify ("Pressing Shop on a phone
opens the shop"). They show under the task in the Plan panel. When the builder finishes, the Bug Tester checks each one
in Studio (play mode or inspecting). Failed checks and script errors during play go back to the builder with the
details. After 2 fix rounds the task is marked blocked with what's still failing, so you see it. If the tester can't
verify a check (no Studio), the task still counts and the board says it wasn't verified.

Settings in `config.json`: `quality_checks` (default `true`), `quality_check_roles` (which helpers get checked),
`acceptance_checks` (default `true`), `fix_rounds` (default `2`).

## How it connects to Roblox Studio (MCP)

```
 Browser (village)  <--websocket-->  app.py on your PC
                                        │  one Claude agent per building (Claude Agent SDK)
                                        ▼
                         Roblox Studio MCP server  (built into Studio, runs on your PC)
                                        ▼
                         Roblox Studio with your place open
 + Rojo: agents write code files in workspace/src  --rojo serve-->  Studio
```

- **MCP** (Model Context Protocol) is a standard plug that lets an AI call tools in another app.
  Roblox Studio has an MCP server built in. It gives the agents tools like: run Luau code live,
  start/stop playtests, read the output log, take screenshots, create/edit instances.
- `app.py` reads the `mcp_servers` block in `config.json` and hands it to every agent. The agent
  starts the Studio MCP program itself and talks to it over stdio. Studio then does what was asked.
- **Code goes through Rojo, not MCP.** Agents write `.luau` files in `workspace/src`, Rojo pushes
  them into Studio. MCP is for the live stuff: building parts, playtesting, reading errors, screenshots.
- Everything runs on YOUR computer, because Studio does. The website only shows it.

### Turn it on
1. Update Roblox Studio and open your place.
2. Studio → **Assistant** → **…** → **Manage MCP Servers** → enable the server.
3. Copy the `Roblox_Studio` JSON it shows you (the command path differs on Windows/Mac).
4. Copy `config.example.json` over `config.json`, paste that command into `Roblox_Studio`.
   Keep the `robloxstudio` entry too (Chrrxs MCP, installs its own Studio plugin, needs Node).
5. Restart `app.py`. The top pill turns 🟢 "Studio connected".
   Docs: https://create.roblox.com/docs/studio/mcp

## Setup (one time)
1. Install Python 3.10+ and Node 18+.
2. `npm i -g @anthropic-ai/claude-code`, run `claude` once and log in. Agents use this login.
3. Studio MCP, see above.
4. Toolchain: install Rokit (github.com/rojo-rbx/rokit), then in `workspace/` run `rokit install`
   (Rojo, Selene, StyLua, luau-lsp). Install the Rojo Studio plugin, run `rojo serve`, click Connect.
5. ProfileStore is already bundled. In Studio: Game Settings → Security → enable Studio Access to API Services.
6. `config.json`: set `project_name`, `mission`, `mission_hours`, and a `password`.
7. Write your game idea in `workspace/vault/project.md`.
8. Run `setup_skills.bat` (or `.sh`) to update skills and add the two non-bundled skill packs.
9. Open the **Setup** panel in the app: it shows what's connected and what's missing.

## Run
`start.bat` / `./start.sh` → http://localhost:8000

## Use it from anywhere (website)
1. Set `"password"` in config.json (required!).
2. Start the app, then run `share.bat` / `./share.sh`.
3. It prints a link like `https://random-words.trycloudflare.com`. Open it on your phone/laptop, log in.
   The link changes every time; for a permanent one, set up a named Cloudflare tunnel.
Your PC has to stay on with Studio open, because the agents run there.

## Round 3 videos (notes in `workspace/vault/research/video-notes-round3.md`)
| Video | Became |
|---|---|
| AI agents build my game while I sleep | Night shift, “need you”, Critic, `sticky-game-patterns` |
| Make Claude learn game design | `game-research-sprint` (Scout → techniques → apply-to-our-game.md, read by the Planner) |
| 3D model blueprint workflow | `model-blueprints` + `vault/blueprints/_template.md` |
| Animation Critic Method | 🧐 Critic agent + `critic-loop` |
| Best monetization methods | 🗣️ Debates + `monetization-debate` |
| Sword + VFX with Claude | `preview-then-install` + 👀 Previews |

## Techniques from YorusDevs (youtube.com/@YorusDevs)
His videos on building a Roblox game with AI became 8 skills, credited to him inside each one:
| Skill | Who uses it | From his video on |
|---|---|---|
| `vfx-flipbooks` | VFX, Asset Artist | white-mask 4x4 flipbooks, glow/body/core layers, the edge check |
| `ui-layered-components` | UI Builder, Asset Artist | layered images, 9-slice, one motion table, post-import checks |
| `ai-3d-model-pipeline` | Asset Artist, Modeler | 232 AI models: references per part, triangle budgets, dry run, one Blender script |
| `animation-acceptance` | VFX & Animation, testers | feet on floor, hands on grip, no blade through body, R15 + R6 |
| `ai-sfx-pipeline` | Sound Designer | style line, price first, silence/late-hit checks, random take + pitch |
| `self-playing-trailer` | Cinematic Builder | the game plays its own trailer: beat grid, rehearsal, thumbnails from shots |
| `modular-map-kits` | Modeler | one complete slice first, hero piece sets the style, avatar-scale checks |
| `asset-requests` | all builders | how agents ask you for assets |
The breakdown of his videos by github.com/G3LO1/gelo (MIT, docs/yorusdevs-rollout.md) helped map techniques to timestamps.

## GitHub repos this is built on
| Repo | Used for |
|---|---|
| Roblox built-in Studio MCP (create.roblox.com/docs/studio/mcp) | building, scripts, explorer |
| github.com/Chrrxs/robloxstudio-mcp | solo + multiplayer playtests, screenshots, input, logs (Playtester/Bug Tester) |
| github.com/MadStudioRoblox/ProfileStore | player data with session locking, **bundled** in `src/server/lib` |
| github.com/rojo-rbx/rojo + rokit | file → Studio sync, toolchain pins in `workspace/rokit.toml` |
| github.com/Kampfkarren/selene, JohnnyMorganz/StyLua, luau-lsp | lint/format/type checks behind `run_checks` |
| github.com/nonlooped/roblox-suite (MIT) | 16 skills, bundled |
| github.com/gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0) | roblox-luau, roblox-studio-workflow, roblox-characters, roblox-simulator-economy, bundled |
| github.com/TabooHarmony/roblox-brain (MIT) | v3 (2026-12-02): analytics, architecture, building (now incl. lighting), camera, debugging, input, monetization, performance, publish checklist, security, text (chat + localization), ui, growth (incl. live ops); game-design + player-psychology kept from v2, bundled |
| github.com/RobLe3/cc-blender-skill (MIT) | blender-modeling, blender-materials, blender-export, reference-to-3d for the Modeler, bundled without their helper scripts |
| github.com/bradautomates/claude-video (MIT) | watching gameplay videos for research (`vendor/watch`, cookie options and installer removed, see its NOTICE) |
| github.com/brockmartin/roblox-game-skill, sentinelcore/roblox-skills | installed by `setup_skills` (no license, so not bundled) |
| github.com/isaiahagi/roblox-ai | reference library (images + CC0 sounds), downloaded by Setup at an audited commit, not bundled (no license; only `sfx/cc0-audio` is CC0) |
| Also worth a look | ByteNet / Blink / Zap (faster networking), BloxForge, Roqer (other Studio agents) |
The reference shelf and the cloud library are credited in `THIRD_PARTY/reference-shelf.md`.
Licenses are in `THIRD_PARTY/`.

## Skills (workspace/.claude/skills)
From the TikToks you sent:
- `roblox-studio-loop` - run code live → playtest → read logs → screenshot → fix (Studio MCP)
- `roblox-boilerplate` - src layout, networking (Remotes + Packets), playerdata (Profile + Schema)
- `rojo-sync` - code lives in files, Rojo syncs to Studio
- `profilestore-data` - session-locked player data with ProfileStore
- `devforum-research` - DevForum + docs before guessing (bug reports, scripting support, resources)
- `roblox-monetization` - passes, dev products, safe ProcessReceipt, Robux → DevEx, commissions
- `playtest-feedback` - play like a new player, score first 10s/60s, clarity, juice, boredom
- `roblox-cinematics` - camera point parts, cutscene controller, letterbox, skip, trailer shots
- `game-economy` - pacing targets, cost curves, faucets vs sinks

Also installed from GitHub (already included, reviewed):
- `roblox-luau` from gamedev-skills/awesome-gamedev-agent-skills
- the full nonlooped/roblox-suite: roblox, roblox-core, roblox-networking, roblox-datastores,
  roblox-gamepasses, roblox-user-interfaces, roblox-vfx, roblox-animation, roblox-audio,
  roblox-physics, roblox-npcs, roblox-teleport, roblox-testing, roblox-mcp, roblox-rojo, roblox-open-cloud
`setup_skills.bat` just updates them to the newest version.
Each agent's card has a **Skills** tab showing what it uses. Edit them any time.

## Notes
- Agents change Studio without asking first, so save a copy of your place before big jobs.
- One job at a time per agent; extra jobs wait in line. Agents can't run shell commands.
- Add agents in `agents.py` (they get a house automatically). After editing, run `python make_demo.py`.
- `static/index.html?demo` shows the simulated demo locally.

### Phase saves, undo, and job budgets

Install Git and the Luau CLI on the host and make them available on PATH. Run
`rokit install` in `workspace/` for the project toolchain. Verify Luau with
`luau tests/game_logic.luau` from that directory.

Every phase saves a ZIP in `checkpoints/` and tags its source in the private
Git repository at `checkpoints/source-history/`. The ZIP includes source, tests,
installers, models and saved workspace-root place files. With Rojo installed
and no saved place file, the host builds a place from the Rojo project.
Save Studio-only edits to a workspace-root .rbxl or .rbxlx before the phase;
an unsaved live Studio scene is outside the file snapshot.

Open Plan, or a helper's Work tab, and select **Undo to start of phase** after
workers have finished. Undo restores the selected phase across the whole
project. Download the pre-undo backup from Plan to recover the files you
replaced. Reopen the restored place file in Studio to use its saved scene.

**Daily limits and routing** are configured in `config.json`. Restart the
host after changes. For example:

```json
{
  "daily_helper_jobs": {"default": 10, "critic": 3},
  "daily_helper_usd": {"default": 0, "critic": 1.50},
  "job_models": {
    "claude": {"simple": "haiku", "strong": "sonnet"},
    "codex": {"simple": "gpt-5.4-mini", "strong": "gpt-5.4"}
  }
}
```

Zero disables that limit. Job counts cover both engines. A Claude job receives
the remaining daily allowance as its SDK budget. A missing cost result holds the
reserved balance until the host's next local day. The ledger uses provider-reported
costs, including failed turns. Codex exposes no USD total here, so a helper with
a positive dollar cap cannot start a Codex job. Use its job-count limit instead.
Planner, Critic and tasks mentioning design, implementation, debugging or review
use the strong model. Other tasks use the simple model. Clear a routing entry
to fall back to the existing helper or engine model. The Live tab records the
chosen model. Use model names available to your signed-in accounts.

### Plan tools, reusable parts, and helper cards

**Plan → Genre templates and references** opens five editable-by-feedback plan
starters: Simulator, Tycoon, Obby, Tower defense and Horror. Select a lighting
preset and create a draft. Approval starts the build. Each plan receives a
polish phase and a final first-minute playtest.

![Genre and lighting selectors, reference link and screenshot controls](docs/screenshots/genre-template.png)

For a reference breakdown, supply a game URL, up to four screenshots, or
both. Scout records the core loop, first minute, UI and monetization under
`workspace/vault/research/`. Planner receives that report to propose an original plan.
A private or inaccessible reference may require screenshots.

In **Assets**, save an approved preview with its installer into the shared
parts library. **Copy to workspace** brings a versioned installer into
`workspace/installers/library/` for a helper to use in an approved build.
The host keeps parts in `parts-library/` beside the app, independent of
the current game. Copy that directory to move the collection to another host.

The **Work** tab shows board assignments and source changes in the helper's
write lanes since the current phase save. Shared lanes can include another
helper's changes. **Score** shows performance, errors and cost. **Rules**
saves editor instructions for subsequent jobs. **Gallery** collects screenshots
and previews. The last tab follows each helper's role and reads the game's
actual files and tasks. For example, Economy chart plots prices from Items.luau.

![Economy Designer card with prices from the current game catalog](docs/screenshots/economy-card.png)

The local app runs all `workspace/tests/*.luau` scripts before recording a
successful job. The starter suite covers currency, isolated player data,
restored balances and duplicate purchase receipts. Missing Luau or a failing
test blocks completion. DataStore persistence, live Roblox purchase delivery,
lighting appearance and Studio playtesting require a connected test place.
Disk-backed controls are available in the local app. The hosted demo remains
a simulation.

## Reference shelf, cloud library and your quality bar

- **Reference shelf** (`shelf.py`, `library/reference/`, 8.2 MB): Roblox's official docs and API plus 26 hand-picked vaults (building,
  UI, animation, VFX, game logic, game design, incremental games, lessons from shipped games). Helpers use it through `search_knowledge` / `read_knowledge`; two
  matching lines come with each job. It works offline. Switch: `"reference_shelf": false`.
- **Cloud library** (`cloud.py`, `library/cloud/`): 2,500 checked pictures, 2,180 sounds and 2,242 free 3D model files (20 of them animated monsters) stay on GitHub. A file is
  downloaded when it's needed, checked against its git id, and kept in `knowledge/cloud` (300 MB at most, `"cloud_cache_mb"`).
  Switch: `"refs_cloud": false`. If you have the old 1 GB copy, Dashboard > References has a button to remove it.
- **Your quality bar**: 120 approved pictures come first in every reference search. 👍 in Dashboard > References adds or removes picks.
- Refresh the lists: `tools/build_reference_shelf.py`, `tools/build_cloud_list.py` (scan new commits first).
- **Brancusi** (`brancusi.py`, optional): Setup > Install Brancusi puts a Blender modelling skill on this PC (needs Blender 5+). The Modeler then
  builds detailed props, machines, shops and trees, checks them, and exports an FBX sized for Roblox. You may sell what it makes; the skill
  itself may not be passed on, so every friend installs their own.
- **3D menus**: the UI Builder can use a ready module for menus that float and tilt in 3D (`immersive-ui` skill, pictures U17 to U21).
- **Effects standard**: approved/A7 to A17 (TwitchFizzyyyz) is what every effect and every new animation source is compared with. The VFX helper
  can put the effect player, six finished effects and 125 textures into a game (`add_vfx_kit`).
- **Credits**: when a helper uses something whose license asks for a credit, the exact line lands in the game's `vault/credits.md`. Copy it into the
  game's description or a Credits screen before you publish.
- **Find more vaults**: ask the Scout ("find more vaults about combat animation"), or paste a GitHub link in Dashboard > References >
  Knowledge vaults. The app scores it (`tools/vault_score.py`, no AI, nothing is run) and asks you before adding; yours are kept in
  `knowledge/vaults/` and can be removed there. The Scout follows the `vault-finder` skill.
