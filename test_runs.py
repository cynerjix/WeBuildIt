"""Friends' computers: leases, limits, what may come back, conflicts, adding, taking back and crashes."""
import base64
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import app
import runs
import team
from test_team import TeamCase, act, away


def b64(s):
    return base64.b64encode(s.encode()).decode()


class RunCase(TeamCase):
    def setUp(self):
        super().setUp()
        self.ws = Path(tempfile.mkdtemp())
        for p, s in {"src/client/A.luau": "a1\na2\na3\na4\na5\na6\na7\n", "src/server/S.luau": "return 1\n", "vault/project.md": "an obby", "vault/plan.json": "PRIVATE-PLAN",
                     "vault/state/session.json": "PRIVATE-CHAT", "vault/design/style-guide.md": "bright", "src/client/.hidden.luau": "no"}.items():
            (self.ws / p).parent.mkdir(parents=True, exist_ok=True)
            (self.ws / p).write_text(s)
        self.p = [patch.object(app, "WORKSPACE", self.ws), patch.object(app, "PREVIEWS", self.ws / "none"), patch.object(runs, "BEAT", 15)]
        for x in self.p:
            x.start()
        self.runs = app.teamweb.runs

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.ws, ignore_errors=True)
        super().tearDown()

    def computer(self, person, roles=("ui", "vfx", "scripter"), **kw):
        r = act(person, "runner_offer", roles=list(roles), **{"slots": 1, "day": 10, "usd": 2, "pool": False, **kw})
        self.assertEqual(r.status_code, 200, r.text)
        s = r.json()["link"].split("#run.")[1]
        c = away()
        t = c.post("/team/run/pair", json={"secret": s, "device": "Laptop"})
        self.assertEqual(t.status_code, 200, t.text)
        c.headers["Authorization"] = "Bearer " + t.json()["token"]
        self.assertEqual(away().post("/team/run/pair", json={"secret": s}).status_code, 410)
        return c

    def claim(self, c):
        """like /team/run/next, without waiting 20 seconds when there is nothing"""
        return self.runs.claim(self.runs.who(c.headers["authorization"][7:]))

    def send(self, c, job, files=(), ok=True, **kw):
        base = {f["path"]: runs.sha(base64.b64decode(f["data"])) for f in job["files"]}
        rows = [{"path": p, "base": base.get(p), "data": None if s is None else b64(s)} for p, s in files]
        return c.post("/team/run/result", json={"lease": job["lease"], "fence": job["fence"], "ok": ok, "summary": "DONE: did it", "files": rows, **kw})

    def ask(self, person, agent="ui", member=None, text="do it", targets=""):
        r = act(person, "ask", agent=agent, text=text, where="run:" + (member or person.member), targets=targets)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def state(self, aid):
        return app.teamweb.team.get_ask(aid)["state"]

    def cards(self, c):
        return [x for x in c.get("/team/state").json()["reviews"] if x["kind"] == "change"]


