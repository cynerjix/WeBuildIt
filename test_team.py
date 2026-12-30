"""Playing together, through the real web app: invites, devices, roles, what a guest can reach, and going solo again."""
import asyncio
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app
import team
import teamweb

URL = "https://village.example.com"


def local():
    return TestClient(app.app, base_url="http://localhost:8000", client=("127.0.0.1", 5000))


def away():   # through a tunnel: also arrives from 127.0.0.1, but with a public name and a forwarding header
    return TestClient(app.app, base_url=URL, client=("127.0.0.1", 5001), headers={"cf-connecting-ip": "203.0.113.9"})


def act(c, action, request=None, **payload):
    return c.post("/team/do", json={"request": request or uuid4().hex, "action": action, "payload": payload})


def live(c, **kw):   # the test client forgets the host name for websockets
    return c.websocket_connect(str(c.base_url).rstrip("/").replace("http", "ws", 1) + "/ws", **kw)


def until(ws, kind, n=200):
    return next(m for m in (ws.receive_json() for _ in range(n)) if m["type"] == kind)


class TeamCase(unittest.TestCase):
    def setUp(self):
        self.old = app.teamweb.team
        app.teamweb.team = team.Team(tempfile.mkdtemp())
        app.teamweb.tries.clear()
        self.cfg = patch.dict(app.CONFIG, {"verify_on_start": False})
        self.cfg.start()

    def tearDown(self):
        self.cfg.stop()
        app.teamweb.team.close()
        app.teamweb.team = self.old

    def share(self):
        c = local()
        r = c.post("/team/share", json={"name": "Neo", "color": "#3b82f6", "url": URL})
        self.assertEqual(r.status_code, 200, r.text)
        return c

    def link(self, owner, name="Sam", role="editor", hours=24):
        r = act(owner, "invite", label=name, role=role, hours=hours)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["link"].split("#")[1]

    def join(self, owner, name="Sam", role="editor"):
        g = away()
        r = g.post("/team/accept", json={"secret": self.link(owner, name, role), "name": name, "color": "#10b981", "device": "Laptop"})
        self.assertEqual(r.status_code, 200, r.text)
        g.member = next(m["id"] for m in app.teamweb.team.members() if m["name"] == name)
        return g


class Solo(TeamCase):
    def test_a_tunnel_to_a_village_that_isnt_shared_gets_nothing(self):
        c = away()
        for path in ("/", "/state", "/skills", "/files/screens/x.png"):
            self.assertEqual(c.get(path).status_code, 403, path)
        with self.assertRaises(WebSocketDisconnect):
            with live(c) as ws:
                ws.receive_json()

    def test_another_website_cannot_press_buttons_here(self):
        c = local()
        with self.assertRaises(WebSocketDisconnect):
            with live(c, headers={"origin": "https://evil.example"}) as ws:
                ws.receive_json()
        self.assertEqual(c.post("/upload", json={}, headers={"origin": "https://evil.example"}).status_code, 403)
        with live(c, headers={"origin": "http://localhost:8000"}) as ws:
            self.assertEqual(ws.receive_json()["role"], "editor")

    def test_only_the_host_pc_can_start_sharing(self):
        self.assertEqual(away().post("/team/share", json={"name": "X"}).status_code, 403)
        with patch.object(app, "PASSWORD", "pw"):
            c = away()
            c.post("/login", json={"password": "pw"})
            self.assertEqual(c.post("/team/share", json={"name": "X"}).status_code, 403)
        self.assertFalse(app.teamweb.on)

    def test_addresses_that_cannot_work_are_refused(self):
        for bad in ("http://localhost:8000", "http://village.example.com", "javascript:alert(1)", "https://a.b/path", "https://127.0.0.1", "ftp://x.y"):
            with self.assertRaises(team.TeamError, msg=bad):
                teamweb.check_public_url(bad)
        self.assertEqual(teamweb.check_public_url("https://v.example.com/"), "https://v.example.com")
        self.assertEqual(teamweb.check_public_url("http://192.168.1.5:8000", lan=True), "http://192.168.1.5:8000")


