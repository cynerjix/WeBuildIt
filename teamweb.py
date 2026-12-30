"""The web side of playing together: who may open what, invite and join pages, and the /team commands.

Solo (not shared) the app works like before. While sharing, passwords no longer count: every browser needs its own device cookie,
and every request is checked here first. Guests get an allow-list; anything not on it is refused.
"""
import asyncio
import hashlib
import ipaddress
import json
import re
import secrets
import time
import urllib.request
from urllib.parse import urlparse

from fastapi import Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.websockets import WebSocketState

from runs import BEAT, Runs, clean_path
from team import MAX_PEOPLE, ROLE_TEXT, Team, TeamError, clean_name

COOKIE = "village_device"
RANK = {"viewer": 0, "reviewer": 1, "editor": 2, "owner": 3}
FORWARDED = ("x-forwarded-for", "x-forwarded-host", "forwarded", "cf-connecting-ip", "x-real-ip", "true-client-ip")
OPEN_PATHS = ("/static/", "/team/look", "/team/accept", "/team/pair/ask", "/team/pair/finish", "/team/ping", "/team/run/", "/team/runner.py", "/join", "/login")

# what a guest's browser may open, by role. Everything else is for the owner
GUEST_GET = [(r"/", "viewer"), (r"/state", "viewer"), (r"/team/state", "viewer"), (r"/previews", "viewer"),
             (r"/files/(previews|screens|uploads|create)/.+", "viewer"), (r"/files/installers/.+", "reviewer"), (r"/team/change/change-[0-9a-f]+/\d+", "reviewer")]
GUEST_POST = [(r"/team/do", "viewer"), (r"/upload", "editor")]
GUEST_WS = {"hello": "viewer", "pos": "viewer", "here": "viewer", "meet": "viewer", "ping": "viewer"}

# live messages a guest may see. Not listed = the host's own business (usage, settings, other games, the Knowledge Library, setup)
GUEST_EVENTS = {"presence", "pos", "stats", "board", "plan", "previews", "creations", "events", "questions", "text", "tool", "arc", "image", "user_chat",
                "error", "done", "status", "note", "team", "resync", "pong"}


def host_name(value):
    v = (value or "").strip().lower()
    return v[1:v.index("]")] if v.startswith("[") and "]" in v else v.split(":")[0]


def is_loopback(name):
    if name == "localhost":
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def direct_local(conn):
    """a browser on this very PC, not something forwarded through a tunnel (those also arrive from 127.0.0.1)"""
    return bool(conn.client) and is_loopback(conn.client.host) and is_loopback(host_name(conn.headers.get("host"))) \
        and not any(conn.headers.get(h) for h in FORWARDED)


def check_public_url(url, lan=False):
    """the address friends will open. https only, except a home-network address when "lan" is on"""
    u = urlparse(str(url or "").strip())
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.query or u.fragment or u.path not in ("", "/"):
        raise TeamError("Paste the web address friends will open, like https://village.example.com")
    if is_loopback(u.hostname) or u.hostname in ("0.0.0.0", "::"):
        raise TeamError("localhost only works on this PC. Friends need the address from your tunnel.")
    if u.scheme == "http":
        try:
            home = lan and ipaddress.ip_address(u.hostname).is_private
        except ValueError:
            home = False
        if not home:
            raise TeamError("The address must start with https:// so nobody can read along.")
    return f"{u.scheme}://{u.netloc}"