class Jobs(RunCase):
    def test_what_the_other_computer_gets(self):
        o = self.share()
        g = self.join(o)
        c = self.computer(g)
        self.ask(g)
        job = self.claim(c)
        self.assertEqual({f["path"] for f in job["files"]}, {"src/client/A.luau", "src/server/S.luau", "vault/project.md", "vault/design/style-guide.md"})
        self.assertNotIn("PRIVATE", str([base64.b64decode(f["data"]) for f in job["files"]]))
        self.assertIsNone(self.claim(c))

    def test_one_job_goes_to_one_computer(self):
        g = self.join(self.share())
        cs = [self.computer(g) for _ in range(4)]
        self.ask(g)
        with ThreadPoolExecutor(4) as ex:
            got = [j for j in ex.map(self.claim, cs) if j]
        self.assertEqual(len(got), 1)

    def test_limits_pause_and_turns(self):
        o = self.share()
        s, m = self.join(o, "Sam"), self.join(o, "Maya")
        cs, cm = self.computer(s, slots=3, day=3), self.computer(m)
        rid = [r for r in self.runs.runners() if r["member"] == s.member][0]["id"]
        for i in range(5):
            self.ask(s, text=f"s{i}")
        self.ask(m, text="m0")
        with patch.dict(app.CONFIG, {"team_max_jobs": 2}):
            a, b, no = self.claim(cs), self.claim(cs), self.claim(cs)
            self.assertTrue(a and b and not no)                   # two places in the project
            self.assertIsNone(self.claim(cm))
            self.assertIn("project's limit", [x["reason"] for x in m.get("/team/state").json()["asks"] if x["text"] == "m0"][0])
            self.send(cs, a)
            self.assertTrue(self.claim(cm))
        act(s, "runner_pause", id=rid, on=True)
        self.assertIsNone(self.claim(cs))
        act(s, "runner_pause", id=rid, on=False)
        self.send(cs, b)
        self.assertTrue(self.claim(cs))
        self.assertIsNone(self.claim(cs))                         # 3 a day
        self.assertIn("limit of 3", [x["reason"] for x in s.get("/team/state").json()["asks"] if x["state"] == "queued"][0])

    def test_never_on_somebody_elses_plan_without_a_yes(self):
        o = self.share()
        s, m = self.join(o, "Sam"), self.join(o, "Maya")
        cm = self.computer(m)
        self.assertEqual(act(s, "ask", agent="ui", text="x", where="run:" + m.member).status_code, 400)
        cp = self.computer(m, pool=True)
        self.ask(s, member=m.member)
        self.assertIsNone(self.claim(cm))
        job = self.claim(cp)
        self.assertTrue(job)
        app.teamweb.team.run("UPDATE jobs SET deadline=1")
        self.runs.sweep()
        a = app.teamweb.team.asks()[0]
        self.assertEqual((a["state"], a["payer"]), ("interrupted", "run:" + m.member))    # waits for a person, no new plan
        self.assertIsNone(self.claim(cp))
        self.assertEqual(act(o, "ask_again", id=a["id"]).status_code, 403)

    def test_late_results_after_a_lost_lease(self):
        g = self.join(self.share())
        c = self.computer(g)
        aid = self.ask(g)
        job = self.claim(c)
        app.teamweb.team.run("UPDATE jobs SET deadline=1")
        self.assertEqual(self.runs.sweep(), 1)
        self.assertEqual(self.state(aid), "interrupted")
        self.assertFalse(c.post("/team/run/beat", json={"lease": job["lease"], "fence": job["fence"]}).json()["ok"])
        self.assertEqual(self.send(c, job, [("src/client/A.luau", "late")]).status_code, 409)
        act(g, "ask_again", id=aid)
        new = self.claim(c)
        self.assertGreater(new["fence"], job["fence"])
        self.assertEqual(self.send(c, job, [("src/client/A.luau", "late")]).status_code, 409)
        self.assertEqual(self.send(c, new, [("src/client/A.luau", "good")]).status_code, 200)
        self.assertTrue(self.send(c, new, [("src/client/A.luau", "good")]).json()["repeat"])        # same answer twice = one proposal
        self.assertEqual(len(self.cards(g)), 1)

    def test_removed_or_stopped_while_running(self):
        o = self.share()
        for how in ("remove", "role", "runner_off", "ask_cancel", "solo"):
            g = self.join(o, how)
            c = self.computer(g)
            aid = self.ask(g)
            job = self.claim(c)
            rid = [r for r in self.runs.runners() if r["member"] == g.member][0]["id"]
            r = act(o, how, member=g.member, role="reviewer", id=rid if how == "runner_off" else aid)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertIn(self.send(c, job, [("src/client/A.luau", "late")]).status_code, (401, 403, 409), how)
            self.assertEqual(app.teamweb.team.one("SELECT COUNT(*) n FROM changes")["n"], 0, how)
            if how in ("runner_off", "ask_cancel"):
                act(o, "remove", member=g.member)

    def test_jobs_on_the_same_files_take_turns(self):
        o = self.share()
        s, m = self.join(o, "Sam"), self.join(o, "Maya")
        cs, cm = self.computer(s), self.computer(m)
        self.ask(s, targets="src/client/ui")
        b = self.ask(m, "vfx", targets="src/client/ui/Shop.luau")
        j = self.claim(cs)
        self.assertIsNone(self.claim(cm))
        self.assertIn("Sam's job is changing", next(x["reason"] for x in m.get("/team/state").json()["asks"] if x["id"] == b))
        self.send(cs, j)
        self.assertTrue(self.claim(cm))
        self.assertEqual(act(s, "ask", agent="ui", text="x", where="run:" + s.member, targets="src/server/S.luau").status_code, 400)