class Joining(TeamCase):
    def test_invite_then_join_then_used_up(self):
        o = self.share()
        s = self.link(o)
        g = away()
        seen = g.post("/team/look", json={"secret": s}).json()
        self.assertEqual((seen["by"], seen["role"]), ("Neo", "editor"))
        self.assertEqual(g.get("/state").status_code, 401)            # looking isn't joining
        r = g.post("/team/accept", json={"secret": s, "name": "Sam"})
        self.assertIn("HttpOnly", r.headers["set-cookie"])
        self.assertIn("Secure", r.headers["set-cookie"])
        self.assertEqual(g.get("/state").status_code, 200)
        self.assertEqual(away().post("/team/accept", json={"secret": s, "name": "Eve"}).status_code, 410)

    def test_two_people_race_for_one_link(self):
        s = self.link(self.share())
        with ThreadPoolExecutor(8) as ex:
            codes = list(ex.map(lambda i: away().post("/team/accept", json={"secret": s, "name": f"P{i}"}).status_code, range(8)))
        self.assertEqual(sorted(codes), [200] + [410] * 7)
        self.assertEqual(len(app.teamweb.team.members()), 2)

    def test_expired_and_cancelled_links(self):
        o = self.share()
        s = self.link(o)
        app.teamweb.team.run("UPDATE invites SET expires=1")
        self.assertEqual(away().post("/team/accept", json={"secret": s, "name": "A"}).status_code, 410)
        s = self.link(o)
        act(o, "invite_revoke", id=app.teamweb.team.invites()[0]["id"])
        self.assertEqual(away().post("/team/accept", json={"secret": s, "name": "A"}).status_code, 410)

    def test_secrets_are_not_kept_or_shown_again(self):
        o, rid = self.share(), uuid4().hex
        s = act(o, "invite", request=rid, label="Sam", role="viewer", hours=24).json()["link"].split("#")[1]
        again = act(o, "invite", request=rid, label="Sam", role="viewer", hours=24).json()
        self.assertTrue(again["repeat"])
        self.assertNotIn("link", again)
        self.assertEqual(len(app.teamweb.team.invites()), 1)
        app.teamweb.team.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.assertNotIn(s.encode(), app.teamweb.team.path.read_bytes())
        self.assertNotIn(s, json.dumps(o.get("/team/state").json()))

    def test_room_for_four(self):
        o = self.share()
        for n in ("Sam", "Maya", "Jules"):
            self.join(o, n)
        r = act(o, "invite", label="Fifth", role="viewer", hours=24)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(len(app.teamweb.team.members()), 4)

    def test_same_person_on_a_second_computer(self):
        o = self.share()
        g = self.join(o)
        s = act(g, "pair_start").json()["link"].split("#")[1]
        new = away()
        code = new.post("/team/pair/ask", json={"secret": s, "device": "Desktop"}).json()["code"]
        self.assertTrue(new.post("/team/pair/finish", json={"secret": s}).json()["waiting"])
        ask = g.get("/team/state").json()["pair"]
        self.assertEqual((ask["code"], ask["device"]), (code, "Desktop"))
        self.assertIsNone(o.get("/team/state").json()["pair"])         # only that person sees it
        self.assertEqual(act(o, "pair_answer", id=ask["id"], ok=True).status_code, 400)
        self.assertEqual(act(g, "pair_answer", id=ask["id"], ok=True).status_code, 200)
        self.assertTrue(new.post("/team/pair/finish", json={"secret": s}).json()["ok"])
        self.assertEqual(new.post("/team/pair/finish", json={"secret": s}).status_code, 410)
        me = new.get("/team/state").json()["me"]
        self.assertEqual((me["id"], me["role"]), (g.member, "editor"))
        self.assertEqual(len(app.teamweb.team.members()), 2)
        old = [d for d in app.teamweb.team.devices(g.member) if d["name"] == "Laptop"][0]
        act(new, "sign_out", device=old["id"])
        self.assertEqual(g.get("/state").status_code, 401)
        self.assertEqual(new.get("/state").status_code, 200)


