# Research upgrade: from "Research a game" to evidence-backed game studies

Status (2026-12-02): built and tested in the cloud workspace. **The real baseline and first analysis still have to run
on the user's PC** (the cloud workspace can't reach roblox.com, wikis or YouTube, and the AI helpers use the PC's
Claude sign-in). Steps for that run are at the bottom.

## 1. The old feature (traced from the code)

Entry point: 📚 Knowledge → 🔭 Research a game → `kb_research` → `submit_research` → `run_research` (app.py).

| Step | What it does |
|---|---|
| Collect (no AI) | `vendor/gamesmith/rbx_research.py game <query>`: name, players now, visits, likes, passes/products with prices, badges, description, store media. Saved as one "public data" library entry (observed). |
| Analyze (AI) | The Scout gets a prompt with that data and a fixed list of 9-17 areas ("core loop, first five minutes, reward pacing, …") and reads public pages. |
| Save | One JSON block → one report entry + flat findings + theme-free mechanics. Each finding has one free-text `evidence` string. Unknowns are a list appended to the report body. |
| Retrieve | Helpers find the entries with `search_knowledge` (book `game-u<universe>`). |

Gaps, by reading what it stores:

1. **No player journey.** Findings are organized by generic area, not by what the player sees → does → how the game
   responds → what opens next. "First five minutes" is one bullet in a report.
2. **Evidence can't be inspected.** A finding's evidence is a sentence. Only the store media from Roblox are images;
   nothing links a claim to a specific screenshot, frame, timestamp or marked-up region.
3. **No source labels per finding.** Wiki vs footage vs the user's own recording isn't recorded.
4. **No device dimension** (phone vs PC).
5. **Unknowns don't become work.** There's no place for "what would settle this", and no follow-up questions.
6. **Not actionable.** No idea to test, no role, no way to evaluate, no brief for the UI Designer/Scripter/Builder.
7. **No comparison** of the same moment across games.

## 2. What changed

- `studies.py`: SQLite database of games (CCU with source + time; AI-involvement evidence kept separately, each with a
  link), labelled sources (live playtest / your recording / public footage / wiki-docs / Roblox data), evidence
  (images, frames with timestamps, text facts, annotation boxes), journey steps, findings (question, observed → result,
  evidence ids, interpretation, uncertainty, what would resolve it, original idea, role, how to evaluate), open
  questions, ideas with pinned findings, and implementation briefs.
  - An "observed" finding without evidence is saved as "inferred". Evidence must belong to the same game.
- Scout tools during a study: `study_wiki_images`, `study_save_image`, `study_add_text_evidence`, `study_annotate`,
  `study_add_step`, `study_add_finding`, `study_open_question`, `study_answer_question`, `study_ai_evidence`,
  `study_list_evidence`. Research-only mode still blocks file edits.
- Every finding is mirrored into the shared library (category by area, tags = moment/area/mechanics) and every brief
  is a library entry of kind `brief` (scope: the active game), so helpers retrieve them with `search_knowledge`.
- Video watching: the Scout's `study_watch_video` (and 📺 Study a gameplay video on the dashboard) turns a public
  video link into "Public footage" evidence: frames at scene changes with timestamps and links that open the video at
  that moment, captions, and Gemini's notes as a separate source when a key is set.
- Recording import: your own video → frames every 2 s + scene changes (ffmpeg), labelled contact sheets → evidence
  "Your recording" with timestamps → the Scout studies it.
- 📊 Dashboard (top bar): My games (player stats moved here), Research (analyze, shortlist, recordings, journey,
  findings, evidence viewer with boxes, questions), Compare (same moment across games, filters: genre, mechanic,
  device, evidence source), Plan (ideas, briefs, open questions). Briefs go to the Planner as a plan you approve.
- The old research entries stay; each study shows an "Old research vs this study" table.

## 3. Tools and projects evaluated

| Gap | Candidate | Decision | How it was checked |
|---|---|---|---|
| Finding images on wiki pages (the Scout reads pages as text) | MediaWiki API (`api.php?action=query&prop=images`, then `prop=imageinfo&iiprop=url`), which Fandom wikis run | **Adopted** as `study_wiki_images` | `test_studies.py::test_wiki_images_uses_the_wiki_api` (mocked wiki responses); real check pending on the PC |
| Scene-change frames in recordings | PySceneDetect (Breakthrough/PySceneDetect, BSD-3, v0.7.3 Nov 2026) | **Not adopted**: ffmpeg's built-in `select=gt(scene,…)` covers it with no new dependency; ffmpeg is already used for uploads | `test_studies.py::Recording` checks timestamps and contact sheets |
| High-CCU shortlist | vendored `rbx_research.py charts --sort top-playing-now` (roblox-gamesmith, MIT, already in the repo) | **Adopted** (parsed by `research.parse_chart_rows`) | unit test on the printed format; live check pending on the PC |
| Gameplay videos (YouTube, TikTok…) | [bradautomates/claude-video](https://github.com/bradautomates/claude-video) "watch" (MIT, commit 03ceb42), suggested by the user | **Adopted**, vendored unmodified in `vendor/watch/`, run by `videowatch.py`. User's choices: **both engines** (local frames + captions via yt-dlp/ffmpeg; Gemini's timestamped notes only when they add their own `gemini_api_key`), **captions only** (no speech transcription). The downloaded video is deleted after frames are taken; the user accepted YouTube's download terms risk. | `test_studies.py::Video` runs the vendored script on a local test video and parses its real report; `VideoImport` checks labels, timestamps, deletion and that the Gemini key never appears in output |

## 4. Proving it (to run on the PC)

1. Old feature: 📚 Knowledge → library search shows the existing "Break and Steal an Egg" book (from the AI-hits pack /
   earlier research). If you want a fresh baseline, run the old research once from the Scout (`submit_research`).
2. New: 📊 Dashboard → Research → paste the game's Roblox link → Start. Wait for "done".
3. Open the study: the "🆚 Old research vs this study" table compares journey moments, steps, findings, findings with
   a screenshot you can open, unknowns and brief-ready findings.
4. Inspect a finding → open its evidence (boxes shown) → Compare tab (e.g. Opening a shop) → make a UI brief → in the
   village, ask the UI Designer to `search_knowledge` for it.
5. Ask: "What happens when the player closes the first reward popup?" If the evidence doesn't reach it, it stays open
   for the next recording.
6. **Review the first analysis before scaling**: is it deep enough? What's missing?