class OnTheFriendsSide(unittest.TestCase):
    """runner.py doesn't trust the host either"""
    def test_your_limits_hold_whatever_the_host_sends(self):
        import runner
        import time
        cfg, job = {"day": 2, "slots": 1, "usd": 1.0}, {"usd": 500, "seconds": 9e9, "model": "sonnet"}
        self.assertEqual(runner.fits(cfg, job, [], 0), "")
        self.assertEqual((job["usd"], job["seconds"]), (1.0, 2700))
        self.assertIn("a day", runner.fits(cfg, job, [time.time()] * 2, 0))
        self.assertIn("same time", runner.fits(cfg, job, [], 1))
        self.assertEqual(runner.fits(cfg, job, [1.0, 2.0], 0), "")          # yesterday doesn't count
        self.assertIn("model", runner.fits(cfg, {**job, "model": "--dangerously-skip-permissions"}, [], 0))

    def test_files_stay_in_the_job_folder(self):
        import runner
        box = Path(tempfile.mkdtemp())
        for bad in ("../x", "/etc/x", "a/../../x", "C:/x", "a\\b", ""):
            with self.assertRaises(runner.Refused, msg=bad):
                runner.safe(box, bad)
        (box / "a.luau").write_text("1")
        (box / "b.luau").write_text("2")
        (box / "link").symlink_to("/etc")
        got = runner.collect(box, {"a.luau": runner.sha(b"1"), "gone.luau": "x"})
        self.assertEqual([(f["path"], f["data"] is None) for f in got], [("b.luau", False), ("gone.luau", True)])