class Roles(TeamCase):
    def test_what_each_role_can_open(self):
        o = self.share()
        for role in ("viewer", "reviewer", "editor"):
            g = self.join(o, role, role)
            self.assertEqual(g.get("/state").status_code, 200)
            for path in ("/skills", "/memory/planner", "/activity", "/roadmap", "/knowledge/export.zip", "/helper/planner/desk", "/checkpoint/" + "a" * 32, "/study/file/a/b", "/refs/file/x", "/docs", "/openapi.json"):
                self.assertEqual(g.get(path).status_code, 403, f"{role} {path}")
            for path in ("/plan/template", "/plan/undo", "/parts/save", "/parts/reuse", "/plan/reference", "/handoff", "/helper/planner/rules", "/team/share"):
                self.assertEqual(g.post(path, json={}).status_code, 403, f"{role} {path}")
            for a in ("invite", "invite_revoke", "address", "address_test", "role", "host_jobs", "remove", "solo", "ask_answer"):
                self.assertEqual(act(g, a, id="x", member="x").status_code, 403, f"{role} {a}")
            self.assertEqual(act(g, "ask", agent="planner", text="hi").status_code, 200 if role == "editor" else 403)
            self.assertEqual(g.post("/upload", json={"name": "x.exe", "data": ""}).status_code, 400 if role == "editor" else 403)
        self.assertEqual(o.get("/skills").status_code, 200)

    def test_every_route_was_thought_about(self):
        """a new route is closed for guests until someone adds it to the list on purpose"""
        g = self.join(self.share(), "V", "editor")
        opened = set()
        for r in app.app.routes:
            for m in getattr(r, "methods", None) or ():
                if m in ("GET", "POST") and not r.path.startswith(teamweb.OPEN_PATHS):
                    path = r.path.replace("{folder}/{rest:path}", "recordings/x").replace("{rest:path}", "x").replace("{aid}", "planner").replace("{gid}", "1").replace("{name}", "a" * 32)
                    if g.request(m, path, json={} if m == "POST" else None).status_code != 403:
                        opened.add(f"{m} {r.path}")
        self.assertEqual(opened, {"GET /", "GET /state", "GET /previews", "GET /team/state", "POST /team/do", "POST /upload"})

    def test_no_command_over_the_live_connection(self):
        g = self.join(self.share())
        run = AsyncMock()
        with patch.object(app, "run_agent", run), patch.object(app, "review_preview_now", run), live(g) as ws:
            self.assertEqual(ws.receive_json()["role"], "editor")
            for t in sorted(app.EDITOR_ONLY | {"kb_list", "kb_get", "dash_open", "setup_check", "library_list", "library_search", "exam_state"}):
                ws.send_json({"type": t, "agent": "planner", "text": "x", "name": "x", "verdict": "approve", "slug": "main"})
                self.assertIn("role doesn't include", until(ws, "note")["text"], t)
        run.assert_not_called()

    def test_a_guest_sees_only_the_shared_game(self):
        app.log("planner", {"role": "me", "text": "SECRET-BEFORE", "by": "Neo"})
        o = self.share()
        g = self.join(o, "V", "viewer")
        app.log("planner", {"role": "tool", "text": 'Read {"file_path": "C:/Users/neo/private.txt"}'})
        app.log("planner", {"role": "bot", "text": "hello team"})
        games = app.games_summary() + [{"slug": "other", "name": "SECRET-GAME", "active": False, "plan": "", "open": 0}]
        with patch.object(app, "games_summary", lambda: games):
            text = g.get("/state").text
        for bad in ("SECRET-BEFORE", "SECRET-GAME", "private.txt", '"usage"', '"prefs"', '"setup"', '"kb"', '"update"', '"engines"'):
            self.assertNotIn(bad, text)
        self.assertIn("hello team", text)
        app.history["planner"] = []

    def test_live_messages_are_filtered(self):
        o = self.share()
        g = self.join(o, "V", "viewer")
        with live(g) as ws, live(o) as mine:
            until(ws, "welcome"), until(mine, "welcome")

            async def go():
                for e in ({"type": "usage", "usage": 1}, {"type": "prefs", "prefs": {}}, {"type": "note", "text": "private"}, {"type": "tool", "agent": "planner", "name": "Read", "input": "C:/x"},
                          {"type": "error", "agent": "planner", "text": "C:/x failed"}, {"type": "brand_new_thing", "x": 1}, {"type": "done", "agent": "planner"}):
                    await app.emit(e)
            ws.portal.call(go)
            got = []
            while not got or got[-1]["type"] != "done":
                got.append(ws.receive_json())
            self.assertFalse({"usage", "prefs", "brand_new_thing"} & {m["type"] for m in got})
            self.assertNotIn("C:/x", json.dumps(got))
            self.assertNotIn("private", json.dumps(got))
            self.assertEqual(until(mine, "usage")["usage"], 1)

    def test_removed_during_a_visit(self):
        o = self.share()
        g = self.join(o)
        with live(g) as ws:
            until(ws, "welcome")
            self.assertEqual(act(o, "role", member=g.member, role="viewer").status_code, 200)
            self.assertEqual(until(ws, "welcome")["role"], "viewer")
            self.assertEqual(act(o, "remove", member=g.member).status_code, 200)
            with self.assertRaises(WebSocketDisconnect) as e:
                for _ in range(50):
                    ws.receive_json()
            self.assertEqual(e.exception.code, 4401)
        self.assertEqual(g.get("/state").status_code, 401)
        self.assertEqual(act(g, "ask", agent="planner", text="x").status_code, 401)

    def test_passwords_stop_working_while_shared(self):
        self.share()
        with patch.object(app, "PASSWORD", "pw"):
            c = away()
            self.assertEqual(c.post("/login", json={"password": "pw"}).status_code, 403)
            c.cookies.set("village", app.TOKEN)
            self.assertEqual(c.get("/state").status_code, 401)

    def test_the_game_cannot_change_under_people(self):
        self.share()
        self.assertIn("sharing", asyncio.run(app.switch_game("other", "Neo")))
        self.assertEqual(act(self.share_again(), "ask_cancel", id="x").status_code, 404)

    def share_again(self):
        c = local()
        _, s = app.teamweb.team.add_device(app.teamweb.team.owner()["id"], "x", 1)
        c.cookies.set(teamweb.COOKIE, s)
        return c


