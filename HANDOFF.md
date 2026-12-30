# WeBuildIt: developer notes

Read this first if you're a developer or an AI (ChatGPT/Codex, Claude, anyone) picking up this project.

## Current state (2026-12-28)

- Everything is in `main` (merged 2026-12-28, pull requests #1 to #11). The version before all of this is `329434d`. The branches named below are merged too.
- `tune/agent-review`, `feature/shared-knowledge-library` and `tune/roadmap-2` are merged into main (ask Neo before deleting).
- Tests: `python -m pytest -q` with `luau` on PATH: 421 passed, 1 skipped (needs rojo). Browser: `tools/e2e_team.py` (five steps, up to four people and
  four computers), `tools/e2e_2d_ui.py`, `tools/e2e_library_ui.py`, `tools/soak_team.py [minutes]`.
- STILL NEEDS REAL COMPUTERS: see "What nobody has tested yet" below.

## Playing together and the office (2026-12-28, branches `team/step1-invites` to `team/step5-proof`)
**Files**
- `team.py`: the store (`team/team.db`, SQLite, one writer, versioned `SCHEMA`: only add to the end). People, devices, invites, requests, reviews, receipts.
  Only SHA-256 digests of links and sign-ins are kept.
- `teamweb.py`: every request and live message passes here first. `GUEST_GET`, `GUEST_POST`, `GUEST_WS`, `GUEST_EVENTS` are allow-lists; `test_every_route_was_thought_about`
  fails when a new route is open for guests by accident. `do()` holds all commands (one `POST /team/do` with a request id, so nothing runs twice).
- `live.py`: numbered live messages (`Log`), one waiting line per open page (`Peer`). A page reconnects with `?epoch=&after=`.
- `runs.py` + `runner.py`: friends' computers. Lease 75 s, sign of life every 15 s, `fence` counts attempts. A result becomes a *change* (proposal) with the hash of every
  file it started from. `add` / `take_back` / `combine`; `intents` + `repair()` undo a half-written change at the next start.
- `static/team.js` (panel), `static/join.*`, `static/directory.js`, `static/floors.js` (who sits where), `static/world.js` (the office).

**Decisions worth knowing**
- Solo is unchanged, except: without a password the app only answers on this PC (or the home network with `"lan": true`), other websites can't connect to it, and helpers can't read
  `config.json`, `prefs.json`, `.update-token`, `games.json` or `team/`.
- Sharing pins one game. Passwords don't count while sharing. The first owner is whoever presses Share on the host PC itself; lost sign-in: `python app.py --owner-link`.
- Guests see chats only from after sharing started, never usage, settings, setup, Knowledge or other games.
- A guest's request on the host's plan needs the owner's click, or a daily allowance (Claude helpers only: Codex can read more of the disk).
- Approve and Install are separate in a shared game, and Autopilot decides nothing while others are in it.
- `runner.py` starts `claude` with only Read, Glob, Grep, Edit, Write, no user settings and no MCP. Checked against the real program: reads and writes outside the job folder, links and shell are refused.
  Codex on friends' computers is not supported yet.
- Config (all optional): `team_max_people` (4), `team_max_jobs` (4 at once).
- The office draws only on change (`need()`); `__world.info()` gives the numbers the tests use.

**What nobody has tested yet**
1. Two or more real computers over a real tunnel (Quick Tunnel or named), and Windows or macOS for `runner.py`.
2. `runner.py` with a real Claude sign-in and real answers.
3. Studio: Rojo bringing an added change in, Install from a review.
4. Real graphics cards and phones. All 3D numbers come from a machine without a graphics card.

**Rollback**: "Make solo again" in Team, then go back to the older version. `team/` can stay, older versions ignore it. Copies of the database before a schema change are in `team/backups/`.

## Phase 4 of the upgrade: cleanup (2026-12-28, branch `phase4/cleanup`)
- One bad websocket message no longer ends the connection: `ws_main` runs `listen()` in a loop, logs the error and sends a note.
- The code tests (`logic_gate`) only judge a job if files in src/ or tests/ changed during it (`code_state`). Before, a chat with
  the Planner "failed" when Luau was missing or someone else's test was broken.
- Undo asks in the page (`askYes`), not with a browser pop-up. "Clear done" says when there is nothing to clear.
- Every visible button pressed in 2D, demo and real server, both sizes: no page errors, no dead buttons found.

### Roadmap: needs the owner's PC
1. Exam baseline: run the exam (📚 → More → Exam) once on the real setup to get the first score to compare against.
2. Studio verification: 🧪 Full Studio check; run `tools/quality_audit.luau` and a `phone_ui_check` during a real
   playtest (Luau errors in the new ScrollingFrame/play-mode code would show here); try an Undo on a real job; drop
   the UI kit into a test screen and look at it on the phone emulator.
3. Skills pin: `skills-lock.json` entries still need pinning/scan on the owner's machine (setup_skills runs skillscan).
4. Confirm `npx -y @chrrxs/robloxstudio-mcp@3.7.0` and `uvx mcp-for-blender==2.7.0` start fine on Windows; bump pins
   by hand only after a scan.

## Phase 3 of the upgrade: better builds (2026-12-28, branch `phase3/better-builds`, on top of Phase 2)
- `tests_fake/roblox_env.luau` + `roblox_sim.py`: a pretend Roblox for the real Luau CLI. Names are checked against Roblox's API list
  (`roblox_api.json`). `test_studio_sim.py` runs both audits, every rule and the UI kit in it. Not covered: physics, looks, real layout.
- Fixed before the first live run: `phone_ui_check` asked robloxstudio-mcp for the client in a way it ignores (`target`), its
  wrapped output couldn't be read (`quality.parse`), the example's "PASTE THE COMMAND" server was picked over a working one
  (`studio_server`), an empty tester checklist counted as passed.
- UI kit: shop cards get a real height, Buy / close / tab buttons are 44+ px on a 667x375 phone.
- New audit advice (never blocks): `floating_model`, `detached_piece`, `models_overlap`, `odd_size`, `heavy_model`, `too_dark`,
  `too_bright`, `thick_fog`.
- `accept_plan` asks the Planner once for missing `done_when`. `ui_review`: Critic vs approved mockup, two fix rounds, then buttons.
  A file with "draft" in its name isn't an approved mockup. Tasks shows who checked a task (`checked_by`).
- STILL NEEDS LIVE STUDIO: one real job, `phone_ui_check` in a playtest, the kit on the phone emulator, Undo, the quick exam.

## Phase 2 of the upgrade: fewer tokens (2026-12-28, branch `phase2/fewer-tokens`, on top of Phase 1)
- `leaner.py` + switches in config.json, all on by default: `lean_tools` (`BASE_TOOLS`), `role_skills`, `short_results`,
  `fresh_tasks`, `strong_roles`. An older config.json without them gets the same defaults.
- New board task = new conversation with `task_brief` (last 3 jobs with files, own notes, open tasks; from files, no AI). Chats,
  corrections and fix rounds keep the conversation (`talk_task`).
- `make_trimmer` (PostToolUse hook, Claude engine only) cuts Studio results over 9,000 characters but keeps error lines, and shrinks
  screenshots. Full copies: `vault/state/tool-output/` (newest 80). Results from tools that return source code are never cut.
- Model: by role (`strong_roles`) or after a failed try of the same task, not by words in the task.
- Measured with `tools/token_scenario.py` (same six scripted tasks, fake Claude): 456,678 -> 69,933 tokens per task (estimate).
  Real answers, quality and the exam score are NOT measured yet: that needs the owner's PC and plan.

## Phase 1 of the upgrade: 2D view (2026-12-28, branch `phase1/2d-view`, on top of `phase0/baseline`)
- `static/views.js` is the `world` that village.js talks to. It holds the current view (2D or 3D), remembers state and replays it
  after a switch. First visit: 2D on phones, small machines and without a graphics card, else 3D. The choice is saved
  (`village-view`). three.js, `world.js` and `libraryscene.js` are only imported when 3D or the 3D Library opens.
- `static/view2d.js` helper cards + SVG wires, no draw loop. `static/sidebar.js` presses the existing top-bar buttons, so a new
  button needs one line in `ITEMS`. `static/overview.js` + `GET /activity` (`improve.activity`, run log only). `static/flat.css`.
- Presence: a 2D cursor sends `pos: {flat: [x, y]}`. 3D ignores those, 2D shows 3D walkers roughly by their map place.
- 3D: 30 fps while nobody works, loop stops when hidden or covered, shadows redrawn once a second when idle, labels use transform.
- Check: `python tools/e2e_2d_ui.py`. Speed: `python tools/ui_baseline.py --view 2d|3d --label x`.
- The 2D view is always dark, so the day/night "Look" button is only in 3D.

## Phase 0 of the upgrade: baseline (2026-12-28, branch `phase0/baseline`)
- Run log (`knowledge/runs/*.jsonl`) now has `token_split` (input, cache_write, cache_read, output) and `model`. `tokens` is
  still the total. Codex counts cached tokens inside its input, so they are taken out first.
- Fixed: Claude reports the cost of the whole conversation, and the app added all of it again on every follow-up job.
  `job_cost` now counts only the new part. Costs logged before this are too high for helpers with long conversations.
- `python tools/token_baseline.py --label x`: exact size of every helper's first request, using the real job code against a
  fake local Claude. `python tools/ui_baseline.py --label x`: frames, draw calls, main thread, page weight in demo mode.
  Results in `docs/benchmarks/`. Compare speed numbers only on the same machine.
- `docs/dev-skills/`: checked skills for whoever works on this app. Never put them in the repo's own `.claude/skills`: Claude
  Code also loads skills from parent folders, so every game helper would carry them (measured).

## Shared Knowledge Library (was branch `feature/shared-knowledge-library`, now merged into `main`)

Spec: LIBRARY_HANDOFF.md (P0–P4). Baseline: `main` @ `6025542`. Commits: P0–P2 `f83f4ce`, P3 `5dea46d`, P4 + docs on top.
**Review before merging; nothing here was merged or published automatically.**

### Architecture
| file | what |
|---|---|
| `knowledge.py` | `Library`: SQLite (WAL) at `knowledge/library.db`. Tables `books`, `entries`, `revisions`, `links`, `usage`, `favorites`, `imports`, `activity`, `sources` + FTS5 `entries_fts` (LIKE fallback). `PRAGMA user_version` migrations (schema 1, idempotent). Scopes `global`/`game`/`agent`/`preference`/`lesson`; statuses `observed`→`verified_live` (+`outdated`/`rejected`). Soft deletes, a revision per change, `expected_rev` conflict checks, hash dedupe, secret refusal, size limits. Also: role-ranked `packet()`, `graph()`, `analytics()`, `reconcile()`, integrity-checked `backup()`/`restore_backup()`, export zip/JSON, idempotent Markdown import. |
| `research.py` | deterministic research: reference parsing, vendored gamesmith tools (public Roblox endpoints + DevForum), facts → brief, Scout JSON answer parsing. |
| `app.py` | `kb_tool` (one dispatcher, all permission rules), Claude MCP tools on every helper's team server, Codex `@learn/@mechanic/@lesson/@pref/@applied/@research`, Codex read-only snapshot (`vault/knowledge/`), knowledge packet at job start (`kb_packet_for`, measured in `kb_stats`), research jobs (persisted, cancellable, max 2 parallel, research-only = no Write/Edit/Studio), `apply_mechanic` → Planner plan request, `kb_tidy`, websocket `kb_*` handlers (mutations in `EDITOR_ONLY`), `/knowledge/export.zip`, daily backup loop. |
| `agents.py` | 17th helper `librarian` (studio `none`, writes `vault/library/`). |
| `static/libraryscene.js` | 3D Library (own renderer). Reading room + star map modes, real-activity avatars, full dispose on exit. |
| `static/starmap.js` | star map: Points cloud (1 draw call), constellation lines, core, comets, bloom on desktop only. |
| `static/world.js` | Library Isle + Librarian hall, `world.pause()` (village stops rendering while inside). |
| `static/village.js` | Knowledge panel, side view, stats, Library enter/exit, Live now. |
| `vendor/gamesmith/` | unmodified MIT copies (see NOTICE). |
| `tools/kb_benchmark.py`, `tools/e2e_library_ui.py` | benchmark and browser end-to-end check. |

### Third-party decisions
roblox-gamesmith (MIT): adopted `rbx_research.py`, `devforum.py` and research references; **skipped** `yt-research` (downloads YouTube media).
JoCoding roblox-skills (MIT): adopted the market-research reference (O/M/V/C grading). rea-games: already in use.
claude-roblox-workflow and BloxAI: **no licence, nothing copied.**

### Tests (actual results, this branch)
- `python -m pytest -q` → **185 passed, 1 skipped** (the skip needs `luau` on PATH, unchanged from main).
  New: `test_knowledge.py` (22), `test_knowledge_app.py` (13), `test_research.py` (18, incl. non-Roblox games and name-mismatch guard), `test_library_e2e.py` (3: real FastAPI + websocket:
  add/search/graph/read with zero AI calls, revision conflict, cross-game isolation, apply → Planner only, tidy, backup, export, restart persistence; viewer can't mutate; tidy skips AI when clean).
- `python tools/e2e_library_ui.py` (Playwright, demo mode) → **36/36 PASS** at 1280×800 and 390×844: panel, tabs, stats, enter (village hidden, 1 canvas),
  star click opens page, reading room book click, Esc back, 4 extra round trips leave 0 canvases/labels, side view keeps the village visible, no page errors.
  Run it with `--url http://localhost:8000/` against your own app for a live-library pass.
- Simulated pieces are labelled in the tests: fake rbx_research output (`tests_fake/rbx_raw_fixture.json`), a canned Scout answer, a recorder instead of `run_agent`.

### Measured performance (`python tools/kb_benchmark.py`, 5,000 entries, 5 games, this cloud Linux box, Python 3.13.18, SQLite 3.53.1, FTS5 True)
| operation | p50 | p95 |
|---|---|---|
| search top 40 | 12.25 ms | 15.565 ms |
| search + category filter | 9.677 ms | 14.141 ms |
| knowledge packet (1,800-char budget) | 12.219 ms | 17.614 ms |
| books list | 4.769 ms | 5.803 ms |
| star map graph (≤1,500 stars) | 10.993 ms | 15.992 ms |
| stats / reconcile | 12.812 / 17.81 ms | 15.237 / 23.09 ms |

Add: 1.774 ms/entry. Packet size avg 850 chars, max 982 (budget 1,800; tokens ≈ chars/4 is an **estimate**).
Backup 127.2 ms, export zip 368.6 ms, DB 16.5 MB. Raw numbers: `docs/benchmarks/kb_benchmark_5000.json`.
(`read_entry` mixes hits and cross-game misses, which return early, so its tiny figure isn't a read benchmark.)
Embeddings were **not** added: indexed text search stays well under 30 ms at 5k entries. A packet cache was not added for the same reason.
In the app, Stats shows live packet counts/sizes/timings since start (`kb_retrieval_report`).

### AI usage
Zero model calls for reading, searching, opening books, the star map, stats, backups, export, import, dedupe/stale/contradiction detection and data collection.
AI is used for: the Scout's analysis step of research, one Librarian run after new research (`librarian_auto`), a Librarian tidy only when `reconcile()` found something, and a Planner run when you click "Use in this game".

### Self-improvement loop (`improve.py`)
- `run_agent` writes one JSON line per job to `knowledge/runs/runs-YYYY-MM.jsonl` (`finish_run`): status, error, cost, tokens
  (Claude `ResultMessage.usage`, Codex `turn.completed.usage`), tool count, tool errors, repeated identical calls (≥3),
  rule ids given, and `correction`/`corrects` when the user's next message looks like a correction (`note_possible_correction`,
  regex, within 3 h). Plan rejections and Critic `VERDICT FIX` are logged as lessons for the Planner / the builder.
- `improve_loop` (hourly check, review every `improve_every_days`): `find_issues` → `group` → `rule_checks` (did an old
  rule's mistake recur after it was written, or was it flagged via `record_application(<rule>, failed)`?). Nothing found →
  no AI. Otherwise one `ask("librarian", review_prompt)`; `parse_review` is strict; rules become Library entries `kind=rule`,
  category `rules`, scope agent/global, `fields.signature` ties a rule to its mistake. Max 12 rules per helper.
- Rules are injected at job start by code (`learned_rules_for`, 900 chars) and excluded from the knowledge packet (no
  double tokens). `write_rules_files` regenerates `vault/rules/*.md` and adds one marked line to `CLAUDE.md` + `AGENTS.md`.
- Tests: `test_improve.py` (11, incl. the real `run_agent` path with a fake Codex engine). Not verified live: the Librarian's
  real review answers and whether rules lower costs over real weeks; the report compares week over week so you can see it.

### Figma, Discord, stats, recordings, digest (Nov 30 2026)
| file | what |
|---|---|
| `setupcheck.py` | `FIGMA_URL`; optional "Figma" row; fix `figma` = `figma_enabled` + `claude mcp add --transport http --scope user figma …` (+ `codex mcp add/login` if Codex) + a console for `/mcp` Authenticate. |
| `app.py` Figma | Figma is injected by `servers_for()` (NOT in `mcp_servers`, whose checks expect local programs). `figma_writers` (ui, artist) may use `FIGMA_WRITE_TOOLS`; `figma_access` adds critic/director/planner read-only, enforced in `make_permission`; Codex gets the URL only for writers. Per-game `figma_file` in games.json (`set_figma_file` tool / `@figmafile`), `figma_note` at job start, `figma_test` = one quick UI job calling `whoami`. Skill: `workspace/.claude/skills/figma-ui`. |
| `discord_bot.py` | `Brain` (all logic: owner-only, routing, plan/question buttons with custom ids `rav:plan:*` / `rav:q:*`, alerts, reply matching, failure batching) + `run_discord` (discord.py glue, reconnects, DMs need no privileged intents). App: `start_discord`, `emit_listeners`, `digest_listeners`, `DISCORD["brain"].on_run` in `finish_run`, `discord_tell` mirrors village chat. |
| `gamestats.py` | public game API + Open Cloud Analytics Query API (POST metrics, poll `path` until `done`); `Store` in `knowledge/stats/`, `summary()` week-over-week and plan markers (`run_plan` completion). |
| `recorder.py` | Windows `PrintWindow` capture of the Studio window only; dedupe by 16×9 fingerprint, 60-frame cap, `recording.webp` + `contact.jpg` in `knowledge/recordings/<job>/`, served at `/files/recordings/`. Started in `run_agent` for `record_roles` with Studio access. |
| `digest.py` | pure formatter; `build_digest` gathers run log, board, reviews, Library, stats, `waiting_on_user`; `digest_loop` weekly; saved to `knowledge/digests/`. |

Tests: `test_figma.py` (6), `test_discord_bot.py` (11), `test_gamestats.py` (6), `test_recorder.py` (5), `test_digest.py` (3).
**Not verified live from here:** a real Figma sign-in and `use_figma` on your account (whether the Agent SDK reuses the
OAuth sign-in from `claude mcp add` is exactly what **Test Figma** checks); the bot connecting to Discord (the sandbox
can't reach discord.com; logic and real discord.py button objects are tested); Roblox's stats APIs (fake Roblox in
tests, request shapes from Roblox's docs); Studio window capture (needs Windows + Studio).

### Not verified here (needs your PC)
- Live research against roblox.com (this sandbox's proxy blocks it; the real tool's error path is tested). Try: Scout → 🔭 Research a game with a public game link.
- Signed-in Claude / Codex runs using the library tools (both paths are tested with fakes; tool registration and `@command` parsing are real).
- Live Studio: applying a mechanic and recording `verified_live`.
- The 3D scenes on real GPUs/phones (tested with software WebGL in headless Chrome).

### Rollback
The feature is additive. `git checkout main` (or revert the branch commits) restores the old app; `knowledge/` is a separate folder the
old app ignores, so it can stay or be deleted. To turn off just the packets: `"knowledge_packets": false` in config.json.

## First task for the next developer

Live verification. The fastest way: Setup → **🧪 Full Studio check** with Studio open (see README). Then: Everything below passes with simulated helpers; none of it has run against real Studio yet.
1. Install the Luau CLI and run `python -m unittest test_roadmap test_plan_recovery`. The one skipped test
   (`test_luau_gate_fails_on_real_regression`) needs `luau` on PATH and has not been re-run since the phase fix below.
2. Open Studio with its MCP on, run `python verify.py`, then approve a small two-phase plan and watch one full round.
3. Have the Playtester run `tools/quality_audit.luau` once in real Studio and fix any Luau error it reports.

## Added: training the helpers (`improve.Ratings`, `gamestats.update_impact`, `exam.py`)
- Ratings: `knowledge/runs/ratings.json` (+ `results.json`, the last 300 jobs' full answers). `RATINGS.apply()` adds
  `rating` to run records before `find_issues`, which reports 👎 as `rated_down`. 👍 → `save_good_example()` adds a
  `lesson` page scoped to that helper. Rating rows are history entries with `role: "rate"`.
- Update results: `learn_from_updates()` runs after each stats refresh; markers get `learned: <entry id>` so each
  update is written once. Needs 8 days after the marker.
- Exam: `exam_run()` refuses unless the active game is the one flagged `exam: true` (made by `exam_prepare`);
  `exam_reset()` also checks the folder is under games/ before replacing `src/` from the template and clearing
  Workspace/StarterGui in Studio. Tasks go through `run_checked_task(..., report=, stop=)`; `exam.score()` grades.
  Results in `knowledge/exams/`. Keep task ids stable: comparisons are per task id.

## Added: more knowledge packs (`tools/build_ai_hits_pack.py`, `tools/build_dev_packs.py`)
- Six packs in `library/knowledge-seed/`; `app.pack_order()` loads them so every pack comes after the packs listed in
  its `requires`. Links may point into another pack as `"<pack id>:<key>"` (`Library.seed` resolves them through
  the `imports` table).
- Books with `meta.shelf == "handbook"` show on their own 📘 Handbooks shelf.
- `vfx-cinematic-2026-12` (`tools/build_vfx_pack.py`): categories vfx/performance/animation, so the vfx and
  cinematic roles get it through `ROLE_CATEGORIES`. Highlight limit is 255 since Nov 2025 (docs still say 31).
- Fixed: the model tier (simple/strong) was chosen from the whole prompt, including Library pages, so a job could
  jump to the strong model just because a page said "design". `run_agent` now uses the job's own text (`tier_text`).
- Facts are "observed" with sources; advice/checklists are "inferred". Refresh by editing the builders and re-running.

## Added: build quality gates (`quality.py`, `run_checked_task` in `app.py`)
- `quality.py` holds the Luau audit (read-only, prints `VILLAGE_AUDIT {json}`) and the Python diff. `BLOCKING` lists the
  rules that fail a task. `new_findings(before, after, already_reported)` keeps only new problems not already blamed on
  another job (`app.quality_reported`).
- `app.completion_gates` runs after both engines: the logic tests first, then `quality_gate`. Its message starts with
  "Quality checks blocked" / "Logic tests blocked", and `run_checked_task` uses that prefix to send the work back.
- `acceptance_check` asks the Bug Tester (the Playtester when the Bug Tester is the builder) for JSON results.
  `verified:false` or output that can't be parsed counts as a pass with a note. Only explicit failures retry.
- **Not run in real Studio yet.** The audit is syntax-checked with StyLua only. First live run: Setup → Build quality
  check → Run check now. If it reports a Luau error, fix `quality.LUAU`. Until then it is skipped, never blocking.
- Edit mode only: physics (`loose_part`) uses `IsGrounded`, which reflects anchoring and welds, not real simulation.

## Added: Update button + starter library
- `updater.py`: check() asks GitHub for the newest commit, apply() installs a zipball. PROTECTED paths are never
  written or deleted; only files listed in `.update-state.json` from a previous update can be deleted. Backups go to
  `backups/<time>/`. App exits with 42 and start.bat / start.sh loop to start the new version.
- `app.py`: update_info, update_check/update_apply/update_token ws messages (editor only), update_loop every 6h,
  /state has `update`. update_apply refuses while game_busy().
- `library/`: starter.json + installers/*.lua ship with updates; library/mine/ is the user's. library_add copies
  starter/mine items into the current game, then treats them as installer/file items.
- If you add user data somewhere new, add it to updater.PROTECTED and .gitignore.

## Fixed: a failed task no longer advances the plan

`run_plan` now checks every task after each phase. If any task isn't `done` (for example a required Luau logic check
blocked it), the plan stops at that phase with status `blocked` and `plan["blocked"]` lists each task, its helper and
the reason. The next phase isn't dispatched, the Director's success summary is skipped, and the plan is never marked
`done`. The Plan panel shows the failed tasks with their reasons, **Ask <helper> to fix** (opens the card with the
failure pre-filled) and **Retry phase N** (`plan_retry`, editors only). Retry re-runs only the unfinished tasks on the
same board items, keeps the original pre-phase save, then continues. Regression tests: `PhaseGateTests` in
`test_plan_recovery.py` (failed check stops the plan, retry reruns only the blocked task then finishes, retry only
when blocked, clean two-phase plan still completes). Also verified through the real server and real helper runner:
a retry that fails returns the plan to `blocked` with the real error.

## Added: islands, game tabs, Create studio, mark-up, Live events

Tests: `test_games.py` (4), `test_create.py` (7). 42 tests in total.
- **Islands**: `ISLES` + `BRIDGES` at the top of `static/world.js` drive the islands, bridges, fences, trees, walking
  (`groundAt`) and house placement. The water shader supports up to 12 islands. `window.__world.canWalk(x, z)` exists for
  tests (a flood fill from the spawn reaches every island).
- **Game tabs**: `games.json` (`active` + list). `game_dir(slug)`: `main` → `workspace/`, others → `games/<slug>/`.
  `switch_game` refuses while helpers work, saves, calls `apply_game_paths` (re-points every path global) and
  `reload_game_state` (board, plan, assets, history, stats, sessions, codex threads, engines, quick, creations, events).
  **Any new per-game file path must be added to `apply_game_paths`, and any new per-game state to `reload_game_state`.**
  Usage stays shared across games. Browsers reload on `game_switched`. New games copy `game-template/` + `workspace/.claude`.
- **Create**: `create.py` (briefs per kind, promo styles, add-to-game text) + `creations`/`start_creation`/`note_output`/
  `finish_creation` in app.py. Screenshots taken during a Create task become results (`note_output`, both engines);
  `board_set` → `finish_creation` adds files from `vault/create/<id>/` and marks ready/failed. `/files/create/...` serves them.
- **Mark-up**: canvas editor in village.js (`openMarkup`); the drawing is uploaded and passed to the helper with the change.
- **Live events**: `events` + `write_events_luau` (generates `src/shared/config/LiveEvents.luau`) + `event_text` (Planner brief).
- Not built from the video: its "Market", "Asset Packs" and "Pro" pages. They sell that app's own products, not game features.

## Added: tasks bar, Tasks list, Library, quick settings, Studio check

Inspired by a TikTok tour of another Roblox agent app (RoAutomation). Tests: `test_seamless.py` (15).
- **Live now bar** + **Tasks panel** (`renderLive`, `renderBoard` in village.js). Board items get `started` when they
  go to `doing`; stats get `since` and `task_id`.
- **Helpers at once / Pause all**: `quick` in app.py (`take_slot`/`give_slot`/`set_quick`, saved in
  `vault/state/quick.json`). A job takes a slot after any exclusive (Blender) lock and before it starts working, so
  the two can't deadlock. Pause holds new jobs; running jobs finish.
- **Library**: `library.py`. Creator Store search via `apis.roblox.com/toolbox-service/v2/assets:search` (GET,
  `query`, `searchCategoryType` Model/Decal/Audio, `maxPageSize`; results in `creatorStoreAssets[].asset.id/name`,
  `creator.name`) and thumbnails via `thumbnails.roblox.com/v1/assets`. Not called live from the build sandbox (no
  network), so it's covered by unit tests with recorded-style responses and fails with a friendly message.
  **Check it on a real PC first.** `library_add` validates the item (numeric id, file inside `workspace/models`,
  existing installer) and gives the right helper a task that also strips hidden scripts from free models.
- **Full Studio check**: `studio_checks` in app.py + `verify.studio_run` (finds the MCP run-code tool and its code
  argument). Steps: test part make/find/delete → quality audit → rojo/selene/stylua → Luau logic tests.


## Latest integration results

Luau 0.748 compiled the project and Rojo 7.6.1 built the starter place. Twelve project tests passed. Scripts from the built place booted in a local harness. Two simulated player sessions exercised currency, inventory isolation, purchase receipts and rejoin. Remotes were created on explicit server module load, and all three lighting presets applied to a simulated Lighting service. Actual Studio, DataStore persistence, visual rendering, Blender and signed-in helper edits still need live verification. The active config has no Studio MCP servers configured.

## What it is
A local web app where 16 AI helpers build a Roblox game together in Roblox Studio. You watch them as a 3D
low-poly village in the browser, talk to each one, approve a plan, and they work through Studio via MCP.
Runs on the owner's PC; friends join through a share link.

## Run it
- `start.bat` / `start.sh` → installs deps, runs `python app.py` → http://localhost:8000
- Demo mode (no AI, simulated helpers): http://localhost:8000/?demo
- Connection test: `python verify.py` (add `--claude` to ping Claude)
- Config: copy `config.example.json` → `config.json` (passwords, MCP servers, engines, usage limit).

## Map of the code
| file | what it does |
|---|---|
| `app.py` | FastAPI backend: websocket `/ws`, `/state`, uploads, the agent runner (`run_agent`), Codex runner (`run_codex`), team tools (MCP: assign_task, board_update, run_checks, request_asset, submit_plan), lane permissions (`make_permission`), plan runner (`run_plan`), night shift, debates, previews, saving/resume (`save_session`/`load_session`), usage tracking, Blender lock |
| `agents.py` | the 17 helpers (16 + Librarian): name, emoji, write lanes, Studio access level (full/test/read), skills, prompt. `SHARED` = rules every helper gets |
| `verify.py` | live connection test: starts each MCP server, lists tools, calls a read-only tool; `studio_run` runs one Luau snippet in Studio for the full check |
| `library.py` | model library: your assets + Creator Store search, Add-to-game task text |
| `create.py` | Create studio: briefs for assets / VFX / thumbnails / promos, promo styles |
| `game-template/` | clean starter project copied for every new game (no `.claude`; skills come from `workspace/.claude`) |
| `games.json`, `games/` | created at runtime: the game list and every game except the main one |
| `static/index.html` | page layout (top corners, side panel, helper card, dock, modals, tour) |
| `static/village.js` | all UI logic + websocket handling (`switch (m.type)`), tutorial, explore mode, multiplayer presence |
| `static/world.js` | three.js 3D village (islands, houses, characters, water, explore physics) |
| `static/style.css` | styles; the "v2: simple + calm layout" block at the bottom is the current look |
| `demo_sim.js` + `make_demo.py` | fake backend for demo mode → builds `static/demo.js` (re-run after UI changes) |
| `workspace/` | the GAME project the helpers work in (their cwd): `src/` Luau code synced by Rojo, `vault/` shared notes, `.claude/skills/` 59 skills, `tools/quality_audit.luau`, `models/` |
| `workspace/vault/design/` | style-guide.md, first-minute.md, perf-budget.md (quality rules helpers follow) |
| `workspace/vault/state/session.json` | autosave (chats, stats, sessions, usage) |

## Rules the code follows (keep them)
- **Lanes are enforced, not just asked.** `make_permission` blocks writes outside each helper's `writes` paths and blocks Studio build tools for test/read helpers. The only exception: testers may run `tools/quality_audit.luau` unchanged.
- **Helpers never publish the game.** Any tool with "publish" is always denied.
- **Nothing is built until the user approves a plan.** The Planner calls `submit_plan`; `add_quality_gates` auto-adds a style-guide task and a timed first-minute test.
- **Blender is one-at-a-time** (`EXCLUSIVE` locks). Studio servers can be shared.
- **Editors vs viewers:** websocket messages in `EDITOR_ONLY` are refused for viewers.
- **Everything autosaves** every 5s; interrupted jobs show a "Welcome back → Resume" screen.
- **No browser pop-ups** (`confirm`/`alert`): the hosted demo runs in a sandboxed frame where they silently fail. Use the in-page toasts/modals.
- **Forms must work without real submission.** The same sandbox can block form submission, so the submit event never fires.
  A shim at the bottom of village.js runs each form's `onsubmit` from its submit button; use `submitForm(id)` instead of
  `requestSubmit()`, and give non-submit buttons inside a form `type="button"`.
- **Engines:** each helper runs on Claude (Agent SDK) or Codex (`codex exec --json`). Switching keeps both memories.
- Code style: working and readable over polished. Plain functions, dicts, comprehensions.

## How to make a change safely
1. Commit (or copy the folder) first.
2. Backend change → `python -m pyflakes app.py agents.py verify.py`. Frontend → `node --check static/village.js`.
3. Run the app, try it in the browser (desktop AND phone width ~390px), and in `?demo`.
4. UI change → `python make_demo.py` so the demo matches.
4b. Library change → `python -m pytest -q test_knowledge.py test_knowledge_app.py test_research.py test_library_e2e.py`, and for UI
    `python tools/e2e_library_ui.py` (needs Playwright). Keep reading/searching AI-free; every mutation goes through `kb_tool` or a `kb_*` handler in `EDITOR_ONLY`.
5. Never hardcode secrets; `config.json` is the user's and stays out of git.

## What's done
16 helpers with lanes + skills · Claude and Codex engines (per helper or all at once) · planner island + plan approval ·
task board · asset requests · activity feed · screenshots/videos both ways · night shift · debates · previews · critic loop ·
3D village with explore/walk mode · multiplayer (share link, passwords, viewer role, live presence) · save & resume ·
Blender MCP for Modeler/Artist/VFX · connection verifier · style guide / first minute / phone performance quality gates ·
usage bar · calm UI redesign · tutorial.

## P1–P3 implementation

- P1: phase ZIP and Git tag; one-click disk restore with pre-undo backup; daily job and Claude USD controls; per-job Claude/Codex model routing. Source-only Rojo builds and already saved place files are supported. Save an open Studio scene locally to include its unsaved edits.
- P2: Scout reference briefs feed Planner, five genre templates, required Luau logic checks, polish and playtest phases, an approved installer library, and three lighting presets. The README covers the local host controls.
- P3: Work, Score, Rules and Gallery on every helper card, plus 16 role-specific views. The card shows Overview, Messages, Live, Work and the role tab; the rest sit under **More ▾**. Work shows changes within shared write lanes, and undo applies to a whole phase.
- Tests: `python -m unittest test_roadmap test_plan_recovery test_seamless test_games test_create` (42 tests) with Git and Luau on PATH. Browser coverage includes the template-to-undo flow and persistent helper rules. Signed-in model and Studio integration still need live verification.

## Remaining roadmap

**P4: after launch**
12. Player analytics (where players quit, weekly report to Planner).
13. Real-player feedback form → Planner.
14. Thumbnail/icon A/B variants.
15. Rules check before publishing (monetization, age rating, text filtering).

**P5: nice to have**
16. New helpers: Localizer, Analytics, Community Manager, Level Designer.
17. Shared plan/board between separate copies via a GitHub repo.
18. Video setup tutorial (paused; app footage must be re-recorded since the UI changed).

## Known gaps
- Not yet tested against real Roblox Studio, real Blender, or a signed-in Claude/Codex: only simulated helpers and fake MCP servers.
- `tools/quality_audit.luau` hasn't run in real Studio yet; run it once and fix any Luau error.
- The usage bar shows the real Claude plan limit from the SDK's `RateLimitEvent` (`note_plan_limit`, `plan_status`);
  the old $ `usage_limit` budget is gone. Codex/ChatGPT still only shows a limit when an error says so.
- The hosted demo site lives on claude.ai. To host elsewhere, serve `static/` with `index.html` loading in demo mode
  (`<script>window.FORCE_DEMO = true;</script>` before the app script, asset paths made relative).

## Added: Claude Design handoff import (`handoff.py`, `POST /handoff`)
- Safe unzip into `<game>/handoffs/<slug>_<time>/`: skips `..`/absolute/drive paths, links, dotfiles, `__MACOSX`,
  unknown types; caps 600 files, 60 MB per file, 250 MB total. Editor only; refuses while a plan or reference job runs.
- `summarize` groups readme/context/rig/model/image/prototype/script; `planner_prompt` hands the Planner the README
  rules (mandatory) and the file list. Modeler and VFX prompts know `handoffs/`. Knowledge: `claude-design-models-2026-12`.

## Added: Design Spec Method for 3D models (`create.py` stages, `spec_step_done` in `app.py`)
- Create kind `assets` now has `flow: "spec"` and `stage` refs → spec → model. Artist draws `vault/create/<id>/refs/
  {hero,turnaround,exploded}.svg`; `finish_creation` sets status `approve` (needs a hero) and stops. WS
  `create_refs_ok` (approve → spec, Artist), `create_refs_redo` (redraw), `create_ref_set` (user picture for a view).
  A spec.md over 200 bytes moves it to the Modeler automatically; refs/ are kept out of the result outputs.
- SVGs from `/files/...` are served with a CSP that blocks scripts. The old one-step asset brief still exists for
  creations saved before this change (no `flow` field).
- Knowledge: `spec-method` and `spec-prompt` pages in `claude-design-models-2026-12`; skill `model-blueprints` updated.

## Added: 📊 Dashboard + evidence-backed game studies (`studies.py`, `static/dashboard.js`, `dash_*` in app.py)
- DB at `knowledge/studies/studies.db`, files in `knowledge/studies/games/<gid>/` served by `/study/file/<gid>/<file>`
  (images only). Jobs in `knowledge/studies/jobs.json`; one study at a time (shares the Scout with old research).
- Scout tools only exist while `study_ctx["scout"]` is set; research-only mode blocks edits. `fetch_image` refuses
  private/loopback hosts, non-images, >8 MB; re-saves with Pillow. `wiki_images` uses the wiki's api.php.
- `mirror_findings` copies findings to the library once (kb_id set). Briefs: kind `brief` (added to knowledge.KINDS).
- The old research form still exists in the HTML (hidden); 🔭 buttons now open the Dashboard.
- Real baseline/first analysis must run on the PC: see docs/research-upgrade.md §4.

## Skills refresh (2026-12-02)
- roblox-brain upgraded to v3 (short "traps" skills; upstream tested v3 90 vs v2 83 on 85 cases). Merged v2 skills
  removed: roblox-gui-components→roblox-ui, roblox-growth-design + roblox-liveops→roblox-growth, roblox-lighting→
  roblox-building, roblox-localization→roblox-text. roblox-game-design and roblox-player-psychology kept (no v3 successor).
- New: roblox-studio-workflow, roblox-characters, roblox-simulator-economy (awesome-gamedev-agent-skills, Apache-2.0,
  NOTICE in THIRD_PARTY/), blender-modeling/materials/export + reference-to-3d (cc-blender-skill, MIT).
- Every imported SKILL.md has `allowed-tools` removed and a note at the top saying where it came from; helper scripts
  were not bundled (helpers can't run shell commands). Agent skill lists in agents.py updated.
- Not bundled: dig1t/skills (no license).
- Game switch drops RETIRED_SKILLS from other games' copies (only if the main workspace no longer has them).

## Safety audit + skill quarantine + roblox-ai references (2026-12-03)
- Audit: all bundled skills, vendor/, game-template Luau, static/addons, the repos setup_skills installs and roblox-ai
  were scanned (tools in skillscan.py, plus manual review). No malware/cookie loggers/backdoors found.
- vendor/watch (claude-video): removed setup.py (`irm … | iex` installer) and local_whisperx.py; auth_args always
  returns `--no-cookies --no-cookies-from-browser`; cookie CLI options and WATCH_COOKIES_* settings removed (NOTICE).
- skillscan.py: code files get strict rules, markdown only injection/webhook/pipe-to-shell/secret-request rules.
  `skill_check()` runs at startup, on every apply_game_paths (main workspace first, games copy from it) and from
  Setup → "Skill safety check" (fix id `skills`). Flagged skills move to .claude/skills-quarantine/<name>-<time>.
- refs.py + REFS in app.py: library/roblox-ai (gitignored, `roblox_refs_root` overrides), fetched at refs.PIN with
  `fetch --depth 1 origin <sha>`, core.symlinks false, `clean -fdx`. verify() sniffs every file's bytes; the index is
  only used when knowledge/refs-verified.json has the current commit. Setup row `refs` installs/updates + verifies.
  To move to a newer upstream commit: audit it, then change refs.PIN.
- Tools find_references / use_reference for REFS_AGENTS (config `refs_access`); images copy to vault/refs/, only
  sfx/cc0-audio/* may be saved to audio/ + request_asset. `/refs/file/<path>` serves media only (CSP none, nosniff).
- Dashboard tab 📚 References (`dash_refs`, read-only). Skill roblox-visual-refs (our own text; upstream has no license).
- Fixed: save_sound called the request_asset SdkMcpTool object directly (not callable) → now `.handler(...)`.

## ChatGPT makes all images and mockups (2026-12-03, `imagegen.py`)
- image_engine: "chatgpt" (default) runs `codex exec --json -C <scratch> [-i ref]… "$imagegen …"` (Codex's built-in
  gpt-image-2 on the ChatGPT plan, no key). We ask it to copy result.png into the scratch dir and also accept the newest
  image in $CODEX_HOME/generated_images made after the call; every result is re-saved as PNG by Pillow. "api" = OpenAI
  Images API with openai_api_key (generations, or edits when refs are given; retries without background=transparent
  if the model refuses it). "off" = old SVG/prompt behaviour.
- Tool generate_image(prompt, path, refs, size, transparent) for IMAGE_AGENTS (config image_access), lane-checked with
  out_of_lane, refs must be workspace images, max 2 generations at once (IMAGE_SEM). Results are copied to screens/ and
  shown in chat + as Create outputs. Codex-engine helpers get a note to use $imagegen.
- Create: stage_brief(..., images=True) makes refs/hero.png, turnaround.png, exploded.png (+ legend.md); thumbnails make
  thumb-1/2.png from a Studio screenshot. Prompts for artist/ui/vfx/cinematic updated (UI mockups in vault/design/mockups/).
- Setup row `images`: sign in (opens `codex login`) or "Make a test image" (vault/art/_chatgpt-test.png).
- NOT tested against real ChatGPT here (no Codex login in the cloud workspace): first real run is the Setup test image.

## Reference shelf, cloud, approved picks (Dec 2026)

- `SHELF` (read-only, `knowledge/reference.db` is rebuilt from the shipped files) is separate from `KB` (what the team learned). Ids start with `ref:`.
- `kb_packet_for` reserves `SHELF_CHARS` (440) for it. Measured over the 20 exam tasks: packet 1,534 -> 1,893 characters, search answer 1,973 -> 2,588.
- `refs_items()` merges the old library (full copy or cloud), CC0 models and approved picks. `ref_file()` is the only way to a file.
- Vaults were chosen for quality; the ones left out and why are in `tools/build_reference_shelf.py`. Never ship a source without a clear license.
- Approved UI kit files (.rbxm) are never installed: pictures only. EvannT's admin panel contains code that talks to an outside server.
- `vaults.py` adds the owner's own vaults at runtime (`knowledge/vaults/`, files start with `my`). Only `answer_question` with the owner's click calls
  `vault_add`; autopilot can't. `weak()` in `tools/build_reference_shelf.py` is the note filter for both shipped and added vaults.
- `tools/vault_score.py` was checked against 13 vaults judged by hand: kept ones 59-70, rejected ones 16-61. It sorts, it doesn't decide.
- Picture clean-up of 28 Dec 2026: rules in `REFS_SKIP`, single files in `tools/cloud_left_out.txt`. A full local copy is filtered by the same list.

## 2026-12-28: Brancusi, starred picks, Roblox only (branch `feature/brancusi-and-stars`)
- Owner's rule: nothing in the library that can't be used in Roblox. Removed 73 notes (web/Steam/app-store business, other engines, own shaders);
  `RobloxOnlyTests` guards it. General game-design notes (loops, balance, psychology) stay because they apply to Roblox.
- `brancusi.py`: the skill is NOT in the repo (license). `library/brancusi.json` has names + blob ids; installs to `knowledge/addons/brancusi`.
  Helpers have no Bash, so `brancusi_run` runs fixed steps. `check_script` is a filter against accidents and tricks, not a full sandbox: the
  Blender MCP already lets the Modeler run Python in Blender, so the trust level is the same. To move to a newer version: scan it, remake the json.
- `cloud.py` rows may have `z`: a file inside a pinned zip (Ichoris creatures).
- Polyfork models are on polyfork.dev, not GitHub, so only the cover pictures are used.

## 2026-12-29: five Roblox vaults and the effects standard (branch `feature/five-roblox-vaults`)
- Owner's rule: vault 1 (TwitchFizzyyyz/roblox-vfx-skill) is the standard for animation and effects. It lives in: `PICKS` level 2, the VFX helper's
  prompt, `roblox-vfx` and `vault-finder` skills.
- `library/kits/roblox-vfx/` is a copy; `vfx_kit()` never overwrites a game's own version. Textures are cloud rows under `vfx-textures/`, hidden from search.
- Gamesmith: notes only (its installer runs downloaded scripts; its UI pictures are below the bar).

## 2026-12-29: more animations and credits (branch `feature/more-animations`)
- A19-A34 and M76-M81 approved ("add everything"). Vault 1 stays the only level 2 for effects.
- `library/kits/waku-vfx/`: code only. Not taken: its trailers, capture tools and the script that uses the author's SSH key.
- Sncwwy's fire skills need the RoDesigner fx kit, which isn't here, so only clips and notes are in.
- `add_credit()` writes `vault/credits.md` for CC BY 4.0 and MIT assets. Models can now be `.rbxm` (magic bytes and blob id checked).

## 2026-12-29: first game guide (branch `feature/first-game-guide`)
- `guide.py` has the checks, `static/guide.js` + `guide.css` the screen, `guide_state()` / `guide_do()` in app.py the glue. Progress is in `prefs["guide"]`.
- Studio is only asked on steps place/sync/test (each ask starts the MCP program). The sync step proves itself: `VillageSetupCheck.txt` in `src/shared`
  must show up in Studio with the same code, then it is deleted.
- Fixed with it: Rojo served `workspace/` while another game was open, so code went nowhere. `setupcheck.rojo_state()` compares project names,
  `start_rojo()` stops the other one (only a program called rojo) and `rojo_follow()` runs at start and after a game switch. Studio jobs wait on a mismatch.
- Programs installed while the app runs are found without a restart (`refresh_path`). The example config's PASTE line no longer counts as connected.
- Tested against a pretend Studio and Rojo. Not yet on a real Windows PC with real Studio.