class WhatComesBack(RunCase):
    def test_bad_files_are_refused(self):
        g = self.join(self.share())
        c = self.computer(g, day=100)
        bad = [[("../x.luau", "x")], [("/etc/x.luau", "x")], [("src/client/../../x.luau", "x")], [("src\\client\\x.luau", "x")], [("C:/x.luau", "x")], [("src/client/con.luau", "x")], [("src/client/a:b.luau", "x")],
               [("src/client/x.luau ", "x")], [("src/server/S.luau", "x")], [("src/client/a.luau", "x")], [("src/client/x.exe", "x")], [("src/client/x.rbxl", "x")], [("default.project.json", "{}")], [("vault/project.md", "x")],
               [("src/client/B.luau", "x"), ("src/client/b.luau", "x")], [("src/client/" + "x" * 200 + ".luau", "x")], [(f"src/client/{i}.luau", "x") for i in range(61)], [("src/client/big.luau", "x" * 600_000)]]
        for files in bad:
            aid = self.ask(g)
            r = self.send(c, self.claim(c), files)
            self.assertTrue(r.json().get("refused"), files[0][0][:60])
            self.assertEqual(self.state(aid), "blocked")
        for row in ({"path": "src/client/A.luau", "base": "wrong", "data": b64("x")}, {"path": "src/client/N.luau", "base": None, "data": "!!"}, {"path": "src/client/N.luau", "base": None, "data": base64.b64encode(b"\xff\xfe\x00").decode()}, "text", {"path": 5}):
            self.ask(g)
            j = self.claim(c)
            r = c.post("/team/run/result", json={"lease": j["lease"], "fence": j["fence"], "ok": True, "files": [row]})
            self.assertTrue(r.json().get("refused"), row)
        self.assertEqual(self.cards(g), [])

    def test_files_outside_the_agreed_job(self):
        g = self.join(self.share())
        c = self.computer(g)
        self.ask(g, targets="src/client/ui")
        self.assertIn("wasn't part of this job", self.send(c, self.claim(c), [("src/client/A.luau", "x")]).json()["refused"])

    def test_a_link_in_the_game_folder_is_never_followed(self):
        o = self.share()
        g = self.join(o)
        c = self.computer(g)
        out = Path(tempfile.mkdtemp())
        (out / "victim.luau").write_text("keep")
        (self.ws / "src/client/link").symlink_to(out, target_is_directory=True)
        self.ask(g)
        job = self.claim(c)
        self.assertFalse([f for f in job["files"] if "link" in f["path"]])
        self.send(c, job, [("src/client/link/victim.luau", "evil")])
        for x in app.teamweb.team.all("SELECT name, rev FROM changes"):
            self.assertNotEqual(act(o, "change_add", name=x["name"], rev=x["rev"]).status_code, 200)
        self.assertEqual((out / "victim.luau").read_text(), "keep")
        self.assertEqual(o.get("/team/state").status_code, 200)

    def test_only_the_owner_adds_and_viewers_see_no_code(self):
        o = self.share()
        g, v, j = self.join(o), self.join(o, "Vi", "viewer"), self.join(o, "Jules", "reviewer")
        c = self.computer(g)
        self.ask(g)
        self.send(c, self.claim(c), [("src/client/New.luau", "return 'x'"), ("src/client/A.luau", None)])
        x = self.cards(o)[0]
        self.assertEqual({f["kind"] for f in x["files"]}, {"new", "deleted"})
        for p in (g, v, j):
            self.assertEqual(act(p, "change_add", name=x["name"], rev=1).status_code, 403)
        self.assertEqual(v.get(f"/team/change/{x['name']}/1").status_code, 403)
        self.assertIn("+return 'x'", str(j.get(f"/team/change/{x['name']}/1").json()))
        self.assertFalse((self.ws / "src/client/New.luau").exists())
        r = act(o, "change_add", name=x["name"], rev=1)
        self.assertEqual(r.json()["revision"], 2)
        self.assertTrue((self.ws / "src/client/New.luau").exists())
        self.assertFalse((self.ws / "src/client/A.luau").exists())
        self.assertEqual(act(o, "change_add", name=x["name"], rev=1).status_code, 409)
        self.assertEqual(act(o, "change_undo", name=x["name"], rev=1).status_code, 200)
        self.assertTrue((self.ws / "src/client/A.luau").read_text().startswith("a1"))
        self.assertFalse((self.ws / "src/client/New.luau").exists())