class Asking(TeamCase):
    def drain(self, c):
        with live(c) as ws:
            until(ws, "welcome")

    def test_the_owner_decides_and_it_runs_once(self):
        with patch.object(app, "run_agent", AsyncMock(return_value="made it")) as run, local() as c:
            o = c
            o.post("/team/share", json={"name": "Neo", "url": URL})
            g = self.join(o)
            aid = act(g, "ask", agent="modeler", text="a flag").json()
            self.assertEqual(aid["state"], "asked")
            run.assert_not_called()
            self.assertEqual(act(o, "ask_answer", id=aid["id"], ok=True).status_code, 200)
            self.assertEqual(act(o, "ask_answer", id=aid["id"], ok=True).status_code, 409)
            self.assertEqual(act(o, "ask_answer", id=aid["id"], ok=False).status_code, 409)
            self.drain(o)
            self.assertEqual(run.call_count, 1)
            self.assertIn("a flag", run.call_args.args[1])
            app.board[:] = [b for b in app.board if b["title"] != "a flag"]

    def test_allowance_runs_without_asking_until_its_used(self):
        with patch.object(app, "run_agent", AsyncMock(return_value="ok")) as run, patch.object(app, "engine_of", lambda a: "claude"), local() as o:
            o.post("/team/share", json={"name": "Neo", "url": URL})
            g = self.join(o)
            act(o, "host_jobs", member=g.member, n=2)
            states = [act(g, "ask", agent="modeler", text=f"part {i}").json()["state"] for i in range(3)]
            self.assertEqual(states, ["queued", "queued", "asked"])
            self.drain(o)
            self.assertEqual(run.call_count, 2)
            with patch.object(app, "engine_of", lambda a: "codex"):
                act(o, "host_jobs", member=g.member, n=9)
                self.assertEqual(act(g, "ask", agent="modeler", text="x").json()["state"], "asked")
            app.board[:] = [b for b in app.board if not b["title"].startswith("part ")]

    def test_a_repeated_request_id_does_nothing_twice(self):
        o = self.share()
        g, rid = self.join(o), uuid4().hex
        a = act(g, "ask", request=rid, agent="modeler", text="one").json()
        b = act(g, "ask", request=rid, agent="modeler", text="one").json()
        self.assertEqual((a["id"], b["repeat"]), (b["id"], True))
        self.assertEqual(act(g, "ask", request=rid, agent="modeler", text="two").status_code, 409)
        self.assertEqual(len(app.teamweb.team.asks()), 1)

    def test_helpers_cannot_read_keys_and_guest_jobs_stay_in_the_game(self):
        self.assertTrue(app.private_read("planner", "Read", {"file_path": str(app.ROOT / "config.json")}))
        self.assertTrue(app.private_read("planner", "Read", {"file_path": "../config.json"}))
        self.assertTrue(app.private_read("planner", "Read", {"file_path": str(app.ROOT / "team" / "team.db")}))
        self.assertTrue(app.private_read("planner", "Grep", {"path": str(app.ROOT)}))
        self.assertFalse(app.private_read("planner", "Read", {"file_path": str(app.WORKSPACE / "src" / "a.luau")}))
        outside = {"file_path": str(app.ROOT / "README.md")}
        self.assertFalse(app.private_read("planner", "Read", outside))
        with patch.object(app, "guest_jobs", {"planner"}):
            self.assertTrue(app.private_read("planner", "Read", outside))
            self.assertTrue(app.private_read("planner", "Glob", {"pattern": "/etc/*"}))