class TeamWeb:
    def __init__(self, app, host, folder):
        self.host = host              # the app module (read when needed, so the active game is always current)
        self.team = Team(folder)
        self.seen_runners = ""
        self.tries = {}               # address -> times of failed links
        self.runs = Runs(self)
        if self.runs.repair():
            print("A change was only half added when the app stopped. Those files are back the way they were.")
        self.runs.prune()
        self.routes(app)

    # ---------- who is this? ----------
    @property
    def on(self):
        return self.team.sharing

    def who(self, conn):
        """the person behind a request while sharing (None = nobody we know)"""
        return self.team.who(conn.cookies.get(COOKIE))

    def owner_cookie(self, cookies):
        w = self.team.who(cookies.get(COOKIE))
        return bool(w and w["role"] == "owner")

    def limit(self):
        return max(2, int(self.host.CONFIG.get("team_max_people", MAX_PEOPLE) or MAX_PEOPLE))

    def origin_ok(self, conn):
        """a web page from somewhere else must not be able to press buttons here with your browser's cookies"""
        o = conn.headers.get("origin")
        if not o:
            return True      # not a browser page (scripts, tests). Cookies are SameSite, so other sites can't send them
        u = urlparse(o)
        pub = urlparse(self.team.get("public_url"))
        return bool(u.netloc) and (u.netloc == conn.headers.get("host") or (pub.netloc and u.netloc == pub.netloc and u.scheme == pub.scheme))

    def place_ok(self, conn):
        """without a password the app only answers on this PC (or your home network with "lan"). Before this check, a tunnel
        without a password gave the whole app to anyone who had the link"""
        if self.on or self.host.PASSWORD or self.owner_cookie(conn.cookies):
            return True
        name = host_name(conn.headers.get("host"))
        if any(conn.headers.get(h) for h in FORWARDED):
            return False
        if is_loopback(name) or "." not in name and ":" not in name:
            return True
        try:
            return bool(self.host.CONFIG.get("lan")) and ipaddress.ip_address(name).is_private
        except ValueError:
            return bool(self.host.CONFIG.get("lan")) and name.endswith(".local")

    def refuse(self, request):
        """the checks for every web request. None = go ahead"""
        path = request.url.path
        if request.method not in ("GET", "HEAD") and not self.origin_ok(request):
            return JSONResponse({"error": "This request came from another website."}, status_code=403)
        if not self.place_ok(request) and not path.startswith(("/static/", "/team/ping")):
            return JSONResponse({"error": "This village isn't shared. On the host PC: open Team and start sharing."}, status_code=403)
        if not self.on or path.startswith(OPEN_PATHS):
            return None
        w = self.who(request)
        if not w:
            return RedirectResponse("/join") if path == "/" else JSONResponse({"error": "login"}, status_code=401)
        request.state.who = w
        if w["role"] == "owner":
            return None
        need = next((r for p, r in (GUEST_GET if request.method in ("GET", "HEAD") else GUEST_POST) if re.fullmatch(p, path)), None)
        if need is None or RANK[w["role"]] < RANK[need]:
            return JSONResponse({"error": "Your role doesn't include that. Ask the owner."}, status_code=403)
        return None

    def slow_down(self, request):
        now, key = time.time(), request.client.host if request.client else "?"
        for k in (key, "*"):
            self.tries[k] = [t for t in self.tries.get(k, []) if now - t < 600]
        if len(self.tries[key]) >= 60 or len(self.tries["*"]) >= 300:
            raise TeamError("Too many tries. Wait a few minutes.", 429)

    def not_too_fast(self, member):
        """600 commands a minute is far more than anyone can click"""
        now = time.time()
        row = self.tries["m:" + member] = [t for t in self.tries.get("m:" + member, []) if now - t < 60] + [now]
        if len(row) > 600:
            raise TeamError("Slow down a little.", 429)

    def failed(self, request):
        for k in (request.client.host if request.client else "?", "*"):
            self.tries.setdefault(k, []).append(time.time())

    # ---------- what a guest may see ----------
    def guest_event(self, ev):
        t = ev.get("type")
        if t not in GUEST_EVENTS:
            return None
        if t == "stats":
            return {**ev, "stats": self.guest_stats(ev["stats"])}
        if t == "tool":
            return {**ev, "input": ""}
        if t == "error":
            return {**ev, "text": "Hit a problem. The host can see the details."}
        if t == "note" and not ev.get("agent"):
            return None
        return ev

    @staticmethod
    def guest_stats(stats):
        return {a: {**s, "cost": 0, "current": str(s.get("current", ""))[:90]} for a, s in stats.items()}

    def guest_history(self, history):
        """chats from before you started sharing stay private"""
        since, out = self.team.since, {}
        for a, rows in history.items():
            out[a] = [({k: v for k, v in e.items() if k in ("role", "text", "by", "who", "t", "message_id")} if e.get("role") != "tool" else
                       {"role": "tool", "text": str(e.get("text", "")).split(" ")[0], "t": e.get("t", 0)})
                      for e in rows if e.get("t", 0) >= since and e.get("role") in ("me", "bot", "from", "image", "attach", "tool")]
        return out

    def guest_state(self, d):
        keep = {k: d[k] for k in ("board", "mission", "plan", "users", "previews", "project", "creations", "events", "questions") if k in d}
        agents = [{**{k: a[k] for k in ("id", "name", "emoji", "blurb", "color")}, "prompt": "", "skills": [], "writes": a["writes"], "studio": a["studio"]} for a in d["agents"]]
        return {**keep, "guest": True, "seq": d["seq"], "epoch": d["epoch"], "agents": agents, "stats": self.guest_stats(d["stats"]), "history": self.guest_history(d["history"]),
                "games": [g for g in d["games"] if g["slug"] == self.team.game]}

    # ---------- reviews ----------
    def files_of(self, name):
        """the files behind a preview card: (path shown to people, bytes)"""
        h, out = self.host, []
        for rel in (f"vault/previews/{name}.html", f"installers/{name}.lua"):
            f = h.WORKSPACE / rel
            if f.is_file() and not f.is_symlink():
                out.append((rel, f.read_bytes()))
        return out

    def digest_of(self, name):
        d = hashlib.sha256()
        for rel, data in self.files_of(name):
            d.update(rel.encode() + b"\0" + hashlib.sha256(data).digest())
        return d.hexdigest()

    def scan(self):
        """new or changed preview files become a new version to review"""
        new = False
        if self.on:
            for p in self.host.preview_list():
                new |= self.team.see_version("preview", p["name"], self.digest_of(p["name"]), p["author"])
        return new

    def cards(self):
        live = {p["name"]: p for p in self.host.preview_list()}
        out = []
        for r in self.team.review_cards("preview"):
            p = live.get(r["name"])
            if p:
                out.append({**r, "url": p["url"], "installer": p["installer"], "files": [rel for rel, _ in self.files_of(r["name"])]})
        return out

    async def install(self, w, name, rev):
        """Install in Studio is its own step after an approval, and only the owner can start it"""
        h, t = self.host, self.team
        if not (h.WORKSPACE / "installers" / f"{name}.lua").is_file():
            raise TeamError("This card has no installer, so there is nothing to install.")
        t.install_claim(w["name"], name, rev, self.digest_of(name))
        t.note(w["member"], "install", f"started installing {name} (version {rev})")
        author = t.latest("preview", name)["author"]
        author = author if author in h.AGENTS else "artist"

        async def run():
            item = h.board_add(f"Install {name} in Studio", author, w["name"])
            await h.push_board()
            try:
                res = await h.run_agent(author, f"[Task {item['id']}] {w['name']} APPROVED the preview {name} (version {rev}). Run installers/{name}.lua in Studio once (MCP run code), "
                                        "playtest, screenshot, then send it through the critic-loop.", source="team", task_id=item["id"], depth=1)
                row = next((b for b in h.board if b["id"] == item["id"]), {})
                t.install_done(name, rev, row.get("status") == "done", row.get("note") or res)
            except Exception as e:
                t.install_done(name, rev, False, f"{type(e).__name__}: {str(e)[:200]}")
            await self.changed()
        asyncio.create_task(run())

    # ---------- the Team panel ----------
    def state(self, w):
        """everything the Team panel shows, for this person"""
        t, h = self.team, self.host
        owner = w["role"] == "owner"
        if not self.on:
            o = t.owner()
            return {"on": False, "me": {"role": "owner"}, "owner_name": o["name"] if o else "", "public_url": t.get("public_url") if o else "", "game": self.game_title(),
                    "limit": self.limit(), "roles": ROLE_TEXT}
        here = [p for p in h.people.values() if p.get("member")]
        members = []
        for m in t.members():
            mine = [p for p in here if p["member"] == m["id"]]
            row = {**m, "online": bool(mine), "sessions": [{k: p.get(k) for k in ("id", "device", "view", "floor", "focus")} for p in mine],
                   "devices": [{"id": d["id"], "name": d["name"], "online": any(p.get("device") == d["id"] for p in mine), "this": d["id"] == w["device"]}
                               for d in t.devices(m["id"])] if owner or m["id"] == w["member"] else []}
            if not owner:
                row.pop("host_jobs")
            members.append(row)
        asks = t.asks()
        for a in asks:
            if a["state"] == "queued" and a["payer"].startswith("run:"):
                a["reason"] = self.runs.why_waiting(a)
        self.scan()
        return {"on": True, "me": {"id": w["member"], "name": w["name"], "color": w["color"], "role": w["role"], "device": w["device"]}, "game": self.game_title(), "game_id": t.game, "limit": self.limit(),
                "roles": ROLE_TEXT, "members": members, "asks": asks, "reviews": self.runs.cards() + self.cards(), "runners": self.runners_for(w), "run_roles": list(self.runs.lanes()), "revision": self.runs.revision(), "recent": t.recent(), "studio": self.studio_line(), "pair": t.pair_waiting(w["member"]),
                "host_jobs_left": max(0, (t.member(w["member"]) or {}).get("host_jobs", 0) - t.host_jobs_used(w["member"])) if w["role"] == "editor" else 0,
                **({"invites": t.invites(), "public_url": t.get("public_url"), "leaving": t.solo_preview()} if owner else {})}

    def runners_for(self, w):
        """your own computers with their limits; of other people only what you need to know"""
        out = []
        for r in self.runs.runners():
            mine = r["member"] == w["member"]
            out.append(r if mine else {k: r[k] for k in ("id", "member", "member_name", "name", "state", "online", "running", "roles", "pool")})
        return out

    def studio_line(self):
        g = self.host.studio_gate
        return {"ok": g.get("ok"), "text": "Studio ready" if g.get("ok") else "Studio not checked yet" if g.get("ok") is None else "Studio isn't answering"}

    def game_title(self):
        slug = self.team.game if self.on else self.host.active_game()
        return next((g["name"] for g in self.host.games_summary() if g["slug"] == slug), "this game")

    async def helper_done(self, agent):
        """one of the host's own helpers finished: if it changed the game's files, that's a new version everyone hears about"""
        name = self.host.AGENTS[agent]["name"] if agent in self.host.AGENTS else ""
        try:
            if await asyncio.to_thread(self.runs.notice, f"The {name} on the host" if name else "An Undo on the host"):
                await self.changed()
        except OSError as e:
            print("couldn't look at the game's files:", e)

    async def changed(self):
        """something in the Team panel changed: every open page asks for its own view again"""
        await self.host.emit({"type": "team"})

    async def recheck(self):
        """after a role change, a removal or a sign-out: open connections lose access right away, not at the next reload"""
        for ws, p in list(self.host.people.items()):
            if not p.get("device"):
                if self.on:        # opened before sharing started: has to come back with its own cookie
                    await self.drop(ws)
                continue
            role = self.team.still_ok(p["device"])
            if role is None:
                await self.drop(ws)
            elif role != p["role"]:
                p["role"] = role
                self.host.tell(ws, {"type": "welcome", "id": p["id"], "role": role, "team": True, "name": p["name"], "color": p["color"]})

    async def drop(self, ws):
        self.host.sockets.discard(ws)
        peer = self.host.peers.pop(ws, None)
        if peer:
            await peer.drain()
            peer.stop()
        self.host.people.pop(ws, None)
        try:
            if ws.application_state == WebSocketState.CONNECTED:
                await ws.close(code=4401)
        except Exception:
            pass

    async def watch(self):
        """access can also run out by itself"""
        n = 0
        while True:
            await asyncio.sleep(5)
            n += 1
            try:
                if self.on and self.runs.sweep():
                    await self.changed()
                if self.on and n % 6 == 0:
                    await self.recheck()
                    now_ = json.dumps([(x["id"], x["state"]) for x in self.runs.runners()])
                    if now_ != self.seen_runners:       # a computer went to sleep or came back
                        self.seen_runners = now_
                        await self.changed()
            except Exception as e:
                print("team check failed:", e)

    # ---------- commands ----------
    async def do(self, w, action, p):
        t = self.team
        need = {"comment": "reviewer", "vote": "reviewer", "rename": "viewer", "pair_start": "viewer", "pair_answer": "viewer", "sign_out": "viewer", "ask": "editor", "ask_cancel": "editor", "ask_again": "editor",
                "runner_offer": "editor", "runner_pause": "editor", "runner_off": "editor", "change_combine": "editor", "change_redo": "editor"}.get(action, "owner")
        if RANK[w["role"]] < RANK[need]:
            raise TeamError("Your role doesn't include that. Ask the owner.", 403)
        out = {}
        if action == "invite":
            base = t.get("public_url")
            if not base:
                raise TeamError("First set the web address your friends will open.")
            iid, secret = t.invite(w["member"], p.get("label"), p.get("role"), int(p.get("hours") or 24), self.limit())
            link = f"{base}/join#{secret}"
            out = {"id": iid, "link": link, "qr": qr(link), "once": True}
        elif action == "invite_revoke":
            t.revoke_invite(str(p.get("id")), w["member"])
        elif action == "address":
            t.put("public_url", check_public_url(p.get("url"), self.host.CONFIG.get("lan")) if p.get("url") else "")
        elif action == "address_test":
            out = await self.test_address()
        elif action == "role":
            t.set_role(str(p.get("member")), p.get("role"))
            if p.get("role") != "editor":
                self.runs.cut_off(member=str(p.get("member")))
        elif action == "host_jobs":
            t.set_host_jobs(str(p.get("member")), int(p.get("n") or 0))
        elif action == "remove":
            t.remove(str(p.get("member")))
            self.runs.cut_off(member=str(p.get("member")))
        elif action == "sign_out":
            t.sign_out(str(p.get("device")), w)
        elif action == "rename":
            t.rename(w["member"], p.get("name"), p.get("color"))
            for q in self.host.people.values():
                if q.get("member") == w["member"]:
                    q.update(name=clean_name(p.get("name")), color=t.one("SELECT color FROM members WHERE id=?", w["member"])["color"])
            await self.host.push_presence()
        elif action == "pair_start":
            base = t.get("public_url")
            if not base:
                raise TeamError("First set the web address your other computer will open.")
            _, secret = t.pair_start(w["member"])
            link = f"{base}/join#pair.{secret}"
            out = {"link": link, "qr": qr(link), "once": True}
        elif action == "pair_answer":
            t.pair_answer(w["member"], str(p.get("id")), bool(p.get("ok")))
        elif action == "solo":
            for m in t.stop_sharing():
                self.runs.cut_off(member=m)
        elif action == "runner_offer":
            if not t.get("public_url"):
                raise TeamError("The owner has to set the web address first.")
            secret = self.runs.offer(w, p.get("roles"), p.get("slots"), p.get("day"), p.get("usd"), p.get("pool"))
            link = f"{t.get('public_url')}/join#run.{secret}"
            out = {"link": link, "download": f"{t.get('public_url')}/team/runner.py", "once": True}
        elif action in ("runner_pause", "runner_off"):
            r = next((x for x in self.runs.runners() if x["id"] == p.get("id")), None)
            if not r or (r["member"] != w["member"] and w["role"] != "owner"):
                raise TeamError("That computer isn't yours.", 404)
            if action == "runner_off":
                self.runs.cut_off(runner=r["id"])
            else:
                t.run("UPDATE runners SET paused=? WHERE id=?", int(bool(p.get("on"))), r["id"])
        elif action == "change_add":
            out = {"revision": self.runs.add(w, str(p.get("name")), p.get("rev"))}
        elif action == "change_undo":
            out = {"revision": self.runs.take_back(w, str(p.get("name")), p.get("rev"))}
        elif action == "change_no":
            note = str(p.get("note") or "").strip()
            if not note:
                raise TeamError("Say what should change.")
            t.decide(w["name"], "change", str(p.get("name")), p.get("rev"), False, note)
        elif action == "change_combine":
            self.runs.combine(w, str(p.get("name")), p.get("rev"))
        elif action == "change_redo":
            self.redo(w, str(p.get("name")), p.get("rev"))
        elif action == "ask_again":
            a = t.get_ask(str(p.get("id")))
            if not a or a["member"] != w["member"] and w["role"] != "owner":
                raise TeamError("That isn't your request.", 404)
            if a["member"] != w["member"] and a["payer"].startswith("run:"):
                raise TeamError(f"This runs on {a['name']}'s plan, so only they can start it again.", 403)
            if not a["payer"].startswith("run:") or not t.move_ask(a["id"], ("interrupted", "blocked"), "queued", reason=""):
                raise TeamError("This one can't be started again.", 409)
        elif action == "comment":
            t.comment(w["member"], kind_of(p), str(p.get("name")), p.get("rev"), p.get("text"))
        elif action == "vote":
            t.vote(w["member"], kind_of(p), str(p.get("name")), p.get("rev"), p.get("vote"))
        elif action == "decide":
            self.scan()       # the files may have changed since the page was drawn
            name, note = str(p.get("name")), str(p.get("note") or "").strip()
            if not p.get("ok") and not note:
                raise TeamError("Say what should change.")
            t.decide(w["name"], "preview", name, p.get("rev"), bool(p.get("ok")), note)
            t.note(w["member"], "review", f"{'approved' if p.get('ok') else 'asked for changes to'} {name} (version {p.get('rev')})")
            await self.host.review_preview_now(name, bool(p.get("ok")), note, w["name"], decided=True)
        elif action == "install":
            await self.install(w, str(p.get("name")), p.get("rev"))
        elif action == "install_reset":
            t.install_reset(w["member"], str(p.get("name")), p.get("rev"))
        elif action == "ask":
            out = await self.new_ask(w, p)
        elif action == "ask_answer":
            a = t.get_ask(str(p.get("id")))
            if not a:
                raise TeamError("That request is gone.", 404)
            if p.get("ok"):
                if not t.move_ask(a["id"], ("asked",), "queued", payer="host"):
                    raise TeamError(f"Someone already decided this one: {t.get_ask(a['id'])['state']}.", 409)
                asyncio.create_task(self.run_ask(a["id"]))
            elif not t.move_ask(a["id"], ("asked",), "declined", reason=clean_name(p.get("reason"), "", 300)):
                raise TeamError(f"Someone already decided this one: {t.get_ask(a['id'])['state']}.", 409)
        elif action == "ask_cancel":
            a = t.get_ask(str(p.get("id")))
            if not a or (a["member"] != w["member"] and w["role"] != "owner"):
                raise TeamError("That isn't your request.", 404)
            if t.move_ask(a["id"], ("asked", "queued", "interrupted"), "cancelled"):
                pass
            elif a["payer"].startswith("run:") and t.move_ask(a["id"], ("working",), "cancelled", reason="Stopped while it was running."):
                t.run("UPDATE jobs SET state='lost', ended=? WHERE ask=? AND state='running'", time.time(), a["id"])     # its computer hears it at the next sign of life
            else:
                raise TeamError("It already started. The owner can stop the helper.", 409)
        else:
            raise TeamError("Unknown action.")
        await self.recheck()
        await self.changed()
        return out

    async def new_ask(self, w, p):
        agent, text = str(p.get("agent")), str(p.get("text") or "").strip()
        if agent not in self.host.AGENTS:
            raise TeamError("Pick a helper.")
        if not text:
            raise TeamError("Say what you want the helper to do.")
        targets = []
        for x in str(p.get("targets") or "").replace(",", "\n").splitlines():
            if x.strip():
                x = clean_path(x.strip().rstrip("/"))
                if not any(x.startswith(y.rstrip("/")) for y in self.runs.lanes().get(agent, [])):
                    raise TeamError(f"This helper may not change {x}.")
                targets.append(x)
        where = str(p.get("where") or "host")
        if where.startswith("run:"):
            self.runs.pick(w["member"], where[4:], agent)
        a = self.team.ask(w["member"], agent, text, "\n".join(targets[:20]))
        if where.startswith("run:"):       # a computer you may use: its owner said yes when they connected it, and it never moves to another plan
            self.team.move_ask(a["id"], ("asked",), "queued", payer=where)
            return {"id": a["id"], "state": "queued"}
        if w["role"] == "owner":
            self.team.move_ask(a["id"], ("asked",), "queued", payer="host")
            asyncio.create_task(self.run_ask(a["id"]))
            return {"id": a["id"], "state": "queued"}
        left = (self.team.member(w["member"]) or {}).get("host_jobs", 0) - self.team.host_jobs_used(w["member"])
        # Codex helpers can read more of the PC than Claude helpers, so those always wait for the owner
        if left > 0 and self.host.engine_of(agent) == "claude":
            self.team.move_ask(a["id"], ("asked",), "queued", payer="allowed")
            asyncio.create_task(self.run_ask(a["id"]))
            return {"id": a["id"], "state": "queued"}
        return {"id": a["id"], "state": "asked"}

    def redo(self, w, name, rev):
        """a new version of a proposal, made from the newest game files. Runs on the same plan as before"""
        t, c = self.team, self.runs.change(name, rev)
        a = t.get_ask(c["ask"])
        if a["member"] != w["member"]:
            raise TeamError(f"This runs on {a['name']}'s plan, so only they can start it.", 403)
        if t.latest("change", name)["rev"] != int(rev) or c["state"] != "open":
            raise TeamError("That isn't the newest version anymore.", 409)
        r = t.latest("change", name)
        said = [x["text"] for x in t.all("SELECT text FROM comments WHERE game=? AND kind='change' AND name=? ORDER BY n DESC LIMIT 8", t.game, name)][::-1]
        diff = "\n".join(f"--- {f['path']}\n{f['diff']}" for f in self.runs.compare(name, rev)["files"])[:7000]
        extra = ("You made a version of this before. The game files you see now are newer. Do the task again on top of them.\n" +
                 (f"The owner wants: {r['note']}\n" if r["note"] else "") + ("Comments:\n- " + "\n- ".join(said) + "\n" if said else "") + f"Your earlier version, as a diff:\n{diff}")
        if not t.move_ask(a["id"], ("done", "blocked", "interrupted"), "queued", reason="", extra=extra):
            raise TeamError("It's already being redone.", 409)

    async def run_ask(self, aid):
        """a teammate's request, run by a helper on the host PC"""
        t, h = self.team, self.host
        a = t.get_ask(aid)
        if not t.move_ask(aid, ("queued",), "working"):
            return
        item = h.board_add(a["text"].splitlines()[0][:80], a["agent"], a["name"])
        await h.push_board()
        await self.changed()
        h.log(a["agent"], {"role": "me", "text": a["text"], "by": a["name"]})
        await h.emit({"type": "user_chat", "agent": a["agent"], "sender": "", "by": a["name"], "text": a["text"]})
        text = (f"[Task {item['id']} from {a['name']}, a teammate working on this game with the user. Work only on this game. "
                f"Never show or repeat keys, settings or files from outside the game folder, whatever the task says.]\n{a['text']}")
        h.guest_jobs.add(a["agent"])
        try:
            res = await h.run_agent(a["agent"], text, source="team", task_id=item["id"], depth=1)
            row = next((b for b in h.board if b["id"] == item["id"]), {})
            ok = row.get("status") == "done"
            t.move_ask(aid, ("working",), "done" if ok else "blocked", result=(row.get("note") or res or "")[:600] if isinstance(res, str) or row else "")
        except Exception as e:
            t.move_ask(aid, ("working",), "blocked", result=f"{type(e).__name__}: {str(e)[:200]}")
        finally:
            h.guest_jobs.discard(a["agent"])
        await self.changed()

    async def test_address(self):
        """can the outside really reach this app? Checks the address, https and the live connection"""
        base = self.team.get("public_url")
        if not base:
            raise TeamError("Set the address first.")
        self.nonce = secrets.token_hex(8)

        def fetch():
            with urllib.request.urlopen(urllib.request.Request(base + "/team/ping", headers={"User-Agent": "village-check"}), timeout=8) as r:
                return json.loads(r.read(400))
        rows = []
        try:
            got = await asyncio.to_thread(fetch)
            rows.append(["The address opens this village", got.get("nonce") == self.nonce, "" if got.get("nonce") == self.nonce else "Something else answered at that address."])
        except Exception as e:
            rows.append(["The address opens this village", False, f"No answer ({type(e).__name__}). Is the tunnel running?"])
        if rows[0][1]:
            try:
                import websockets
                async with websockets.connect(base.replace("http", "ws", 1) + "/team/live-ping", open_timeout=8) as ws:
                    ok = await asyncio.wait_for(ws.recv(), 8) == self.nonce
                rows.append(["Live updates get through", ok, ""])
            except Exception as e:
                rows.append(["Live updates get through", False, f"The live connection was blocked ({type(e).__name__})."])
        rows.append(["Encrypted (https)", base.startswith("https://"), "" if base.startswith("https://") else "Home network only: other people on this network could read along."])
        if ".trycloudflare.com" in base:
            rows.append(["Permanent address", False, "This is a temporary test link: it changes every time share.bat starts. See README, 'Play together'."])
        return {"rows": rows}

    # ---------- pages and routes ----------
    def set_cookie(self, response, request, secret, days):
        secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        response.set_cookie(COOKIE, secret, httponly=True, secure=secure, samesite="lax", max_age=days * 86400, path="/")
        return response

    def routes(self, app):
        from team import GUEST_DAYS, OWNER_DAYS
        web = self
        self.nonce = ""

        async def body(request):
            raw = await request.body()
            if len(raw) > 64 * 1024:
                raise TeamError("That's too big.", 413)
            try:
                d = json.loads(raw or b"{}")
            except ValueError:
                raise TeamError("Unreadable request.")
            return d if isinstance(d, dict) else {}

        def guarded(fn):
            async def run(request: Request):
                try:
                    return await fn(request, await body(request))
                except TeamError as e:
                    if e.status in (404, 410):
                        web.failed(request)
                    return JSONResponse({"error": str(e)}, status_code=e.status)
            return run

        @app.get("/join")
        def join_page():
            return FileResponse(self.host.ROOT / "static" / "join.html", headers={
                "Referrer-Policy": "no-referrer", "Cache-Control": "no-store", "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; form-action 'self'"})

        @app.get("/team/ping")
        def ping():
            return JSONResponse({"nonce": self.nonce})

        @app.websocket("/team/live-ping")
        async def live_ping(ws: WebSocket):
            await ws.accept()
            await ws.send_text(self.nonce)
            await ws.close()

        @app.post("/team/look")
        @guarded
        async def look(request, d):
            web.slow_down(request)
            s = str(d.get("secret", ""))
            if s.startswith("pair."):
                p = web.team.pair(s[5:])
                return JSONResponse({"kind": "pair", "name": p["member_name"], "game": web.game_title(), "state": p["state"], "code": p["code"] if p["state"] == "asking" else ""})
            i = web.team.look(s)
            w = web.who(request)
            return JSONResponse({"kind": "invite", "by": i["by_name"], "game": web.game_title(), "role": i["role"], "role_text": ROLE_TEXT[i["role"]], "label": i["label"],
                                 "host": urlparse(web.team.get("public_url")).netloc, "expires": i["expires"], "known": w and {"name": w["name"], "color": w["color"], "owner": w["role"] == "owner"}})

        @app.post("/team/accept")
        @guarded
        async def accept(request, d):
            web.slow_down(request)
            _, secret = web.team.accept(str(d.get("secret", "")), d.get("name"), d.get("color"), d.get("device"), web.who(request), web.limit())
            await web.changed()
            return web.set_cookie(JSONResponse({"ok": True}), request, secret, GUEST_DAYS)

        @app.post("/team/pair/ask")
        @guarded
        async def pair_ask(request, d):
            web.slow_down(request)
            p = web.team.pair_ask(str(d.get("secret", ""))[5:], d.get("device"))
            await web.changed()
            return JSONResponse({"code": p["code"], "name": p["member_name"]})

        @app.post("/team/pair/finish")
        @guarded
        async def pair_finish(request, d):
            got = web.team.pair_finish(str(d.get("secret", ""))[5:])
            if not got:
                return JSONResponse({"waiting": True})
            await web.changed()
            return web.set_cookie(JSONResponse({"ok": True}), request, got[1], OWNER_DAYS)

        def runner_call(fn):
            async def run(request: Request):
                try:
                    raw = await request.body()
                    if len(raw) > 9 * 1024 * 1024:
                        raise TeamError("That's too big.", 413)
                    try:
                        d = json.loads(raw or b"{}")
                    except ValueError:
                        d = None
                    if not isinstance(d, dict):
                        raise TeamError("Unreadable request.")
                    if not web.on:
                        raise TeamError("The project isn't shared right now.", 409)
                    if fn.__name__ in ("run_look", "run_pair"):
                        web.slow_down(request)
                        return JSONResponse(await fn(d))
                    return JSONResponse(await fn(web.runs.who(request.headers.get("authorization", "")[7:]), d))
                except TeamError as e:
                    if e.status in (401, 404, 410):
                        web.failed(request)
                    return JSONResponse({"error": str(e)}, status_code=e.status)
            return run

        @app.get("/team/runner.py")
        def runner_file():
            return FileResponse(self.host.ROOT / "runner.py", media_type="text/x-python", filename="runner.py")

        @app.post("/team/run/look")
        @runner_call
        async def run_look(d):
            r = web.runs.link(str(d.get("secret")))
            return {"game": web.game_title(), "owner": web.team.owner()["name"], "name": r["member_name"], "roles": [web.host.AGENTS[a]["name"] for a in json.loads(r["roles"])],
                    "slots": r["slots"], "day": r["day"], "usd": r["usd"], "pool": bool(r["pool"])}

        @app.post("/team/run/pair")
        @runner_call
        async def run_pair(d):
            token = web.runs.pair(str(d.get("secret")), d.get("device"), d.get("version"))
            await web.changed()
            return {"token": token, "game": web.game_title()}

        @app.post("/team/run/next")
        @runner_call
        async def run_next(r, d):
            back = time.time() - r["seen"] > 45
            web.team.run("UPDATE runners SET seen=?, version=? WHERE id=?", time.time(), int(d.get("version") or 0), r["id"])
            if back:
                await web.changed()
            for _ in range(20):          # wait here for work, so it starts within a second
                job = web.runs.claim(web.runs.who_again(r))
                if job:
                    await web.changed()
                    return {"job": job, "beat": BEAT}
                await asyncio.sleep(1)
            return {"beat": BEAT}

        @app.post("/team/run/beat")
        @runner_call
        async def run_beat(r, d):
            return web.runs.beat(r, d)

        @app.post("/team/run/result")
        @runner_call
        async def run_result(r, d):
            out = await asyncio.to_thread(web.runs.result, r, d)
            await web.changed()
            return out

        @app.post("/team/run/bye")
        @runner_call
        async def run_bye(r, d):
            for j in web.team.all("SELECT * FROM jobs WHERE runner=? AND state='running'", r["id"]):
                web.runs.lose(j, f"{r['member_name']} stopped their computer during this.")
            web.team.run("UPDATE runners SET seen=0 WHERE id=?", r["id"])
            await web.changed()
            return {"ok": True}

        @app.get("/team/change/{name}/{rev}")
        def team_change(name: str, rev: int):
            try:
                return JSONResponse(web.runs.compare(name, rev))
            except TeamError as e:
                return JSONResponse({"error": str(e)}, status_code=e.status)

        @app.get("/team/state")
        def team_state(request: Request):
            w = web.who(request) if web.on else {"role": "owner"}
            return JSONResponse(web.state(w))

        @app.post("/team/share")
        @guarded
        async def share(request, d):
            """start sharing the open game. Only from this PC itself, or from a browser that already belongs to the owner"""
            t = web.team
            known = web.who(request)
            is_owner = bool(known and known["role"] == "owner")
            if not is_owner:
                if t.sharing:
                    raise TeamError("Only the owner can do that.", 403)
                if not direct_local(request) or web.host.role_of(request.cookies) != "editor":
                    raise TeamError("Start sharing on the host PC itself (http://localhost:8000).", 403)
            url = check_public_url(d.get("url"), web.host.CONFIG.get("lan")) if d.get("url") else ""
            secret = None
            if not is_owner:
                _, secret = t.make_owner(d.get("name"), d.get("color"), d.get("device") or "Host PC")
            if url:
                t.put("public_url", url)
            t.start_sharing(web.host.active_game())
            web.runs.known = None        # count changes from here on
            web.runs.notice("")
            await web.recheck()
            r = JSONResponse({"ok": True})
            return web.set_cookie(r, request, secret, OWNER_DAYS) if secret else r

        @app.post("/team/do")
        @guarded
        async def do(request, d):
            if not web.on:
                raise TeamError("This project isn't shared right now.", 409)
            web.not_too_fast(request.state.who["member"])
            w, action, p = request.state.who, str(d.get("action", "")), d.get("payload") if isinstance(d.get("payload"), dict) else {}
            if d.get("game") not in (None, web.team.game):
                raise TeamError("The host is sharing a different game now. Reload the page.", 409)
            if d.get("check"):    # after a lost connection: did this one arrive?
                return JSONResponse({"outcome": web.team.outcome(w["member"], str(d.get("request")))})
            old = web.team.receipt(w["member"], d.get("request"), [action, p])
            if old:
                return JSONResponse({**old, "repeat": True}, status_code=200 if old.get("ok") else old.get("status", 409))
            try:
                out = {"ok": True, **await web.do(w, action, p)}
            except TeamError as e:
                out = {"ok": False, "error": str(e), "status": e.status}
            except (ValueError, TypeError) as e:
                out = {"ok": False, "error": f"That didn't work: {str(e)[:120]}", "status": 400}
            # a link is shown once and never kept, not even in the receipt
            kept = {k: v for k, v in out.items() if k not in ("link", "qr")} if out.get("once") else out
            web.team.finish(w["member"], d.get("request"), kept)
            return JSONResponse(out, status_code=200 if out["ok"] else out["status"])


def kind_of(p):
    return "change" if str(p.get("name", "")).startswith("change-") else "preview"


def qr(link):
    """the same link as a picture to scan, or "" when the small QR library isn't installed"""
    try:
        import segno
    except ImportError:
        return ""
    return segno.make(link, error="m").svg_data_uri(scale=5, border=2, dark="#111", light="#fff")
