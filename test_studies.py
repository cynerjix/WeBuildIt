"""Game studies (📊 Dashboard → Research): evidence database, Scout tools, briefs, compare, recordings. No AI calls."""
import asyncio
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import app
import knowledge as K
import research
import studies


class DB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.S = studies.Studies(Path(self.tmp.name))
        self.g = self.S.upsert_game("Egg Game", 111, 222, "https://www.roblox.com/games/222", "Simulation")
        self.src = self.S.add_source(self.g["id"], "documentation", "Wiki", "https://example.fandom.com/wiki/Shop")
        self.ev = self.S.add_evidence(self.g["id"], self.src, "image", file="a.png", caption="shop",
                                      notes=[{"x": -1, "y": 0.2, "w": 2, "h": 0.1, "label": "price"}])
        self.an = self.S.start_analysis(self.g["id"])

    def test_observed_needs_evidence(self):
        fid, note = self.S.add_finding(self.g["id"], self.an, {"area": "ui", "title": "x", "observed": "saw x", "status": "observed"})
        self.assertEqual(self.S.finding(fid)["status"], "inferred")
        self.assertIn("needs evidence", note)
        fid2, _ = self.S.add_finding(self.g["id"], self.an, {"area": "ui", "title": "y", "observed": "saw y", "status": "observed",
                                                             "evidence": [self.ev]})
        self.assertEqual(self.S.finding(fid2)["status"], "observed")

    def test_evidence_must_belong_to_the_game(self):
        other = self.S.upsert_game("Other", 9)
        with self.assertRaises(studies.StudyError):
            self.S.add_finding(other["id"], self.an, {"title": "z", "observed": "z", "evidence": [self.ev]})
        with self.assertRaises(studies.StudyError):
            self.S.add_step(self.g["id"], self.an, {"sees": "a", "action": "b", "response": "c", "evidence": ["e_missing"]})

    def test_boxes_clamped_and_labels_kept(self):
        n = self.S.evidence([self.ev])[0]["notes"][0]
        self.assertEqual((n["x"], n["w"], n["label"]), (0.0, 1.0, "price"))

    def test_sources_labelled_and_checked(self):
        with self.assertRaises(studies.StudyError):
            self.S.add_source(self.g["id"], "made_up", "x")
        with self.assertRaises(studies.StudyError):
            self.S.add_source(self.g["id"], "documentation", "x", "javascript:alert(1)")
        self.assertEqual(self.S.add_source(self.g["id"], "documentation", "Wiki", "https://example.fandom.com/wiki/Shop"), self.src)

    def test_ccu_and_ai_evidence_are_separate(self):
        self.S.set_ccu(self.g["id"], 1300000, "Roblox games API")
        with self.assertRaises(studies.StudyError):
            self.S.add_ai_evidence(self.g["id"], "made with AI", "not a link")
        self.S.add_ai_evidence(self.g["id"], "dev said they used AI for models", "https://devforum.roblox.com/t/x")
        g = self.S.game(self.g["id"])
        self.assertEqual((g["ccu"], g["ccu_source"]), (1300000, "Roblox games API"))
        self.assertIsNotNone(g["ccu_at"])
        self.assertEqual(g["ai_evidence"][0]["url"], "https://devforum.roblox.com/t/x")

    def test_journey_coverage_compare_and_filters(self):
        self.S.add_step(self.g["id"], self.an, {"moment": "shop_open", "sees": "shop button", "action": "taps it",
                                                "response": "shop opens", "evidence": [self.ev], "device": "phone"})
        self.S.add_finding(self.g["id"], self.an, {"area": "ui", "moment": "shop_open", "title": "big prices", "observed": "prices big",
                                                   "status": "observed", "evidence": [self.ev], "device": "phone",
                                                   "role": "ui", "idea": "i", "evaluate": "t", "mechanics": ["Egg Shop"]})
        other = self.S.upsert_game("Other", 9, genre="Obby")
        osrc = self.S.add_source(other["id"], "user_recording", "rec", file="rec_1")
        oev = self.S.add_evidence(other["id"], osrc, "frame", file="rec_1/t000020.jpg", t=2)
        self.S.add_finding(other["id"], self.an, {"area": "ui", "moment": "shop_open", "title": "tiny prices",
                                                  "observed": "prices tiny", "status": "observed", "evidence": [oev]})
        cov = self.S.game_view(self.g["id"])["coverage"]
        self.assertIn("shop_open", cov["journey"])
        self.assertEqual((cov["with_evidence"], cov["actionable"]), (1, 1))
        both = self.S.compare("shop_open")
        self.assertEqual({r["game"]["name"] for r in both}, {"Egg Game", "Other"})
        self.assertEqual([r["game"]["name"] for r in self.S.compare("shop_open", source_kind="user_recording")], ["Other"])
        self.assertEqual([r["game"]["name"] for r in self.S.compare("shop_open", genre="Obby")], ["Other"])
        self.assertEqual(len(self.S.findings(mechanic="egg shop")), 1)
        self.assertEqual(self.S.compare("rebirth"), [])

    def test_questions_stay_open_until_answered(self):
        q = self.S.ask(self.g["id"], "What happens after closing the first reward popup?")
        self.assertEqual(self.S.questions(status="open")[0]["id"], q)
        self.S.answer(q, "not in the evidence; record the first deposit", status="open")
        self.assertEqual(self.S.questions(self.g["id"])[0]["status"], "open")
        self.S.answer(q, "it returns to the map")
        self.assertEqual(self.S.questions(status="open"), [])

    def test_briefs_per_role(self):
        fid, _ = self.S.add_finding(self.g["id"], self.an, {"area": "ui", "moment": "cant_afford", "title": "can't afford state",
                                                            "observed": "button greys out", "result": "shows how much more is needed",
                                                            "evidence": [self.ev], "status": "observed", "uncertainty": "does it link to robux?",
                                                            "resolve": "screenshot of the popup", "evaluate": "testers understand in 3 s"})
        f = self.S.finding(fid)
        f["game_name"] = "Egg Game"
        steps = [{"seq": 1, "sees": "price", "action": "taps buy", "response": "greyed", "unlocks": "", "unclear": ""}]
        ev = self.S.evidence([self.ev])
        _, ui = studies.make_brief("ui", [f], steps, ev)
        self.assertIn("Interaction sequence", ui)
        self.assertIn("taps buy", ui)
        self.assertIn("ORIGINAL", ui)
        _, sc = studies.make_brief("scripter", [f], steps, ev)
        self.assertIn("Edge cases", sc)
        self.assertIn("testers understand in 3 s", sc)
        _, bd = studies.make_brief("builder", [f], steps, ev)
        self.assertIn("(marked: price)", bd)
        with self.assertRaises(studies.StudyError):
            studies.make_brief("ui", [], [], [])

    def test_old_research_scoring(self):
        old = [{"kind": "note", "title": "Shop", "summary": "there is a shop", "body": "", "sources": [{"url": "https://x"}]},
               {"kind": "report", "title": "Report", "summary": "core loop", "body": "unknown odds", "sources": []}]
        s = studies.score_old(old)
        self.assertEqual((s["findings"], s["with_screenshot"], s["steps"]), (1, 0, 0))
        self.assertIn("shop_open", s["journey_mentions"])

    def test_ideas_and_pins(self):
        fid, _ = self.S.add_finding(self.g["id"], self.an, {"title": "a", "observed": "a"})
        iid = self.S.add_idea("Phone-first shop")
        self.S.pin(iid, fid)
        self.S.pin(iid, fid)
        self.assertEqual(self.S.ideas()[0]["pins"], [fid])
        with self.assertRaises(studies.StudyError):
            self.S.pin(iid, "f_nope")