class SoloAgain(TeamCase):
    def test_everyone_else_loses_access_and_the_host_keeps_working(self):
        o = self.share()
        g = self.join(o)
        s = self.link(o, "Late")
        act(g, "ask", agent="modeler", text="waiting")
        self.assertEqual(o.get("/team/state").json()["leaving"], {"people": ["Sam"], "invites": 1, "asks": 1})
        with live(g) as ws:
            until(ws, "welcome")
            self.assertEqual(act(o, "solo").status_code, 200)
            with self.assertRaises(WebSocketDisconnect):
                for _ in range(50):
                    ws.receive_json()
        self.assertEqual(g.get("/state").status_code, 403)
        self.assertEqual(away().post("/team/accept", json={"secret": s, "name": "Late"}).status_code, 403)
        self.assertEqual(o.get("/state").status_code, 200)
        self.assertEqual(app.teamweb.team.one("SELECT state FROM asks")["state"], "stopped")
        self.assertEqual(self.share_status(o), 200)
        self.assertEqual(g.get("/state").status_code, 401)             # sharing again doesn't let old guests back in

    def share_status(self, o):
        return o.post("/team/share", json={"name": "Neo", "url": URL}).status_code

    def test_a_restart_remembers_people_and_flags_unfinished_work(self):
        t = app.teamweb.team
        self.share()
        a = t.ask(t.owner()["id"], "modeler", "x")
        t.move_ask(a["id"], ("asked",), "working")
        t.receipt(t.owner()["id"], "req-12345678", ["x"])
        t2 = team.Team(t.folder)
        self.assertTrue(t2.sharing)
        self.assertEqual(t2.get_ask(a["id"])["state"], "stopped")
        self.assertTrue(t2.receipt(t.owner()["id"], "req-12345678", ["x"])["unknown"])
        self.assertTrue(t2.backup().is_file())
        t2.close()


if __name__ == "__main__":
    unittest.main()