class Collisions(RunCase):
    def two(self, one, two_):
        o = self.share()
        s, m = self.join(o, "Sam"), self.join(o, "Maya")
        cs, cm = self.computer(s), self.computer(m)
        self.ask(s, text="sam's"), self.ask(m, "vfx", text="maya's")
        js, jm = self.claim(cs), self.claim(cm)
        self.send(cs, js, [("src/client/A.luau", one)])
        self.send(cm, jm, [("src/client/A.luau", two_)])
        by = {x["title"]: x for x in self.cards(o)}
        self.assertEqual(act(o, "change_add", name=by["sam's"]["name"], rev=1).status_code, 200)
        return o, s, m, cm, by["maya's"]["name"]

    def test_different_places_can_be_combined(self):
        base = "a1\na2\na3\na4\na5\na6\na7\n"
        o, s, m, cm, name = self.two(base.replace("a1", "SAM"), base.replace("a7", "MAYA"))
        x = next(c for c in self.cards(o) if c["name"] == name)
        self.assertEqual(x["conflicts"], ["src/client/A.luau"])
        r = act(o, "change_add", name=name, rev=1)
        self.assertEqual(r.status_code, 409)
        self.assertIn("SAM", (self.ws / "src/client/A.luau").read_text())
        d = m.get(f"/team/change/{name}/1").json()["files"][0]
        self.assertIn("+SAM", d["since"])
        self.assertIn("+MAYA", d["diff"])
        self.assertEqual(act(s, "change_combine", name=name, rev=1).status_code, 403)
        self.assertEqual(act(m, "change_combine", name=name, rev=1).status_code, 200)
        x = next(c for c in self.cards(o) if c["name"] == name)
        self.assertEqual((x["rev"], x["state"], x["conflicts"]), (2, "review", []))
        self.assertEqual(act(o, "change_add", name=name, rev=2).status_code, 200)
        self.assertEqual((self.ws / "src/client/A.luau").read_text(), "SAM\na2\na3\na4\na5\na6\nMAYA\n")

    def test_same_lines_keep_both_versions_and_can_be_redone(self):
        o, s, m, cm, name = self.two("sam\n", "maya\n")
        self.assertEqual(act(m, "change_combine", name=name, rev=1).status_code, 409)
        self.assertEqual((self.ws / "src/client/A.luau").read_text(), "sam\n")
        self.assertEqual(act(o, "change_redo", name=name, rev=1).status_code, 403)          # that would spend Maya's plan
        self.assertEqual(act(m, "change_redo", name=name, rev=1).status_code, 200)
        job = self.claim(cm)
        self.assertIn("+maya", job["prompt"])
        self.assertEqual(base64.b64decode(next(f["data"] for f in job["files"] if f["path"] == "src/client/A.luau")), b"sam\n")
        self.send(cm, job, [("src/client/A.luau", "sam\nmaya\n")])
        x = next(c for c in self.cards(o) if c["name"] == name)
        self.assertEqual((x["rev"], x["conflicts"]), (2, []))

    def test_taking_back_protects_newer_work(self):
        o, s, m, cm, name = self.two("sam\n", "maya\n")
        sam = next(c for c in self.cards(o) if c["title"] == "sam's")["name"]
        (self.ws / "src/client/A.luau").write_text("newer\n")
        r = act(o, "change_undo", name=sam, rev=1)
        self.assertEqual(r.status_code, 409)
        self.assertEqual((self.ws / "src/client/A.luau").read_text(), "newer\n")

    def test_not_while_the_hosts_helper_writes_there(self):
        o = self.share()
        g = self.join(o)
        c = self.computer(g)
        self.ask(g)
        self.send(c, self.claim(c), [("src/client/A.luau", "x")])
        n = self.cards(o)[0]["name"]
        with patch.dict(app.stats["ui"], {"status": "working"}):
            self.assertIn("UI Builder", act(o, "change_add", name=n, rev=1).json()["error"])
        self.assertEqual(act(o, "change_add", name=n, rev=1).status_code, 200)

    def test_a_crash_halfway_leaves_nothing_half_done(self):
        o = self.share()
        g = self.join(o)
        c = self.computer(g)
        self.ask(g)
        self.send(c, self.claim(c), [("src/client/A.luau", "new"), ("src/client/B.luau", "new")])
        n = self.cards(o)[0]["name"]
        real, calls = runs.Runs.put, []

        def dies(ws, rel, data):
            calls.append(rel)
            if len(calls) == 2:
                raise KeyboardInterrupt          # the power goes out: no clean-up code runs
            real(ws, rel, data)
        with patch.object(runs.Runs, "put", staticmethod(dies)), patch.object(runs.Runs, "put_back"), self.assertRaises(BaseException):
            self.runs.add({"name": "Neo", "member": "x", "role": "owner"}, n, 1)
        app.teamweb.team.run("UPDATE intents SET state='open'")
        self.assertEqual((self.ws / "src/client/A.luau").read_text(), "new")
        self.assertEqual(self.runs.repair(), 1)
        self.assertTrue((self.ws / "src/client/A.luau").read_text().startswith("a1"))
        self.assertFalse((self.ws / "src/client/B.luau").exists())
        self.assertEqual(self.runs.repair(), 0)

    def test_a_restart_keeps_running_jobs(self):
        g = self.join(self.share())
        c = self.computer(g)
        aid = self.ask(g)
        job = self.claim(c)
        t = app.teamweb.team
        app.teamweb.team = team.Team(t.folder)
        t.close()
        self.assertEqual(self.send(c, job, [("src/client/A.luau", "x")]).status_code, 200)
        self.assertEqual(self.state(aid), "done")

    def test_the_hosts_own_changes_count_as_a_new_version(self):
        self.share()
        self.runs.notice("")
        self.assertFalse(self.runs.notice("x"))
        (self.ws / "src/client/A.luau").write_text("changed by a helper")
        self.assertTrue(self.runs.notice("The UI Builder"))
        self.assertEqual(self.runs.revision(), 2)


if __name__ == "__main__":
    unittest.main()