class Recording(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_frames_with_timestamps_and_sheets(self):
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "v.mp4"
        import subprocess
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=7:size=320x180:rate=10", str(vid)], check=True)
        out = studies.extract_recording(vid, tmp / "rec")
        frames = [f for f in out if f["kind"] == "frame"]
        self.assertGreaterEqual(len(frames), 3)
        self.assertEqual(frames[1]["t"], 2.0)
        self.assertTrue(any(f["kind"] == "sheet" for f in out))
        self.assertTrue(all((tmp / "rec" / f["file"]).is_file() for f in out))


class Charts(unittest.TestCase):
    def test_parse_rows(self):
        rows = research.parse_chart_rows("# x\n  1. Egg Game                         |   1.3M now | 97% | Simulation       |  238M visits | age 3mo | upd 19d | u10765288803 p123\n"
                                         "  2. Weird | Name                        |    912 now | ? | Obby | 1K visits | age 1d | upd 1d | u5 p6\n")
        self.assertEqual((rows[0]["ccu"], rows[0]["universe_id"], rows[0]["genre"]), (1300000, 10765288803, "Simulation"))
        self.assertEqual(rows[1]["place_id"], 6)


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send_json(self, m):
        self.sent.append(m)


class AppSide(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.lib = K.Library(root / "knowledge")
        self.S = studies.Studies(root / "knowledge" / "studies")
        self.emit = AsyncMock()
        p = patch.multiple(app, KB=self.lib, STUDY=self.S, emit=self.emit, kb_game=lambda: "main", study_jobs=[],
                           STUDY_JOBS=root / "jobs.json", study_tasks={}, research_jobs=[])
        p.start()
        self.addCleanup(p.stop)
        self.g = self.S.upsert_game("Egg Game", 111, 222, "https://www.roblox.com/games/222", "Simulation")
        self.an = self.S.start_analysis(self.g["id"])
        app.study_ctx["scout"] = {"gid": self.g["id"], "aid": self.an}
        self.addCleanup(app.study_ctx.clear)

    async def test_scout_tools_build_a_study(self):
        out = await app.study_tool("scout", "add_text_evidence", {"quote_or_fact": "First trail costs $500 and doubles speed",
                                                                  "source_url": "https://example.fandom.com/wiki/Trails", "source_title": "Wiki"})
        eid = out.split()[-1].rstrip(".")
        self.assertTrue(eid.startswith("e_"))
        self.assertIn("Saved step", await app.study_tool("scout", "add_step", {"moment": "first_upgrade", "sees": "trail shop",
                                                                                "action": "buys first trail", "response": "speed x2",
                                                                                "evidence": [eid]}))
        out = await app.study_tool("scout", "add_finding", {"area": "progression", "moment": "first_upgrade", "title": "Speed for money",
                                                            "observed": "first trail $500 gives 2x", "evidence": [eid], "status": "observed",
                                                            "role": "scripter", "idea": "speed charm", "evaluate": "test"})
        self.assertIn("Saved finding", out)
        self.assertIn("Not saved", await app.study_tool("scout", "add_finding", {"title": "x", "observed": "x", "evidence": ["e_fake"]}))
        self.assertIn("Not saved", await app.study_tool("scout", "ai_evidence", {"claim": "AI", "url": "nope"}))
        self.assertIn("open question", await app.study_tool("scout", "open_question", {"text": "what after the popup?"}))
        self.assertIn(eid, await app.study_tool("scout", "list_evidence", {}))
        self.assertIn("No study", await app.study_tool("ui", "list_evidence", {}))
        # every finding becomes a library entry any helper can search
        self.assertEqual(app.mirror_findings(self.g["id"]), 1)
        hits = self.lib.search("Speed for money", game="main")
        self.assertEqual(hits[0]["category"], "progression")
        self.assertEqual(app.mirror_findings(self.g["id"]), 0)     # not twice

    async def test_image_fetch_refuses_local_and_non_images(self):
        for bad in ("http://127.0.0.1/a.png", "http://localhost/a.png", "file:///etc/passwd", "ftp://x/a.png", "http://10.0.0.5/x.png"):
            with self.assertRaises(studies.StudyError):
                app.fetch_image(bad, Path(self.tmp.name), "x")
        out = await app.study_tool("scout", "save_image", {"url": "http://127.0.0.1:8000/x.png", "caption": "c",
                                                           "source_url": "https://example.fandom.com/wiki/A"})
        self.assertIn("Not saved", out)

    async def test_wiki_images_uses_the_wiki_api(self):
        import io as _io
        import json as _json
        calls = []

        class R(_io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_open(req, timeout=20):
            calls.append(req.full_url)
            if "prop=images" in req.full_url:
                return R(_json.dumps({"query": {"pages": {"1": {"images": [{"title": "File:Shop.png"}, {"title": "File:Theme.ogg"}]}}}}).encode())
            return R(_json.dumps({"query": {"pages": {"2": {"title": "File:Shop.png", "imageinfo": [{"url": "https://static.wikia.example/Shop.png",
                                                                                                        "thumburl": "https://static.wikia.example/Shop_1200.png", "mime": "image/png", "width": 800, "height": 600}]},
                                                     "3": {"title": "File:Theme.ogg", "imageinfo": [{"url": "https://x/Theme.ogg", "mime": "audio/ogg"}]}}}}).encode())
        with patch.object(app.urllib.request, "urlopen", fake_open), patch.object(app, "public_host", lambda h: True):
            out = app.wiki_images("https://egggame.fandom.com/wiki/Trail_Shop")
        self.assertEqual(out, [{"file": "File:Shop.png", "url": "https://static.wikia.example/Shop_1200.png", "w": 800, "h": 600}])
        self.assertTrue(calls[0].startswith("https://egggame.fandom.com/api.php?"))
        self.assertIn("titles=Trail_Shop", calls[0])
        with self.assertRaises(studies.StudyError):
            app.wiki_images("https://egggame.fandom.com/not-a-wiki-page")

    async def test_dashboard_messages(self):
        src = self.S.add_source(self.g["id"], "documentation", "Wiki", "https://example.fandom.com/wiki/Shop")
        ev = self.S.add_evidence(self.g["id"], src, "image", file="a.png", url="https://example.fandom.com/a.png", caption="shop")
        self.S.add_step(self.g["id"], self.an, {"moment": "first_action", "sees": "shop sign", "action": "walks in",
                                                "response": "shop opens", "evidence": [ev]})
        fid, _ = self.S.add_finding(self.g["id"], self.an, {"area": "ui", "moment": "shop_open", "title": "Shop shows rarity by colour",
                                                            "observed": "colour borders", "evidence": [ev], "status": "observed"})
        ws = FakeWS()
        await app.dash_ws(ws, "dash_state", {}, "Neo")
        self.assertEqual(ws.sent[-1]["games"][0]["findings"], 1)
        await app.dash_ws(ws, "dash_game", {"gid": self.g["id"]}, "Neo")
        v = ws.sent[-1]
        self.assertEqual(v["evidence"][0]["src"], f"/study/file/{self.g['id']}/a.png")
        self.assertEqual(v["evidence"][0]["label"], "Wiki / docs")
        await app.dash_ws(ws, "dash_compare", {"moment": "shop_open"}, "Neo")
        self.assertEqual(ws.sent[-1]["rows"][0]["game"]["id"], self.g["id"])
        # pin → idea, brief → library entry the UI Designer can retrieve
        await app.dash_ws(ws, "dash_pin", {"finding": fid, "title": "Rarity colours"}, "Neo")
        self.assertEqual(self.S.ideas()[0]["pins"], [fid])
        await app.dash_ws(ws, "dash_brief", {"kind": "ui", "findings": [fid]}, "Neo")
        b = ws.sent[-1]
        self.assertEqual(b["type"], "dash_brief")
        self.assertIn("shop sign", b["brief"]["body"])        # step shares the finding's evidence
        entry = self.lib.get(b["kb_id"], game="main")
        self.assertEqual((entry["kind"], entry["category"], entry["fields"]["role"]), ("brief", "ui-ux", "ui"))
        self.assertTrue(any(h["id"] == b["kb_id"] for h in self.lib.search("Shop shows rarity", game="main")))
        with patch.object(app, "run_agent", AsyncMock()) as ra:
            await app.dash_ws(ws, "dash_brief_send", {"id": b["brief"]["id"]}, "Neo")
            await asyncio.sleep(0)
        self.assertEqual(ra.await_args.args[0], "planner")
        self.assertIn(b["kb_id"], ra.await_args.args[1])
        self.assertIn("approve", ra.await_args.args[1])

    async def test_analysis_job_and_follow_up_question(self):
        async def fake_ask(aid, text, source="user"):
            self.assertIn("RESEARCH ONLY", text)
            self.assertIn("scout", app.research_only)
            await app.study_tool("scout", "add_text_evidence", {"quote_or_fact": "Eggs have HP", "source_url": "https://x.example/w"})
            eid = self.S.game_evidence(self.S.games()[0]["id"])[-1]["id"]
            await app.study_tool("scout", "add_finding", {"area": "onboarding", "moment": "first_action", "title": "Eggs have HP",
                                                          "observed": "egg HP bar", "evidence": [eid], "status": "observed"})
            return "summary"
        app.study_ctx.clear()
        with patch.object(app, "ask", fake_ask), patch.object(app.research, "run_rbx_research",
                                                              side_effect=research.ResearchError("offline")), \
                patch.dict(app.CONFIG, {"research_public_data": True}):
            job, err = await app.start_study("analyze", "Neo", reference="Some Egg Game")
            self.assertEqual(err, "")
            await app.study_tasks[job["id"]]
        self.assertEqual(job["status"], "done", job.get("message"))
        self.assertIn("1 findings (1 with evidence)", job["message"])
        self.assertNotIn("scout", app.research_only)
        self.assertNotIn("scout", app.study_ctx)
        gid = job["gid"]

        async def answers(aid, text, source="user"):
            qid = text.split("Question ")[1].split(":")[0]
            await app.study_tool("scout", "answer_question", {"question_id": qid, "status": "open",
                                                              "answer": "evidence ends before the popup; record the first deposit"})
            return "kept open"
        qid = self.S.ask(gid, "What happens when the player closes the first reward popup?")
        with patch.object(app, "ask", answers):
            job, err = await app.start_study("question", "Neo", gid=gid, qid=qid, question="popup?")
            await app.study_tasks[job["id"]]
        self.assertEqual(job["message"], "saved for the next playtest/recording")
        self.assertEqual(self.S.questions(gid, status="open")[0]["id"], qid)

    async def test_one_study_at_a_time(self):
        app.study_jobs.append({"id": "S1", "status": "running"})
        job, err = await app.start_study("analyze", "Neo", reference="x")
        self.assertIsNone(job)
        self.assertIn("already", err)


if __name__ == "__main__":
    unittest.main()


SAMPLE = """
# watch: video report

- **Source:** https://www.youtube.com/watch?v=abc
- **Local media:** `/tmp/w/watch-x/video.mp4`
- **Title:** Break and Steal an Egg beginner guide
- **Uploader:** SomeYoutuber
- **Duration:** 08:20 (500.0s)
- **Detail:** balanced

## Frames

Frames live at: `/tmp/w/watch-x/frames`

- `/tmp/w/watch-x/frames/frame_0001.jpg` (t=00:00, reason=scene)
- `/tmp/w/watch-x/frames/frame_0002.jpg` (t=01:05, reason=scene)

## Transcript

_Source: captions (en)._

```
[00:01] welcome back
[01:05] this is the shop
```

---
_Work dir: `/tmp/w/watch-x` — delete when done._
"""


class Video(unittest.TestCase):
    def test_parse_report(self):
        import videowatch as V
        r = V.parse_report(SAMPLE)
        self.assertEqual((r["title"], r["uploader"], r["duration"]), ("Break and Steal an Egg beginner guide", "SomeYoutuber", 500.0))
        self.assertEqual([f["t"] for f in r["frames"]], [0.0, 65.0])
        self.assertIn("this is the shop", r["transcript"])
        g = V.parse_report("## Answer (from Gemini)\n\n_These are Gemini's observations._\n\n- 0:12 player spawns\n- 1:05 opens shop\n\n---\n")
        self.assertEqual(V.gemini_notes(g["gemini"]), [(12.0, "0:12 player spawns"), (65.0, "1:05 opens shop")])

    def test_links_open_at_the_moment(self):
        import videowatch as V
        self.assertEqual(V.timed_link("https://www.youtube.com/watch?v=abc", 65.4), "https://www.youtube.com/watch?v=abc&t=65s")
        self.assertEqual(V.timed_link("https://youtu.be/abc", 5), "https://youtu.be/abc?t=5s")
        self.assertEqual(V.timed_link("https://example.com/v.mp4", 5), "https://example.com/v.mp4#t=5")

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_vendored_watch_runs_on_a_local_file(self):
        import subprocess
        import videowatch as V
        tmp = Path(tempfile.mkdtemp())
        vid = tmp / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=6:size=320x180:rate=10", str(vid)], check=True)
        rep = V.run(str(vid), tmp / "out")
        self.assertGreaterEqual(len(rep["frames"]), 3)
        self.assertTrue(all(Path(f["path"]).is_file() for f in rep["frames"]))
        with self.assertRaises(V.WatchError):
            V.run("not a link", tmp / "out")


class VideoImport(AppSide):
    async def test_video_frames_become_labelled_evidence_and_video_is_deleted(self):
        work = {}

        def fake_run(url, out_dir, engine="local", question="", start=None, end=None, gemini_key="", timeout=900):
            out_dir.mkdir(parents=True, exist_ok=True)
            work[engine] = out_dir
            if engine == "gemini":
                self.assertEqual(gemini_key, "SECRET-KEY")
                return {"gemini": "- 0:30 the shop opens with three tiers", "frames": [], "transcript": "", "title": "", "uploader": "", "errors": []}
            (out_dir / "video.mp4").write_bytes(b"x")
            frames = []
            for i, t in enumerate((0.0, 30.0)):
                f = out_dir / f"frame_{i}.jpg"
                f.write_bytes(b"jpg")
                frames.append({"path": str(f), "t": t})
            return {"title": "Beginner guide", "uploader": "Someone", "frames": frames, "transcript": "[00:30] the shop", "gemini": "", "errors": []}
        with patch.object(app.videowatch, "run", fake_run), patch.object(app, "public_host", lambda h: True), \
                patch.dict(app.CONFIG, {"gemini_api_key": "SECRET-KEY"}), \
                patch.object(app.videowatch, "check_gemini", lambda k, timeout=15: (True, "Connected")), \
                patch.dict(app.gemini_check, {"ok": None, "at": 0, "msg": "", "hash": ""}):
            out = await app.study_tool("scout", "watch_video", {"url": "https://www.youtube.com/watch?v=abc"})
        self.assertIn("2 frames", out)
        self.assertIn("Gemini's notes", out)
        self.assertNotIn("SECRET-KEY", out)
        self.assertFalse(work["local"].exists())          # downloaded video + scratch deleted
        ev = self.S.game_evidence(self.g["id"])
        frames = [e for e in ev if e["kind"] == "frame"]
        self.assertEqual([e["source_kind"] for e in frames], ["public_footage", "public_footage"])
        self.assertEqual(frames[1]["t"], 30.0)
        self.assertTrue((self.S.game_folder(self.g["id"]) / frames[1]["file"]).is_file())
        gem = [e for e in ev if e["caption"].startswith("Gemini:")]
        self.assertEqual(gem[0]["t"], 30.0)
        self.assertIn("Gemini", gem[0]["source_title"])
        link = app.evidence_out({**frames[1], "label": ""})["link"]
        self.assertTrue(link.endswith("&t=30s"))

    async def test_video_refuses_bad_links(self):
        self.assertIn("Not saved", await app.study_tool("scout", "watch_video", {"url": "file:///etc/passwd"}))
        with patch.object(app, "public_host", lambda h: False):
            self.assertIn("Not saved", await app.study_tool("scout", "watch_video", {"url": "http://192.168.1.5/v.mp4"}))


class GeminiKey(unittest.IsolatedAsyncioTestCase):
    def test_check_with_google(self):
        import io as _io
        import urllib.error
        import videowatch as V
        seen = {}

        class R(_io.BytesIO):
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def ok(req, timeout=15):
            seen["url"], seen["hdr"] = req.full_url, req.headers
            return R(b'{"models": [{"name": "models/x"}]}')
        with patch("urllib.request.urlopen", ok):
            good, msg = V.check_gemini("KEY123")
        self.assertTrue(good)
        self.assertNotIn("KEY123", seen["url"])                 # key travels in a header, not the URL
        self.assertEqual(seen["hdr"].get("X-goog-api-key"), "KEY123")

        def bad(req, timeout=15):
            raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, None)
        with patch("urllib.request.urlopen", bad):
            good, msg = V.check_gemini("KEY123")
        self.assertFalse(good)
        self.assertIn("didn't accept", msg)

        def offline(req, timeout=15):
            raise urllib.error.URLError("no network")
        with patch("urllib.request.urlopen", offline):
            self.assertFalse(V.check_gemini("KEY123")[0])
        self.assertFalse(V.check_gemini("")[0])

    async def test_checked_once_per_key(self):
        calls = []

        def fake(key, timeout=15):
            calls.append(key)
            return True, "Connected: Google accepted your Gemini key."
        with patch.object(app.videowatch, "check_gemini", fake), patch.dict(app.CONFIG, {"gemini_api_key": "A"}), \
                patch.dict(app.gemini_check, {"ok": None, "at": 0, "msg": "", "hash": ""}):
            self.assertTrue((await app.check_gemini_key())["ok"])
            await app.check_gemini_key()
            self.assertEqual(calls, ["A"])                       # cached for the same key
            await app.check_gemini_key(force=True)               # "Test again"
            self.assertEqual(len(calls), 2)
            app.CONFIG["gemini_api_key"] = "B"
            await app.check_gemini_key()
            self.assertEqual(calls[-1], "B")                     # a new key is tested
