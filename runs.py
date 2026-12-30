"""Friends' own computers: who may run what, one lease per job, and what comes back as a proposal.

A proposal never touches the game by itself. It is a card in Team > Reviews; only the owner adds it, and only while the files it was made
from are still the same. Every change to the game made here can be taken back as long as nobody edited those files again."""
import base64
import difflib
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from team import TeamError, clean_name, digest, new_id

LEASE = 75                # seconds without a sign of life before a job counts as lost
BEAT = 15
PAIR_SECONDS = 900
JOB_SECONDS = 25 * 60
MAX_FILES, MAX_FILE, MAX_ALL = 60, 512 * 1024, 4 * 1024 * 1024
SEND_ALL = 8 * 1024 * 1024
WRITE_ROOTS = ("src/", "tests/", "installers/", "vault/previews/", "vault/design/")      # what a proposal may ever touch, on top of the helper's own lane
READ_ROOTS = ("src", "tests", "installers", "vault/previews", "vault/design")            # what a friend's helper gets to see
READ_FILES = ("default.project.json", "vault/project.md")
TEXT = {".luau", ".lua", ".json", ".toml", ".md", ".html", ".svg", ".txt", ".csv"}
WINDOWS = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.I)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def clean_path(raw):
    """a file path from another computer -> a safe relative path, or an error that says what's wrong"""
    p = str(raw or "")
    parts = p.split("/")
    if (not p or len(p) > 200 or p.startswith("/") or "\\" in p or ":" in p or re.search(r"[\x00-\x1f<>|?*\"]", p) or
            any(x in ("", ".", "..") or x.endswith((".", " ")) or WINDOWS.match(x) for x in parts)):
        raise TeamError(f"That file name isn't allowed: {p[:80]}")
    return p


class Runs:
    def __init__(self, web):
        self.web = web

        self.known = None       # (game, fingerprint) of the files, to notice when the host's own helpers changed something

    @property
    def t(self):
        return self.web.team

    @property
    def ws(self):
        return Path(self.web.host.WORKSPACE)

    # ---------- a friend's computer ----------
    def offer(self, w, roles, slots, day, usd, pool):
        ok = [r for r in roles or [] if r in self.lanes()]
        if not ok:
            raise TeamError("Pick at least one helper.")
        secret, rid, now = secrets.token_urlsafe(32), new_id("r"), time.time()
        with self.t.tx():
            self.t.run("DELETE FROM runners WHERE member=? AND state='link'", w["member"])
            self.t.run("INSERT INTO runners(id,game,member,digest,state,roles,slots,day,usd,pool,created,expires) VALUES(?,?,?,?,'link',?,?,?,?,?,?,?)", rid, self.t.game, w["member"], digest(secret),
                       json.dumps(ok), max(1, min(4, int(slots or 1))), max(1, min(100, int(day or 10))), max(0.1, min(20.0, float(usd or 2))), int(bool(pool)), now, now + PAIR_SECONDS)
        return secret

    def lanes(self):
        """helpers that can work with files only (no Studio needed), and where each may write"""
        out = {}
        for aid, a in self.web.host.AGENTS.items():
            lane = [x for x in a["writes"] if x.startswith(WRITE_ROOTS)]
            if "vault/" in a["writes"] and aid in ("artist", "ui", "modeler", "vfx", "cinematic"):
                lane += ["vault/previews/", "vault/design/"]
            if [x for x in lane if not x.startswith("vault/")]:
                out[aid] = lane
        return out

    def link(self, secret):
        r = self.t.one("SELECT r.*, m.name member_name FROM runners r JOIN members m ON m.id=r.member WHERE r.digest=? AND r.state='link' AND r.expires>?", digest(secret), time.time())
        if not r or not self.t.sharing or r["game"] != self.t.game:
            raise TeamError("This link ran out or was already used. Make a new one in Team.", 410)
        return r

    def pair(self, secret, device, version):
        with self.t.tx():
            r, token = self.link(secret), secrets.token_urlsafe(32)
            self.t.run("UPDATE runners SET digest=?, state='on', name=?, version=?, expires=?, seen=? WHERE id=? AND state='link'", digest(token), clean_name(device, "Computer", 40), int(version or 0),
                       time.time() + 90 * 86400, time.time(), r["id"])
            self.t.note(r["member"], "runner", f"connected {clean_name(device, 'a computer', 40)} for their own helpers")
            return token

    def who(self, token):
        """runner token -> the runner. The person behind it must still be in this project as Editor or owner"""
        return self.who_digest(digest(token or ""))

    def who_digest(self, d):
        r = self.t.one("SELECT r.*, m.name member_name, m.owner FROM runners r JOIN members m ON m.id=r.member WHERE r.digest=? AND r.state='on' AND r.expires>?", d, time.time())
        if not r or not self.t.sharing or r["game"] != self.t.game:
            raise TeamError("This computer isn't connected to the project anymore.", 401)
        m = self.t.member(r["member"])
        if not m or m["role"] not in ("editor", "owner"):
            raise TeamError("You can't run helpers in this project anymore.", 401)
        r["roles"] = json.loads(r["roles"])
        return r

    def who_again(self, r):
        """the same runner, looked up fresh: it may have been paused or disconnected while it waited"""
        return self.who_digest(r["digest"])

    def runners(self):
        rows = self.t.all("SELECT r.id, r.member, r.name, r.roles, r.slots, r.day, r.usd, r.pool, r.paused, r.seen, m.name member_name FROM runners r JOIN members m ON m.id=r.member "
                          "WHERE r.game=? AND r.state='on' ORDER BY r.created", self.t.game)
        for r in rows:
            r["roles"] = json.loads(r["roles"])
            r["running"] = self.t.one("SELECT COUNT(*) n FROM jobs WHERE runner=? AND state='running'", r["id"])["n"]
            r["today"] = self.today(r["id"])
            r["online"] = time.time() - r["seen"] < 45
            r["state"] = "offline" if not r["online"] else "paused" if r["paused"] else "working" if r["running"] else "ready"
        return rows

    def today(self, rid):
        return self.t.one("SELECT COUNT(*) n FROM jobs WHERE runner=? AND started>?", rid, time.time() - 86400)["n"]

    def pick(self, asker, member, agent):
        """may this person send this job to that member's computers?"""
        mine = [r for r in self.runners() if r["member"] == member]
        if not mine:
            raise TeamError("That person hasn't connected a computer.")
        if not any(agent in r["roles"] and (r["member"] == asker or r["pool"]) for r in mine):
            raise TeamError("That computer doesn't take this helper's jobs from you.")

    # ---------- handing out work ----------
    def why_waiting(self, a):
        """the reason a queued job doesn't start, in words"""
        who = a["payer"][4:]
        rs = [r for r in self.runners() if r["member"] == who and a["agent"] in r["roles"] and (r["pool"] or a["member"] == who)]
        if not rs:
            return "No connected computer takes this helper's jobs."
        up = [r for r in rs if r["online"]]
        if not up:
            return f"{rs[0]['name']} is offline. This job is waiting."
        if all(r["paused"] for r in up):
            return f"{up[0]['member_name']} paused their computer."
        if all(r["today"] >= r["day"] for r in up):
            return f"{up[0]['name']} reached its limit of {up[0]['day']} jobs for today."
        clash = self.clash(a)
        if clash:
            return clash
        if self.running() >= self.most():
            return f"{self.most()} jobs are running, which is the project's limit."
        return "Waiting for a free place on " + up[0]["name"] + "."

    def most(self):
        return max(1, int(self.web.host.CONFIG.get("team_max_jobs", 4) or 4))

    def running(self):
        return self.t.one("SELECT COUNT(*) n FROM jobs WHERE game=? AND state='running'", self.t.game)["n"]

    def clash(self, a):
        """two jobs that said they'd change the same files take turns"""
        mine = [x for x in a["targets"].split("\n") if x]
        for o in self.t.all("SELECT a.targets, a.text, m.name FROM asks a JOIN jobs j ON j.ask=a.id AND j.state='running' JOIN members m ON m.id=a.member WHERE a.game=? AND a.id!=?", self.t.game, a["id"]) if mine else []:
            for x in o["targets"].split("\n"):
                if x and any(x == y or x.startswith(y.rstrip("/") + "/") or y.startswith(x.rstrip("/") + "/") for y in mine):
                    return f"{o['name']}'s job is changing {x}. This one starts after it."
        return ""

    def claim(self, r):
        """the next job for this computer, or None. Checked and taken in one step, so nobody else can get the same one"""
        t, now = self.t, time.time()
        with t.tx():
            t.run("UPDATE runners SET seen=? WHERE id=?", now, r["id"])
            free = r["slots"] - t.one("SELECT COUNT(*) n FROM jobs WHERE runner=? AND state='running'", r["id"])["n"]
            if r["paused"] or free < 1 or self.today(r["id"]) >= r["day"] or self.running() >= self.most():
                return None
            # whoever has the fewest jobs running goes first, then the oldest request
            for a in t.all("SELECT a.*, (SELECT COUNT(*) FROM jobs j JOIN asks b ON b.id=j.ask WHERE j.state='running' AND b.member=a.member) busy, m.name FROM asks a JOIN members m ON m.id=a.member "
                           "WHERE a.game=? AND a.state='queued' AND a.payer=? ORDER BY busy, a.created", t.game, "run:" + r["member"]):
                if a["agent"] not in r["roles"] or not (r["pool"] or a["member"] == r["member"]) or self.clash(a):
                    continue
                files = self.package()
                fence = (t.one("SELECT MAX(fence) n FROM jobs WHERE ask=?", a["id"])["n"] or 0) + 1
                jid = new_id("l")
                t.run("INSERT INTO jobs(id,game,ask,runner,payer,fence,state,deadline,base,started) VALUES(?,?,?,?,?,?,'running',?,?,?)", jid, t.game, a["id"], r["id"], r["member"], fence, now + LEASE,
                      json.dumps({p: sha(d) for p, d in files.items()}), now)
                t.move_ask(a["id"], ("queued",), "working", reason=f"On {r['name']}, {r['member_name']}'s plan")
                self.keep_base(jid, files)
                return self.spec(a, r, jid, fence, files)
        return None

    def package(self):
        """the text files a friend's helper gets: the game's code and approved design, never chats, settings, other games or saved places"""
        out, size = {}, 0
        names = [self.ws / f for f in READ_FILES]
        for root in READ_ROOTS:
            names += sorted((self.ws / root).rglob("*")) if (self.ws / root).is_dir() else []
        for p in names:
            if p.is_symlink() or not p.is_file() or p.suffix.lower() not in TEXT or p.name.startswith("."):
                continue
            rel = p.relative_to(self.ws).as_posix()
            if rel == "vault/previews/status.json" or any((self.ws / q).is_symlink() for q in Path(rel).parents):
                continue
            data = p.read_bytes()
            size += len(data)
            if len(data) > MAX_FILE or size > SEND_ALL:
                continue
            out[rel] = data
        return out

    def spec(self, a, r, jid, fence, files):
        h, g = self.web.host, self.web.host.AGENTS[a["agent"]]
        lane, targets = self.lanes()[a["agent"]], [x for x in a["targets"].split("\n") if x]
        role = (f"You are the {g['name']}, working on a Roblox game in Luau. {g['blurb']}\nThis folder is a copy of the game's text files. You have no Roblox Studio and can't run anything here: "
                "write careful code, keep it simple, and say plainly what should be checked in Studio.\n"
                f"You may only change or add files under: {', '.join(targets or lane)}. Changes anywhere else are thrown away together with the rest of the job.\n"
                "Server code decides everything that matters (money, items, stats); never trust the client. Finish with one line that starts with DONE: and says what you changed.")
        prompt = f"{a['name']} asks:\n{a['text']}" + (f"\n\n{a['extra']}" if a["extra"] else "")
        model = h.CONFIG.get("job_models", {}).get("claude", {}).get("strong" if a["agent"] in h.CONFIG.get("strong_roles", ["scripter", "security"]) else "simple", "")
        return {"lease": jid, "fence": fence, "ttl": LEASE, "seconds": JOB_SECONDS, "usd": r["usd"], "helper": g["name"], "text": a["text"], "role": role, "prompt": prompt, "model": model,
                "revision": self.revision(), "files": [{"path": p, "data": base64.b64encode(d).decode()} for p, d in files.items()]}

    # ---------- signs of life ----------
    def lease(self, r, d):
        j = self.t.one("SELECT * FROM jobs WHERE id=? AND runner=?", str(d.get("lease")), r["id"])
        if not j or j["fence"] != d.get("fence"):
            raise TeamError("That job isn't yours.", 404)
        return j

    def beat(self, r, d):
        with self.t.tx():
            j = self.lease(r, d)
            self.t.run("UPDATE runners SET seen=? WHERE id=?", time.time(), r["id"])
            a = self.t.get_ask(j["ask"])
            ok = j["state"] == "running" and a and a["state"] == "working"
            if ok:
                self.t.run("UPDATE jobs SET deadline=? WHERE id=?", time.time() + LEASE, j["id"])
            return {"ok": ok}

    def lose(self, j, why):
        """a job that went silent: free its place, keep the request, and never move it to anyone else's plan"""
        if self.t.run("UPDATE jobs SET state='lost', ended=? WHERE id=? AND state='running'", time.time(), j["id"]):
            self.t.move_ask(j["ask"], ("working",), "interrupted", reason=why)
            return True
        return False

    def sweep(self):
        n = 0
        with self.t.tx():
            for j in self.t.all("SELECT j.*, r.name FROM jobs j JOIN runners r ON r.id=j.runner WHERE j.state='running' AND j.deadline<?", time.time()):
                n += self.lose(j, f"{j['name']} went offline during this. It may have used part of its owner's plan; nobody else was charged.")
        return n

    def cut_off(self, member=None, runner=None):
        """removed people, disconnected computers: their running jobs end now and late results are refused"""
        for j in self.t.all("SELECT j.* FROM jobs j JOIN runners r ON r.id=j.runner WHERE j.state='running' AND (r.member=? OR r.id=?)", member or "", runner or ""):
            self.lose(j, "The computer was disconnected from the project.")
        self.t.run("UPDATE runners SET state='off' WHERE state!='off' AND (member=? OR id=?)", member or "", runner or "")

    # ---------- results ----------
    def folder(self, *parts):
        return self.t.folder.joinpath("changes", *parts)

    def keep_base(self, jid, files):
        """the exact versions the job started from, for comparing and combining later"""
        d = self.folder("base")
        d.mkdir(parents=True, exist_ok=True)
        for data in files.values():
            self.blob(data)

    def blob(self, data):
        f = self.folder("base", sha(data))
        if not f.is_file():
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(f)
        return f.name

    def read(self, h):
        return self.folder("base", h).read_bytes() if h else b""

    def now(self, rel):
        """the file in the game right now (None = not there)"""
        p = self.ws / rel
        for q in [p, *p.parents]:
            if q == self.ws:
                break
            if q.is_symlink():
                raise TeamError(f"{rel} is a link, so it can't be changed from here.")
        return p.read_bytes() if p.is_file() else None

    def check_files(self, agent, targets, base, files):
        """trust nothing that comes from another computer: names, places, sizes, kinds, and what it says it started from"""
        lane, out, total, seen = self.lanes().get(agent, []), [], 0, set()
        if not isinstance(files, list) or len(files) > MAX_FILES:
            raise TeamError(f"More than {MAX_FILES} files changed.")
        have = {}
        for root in READ_ROOTS:
            for p in (self.ws / root).rglob("*") if (self.ws / root).is_dir() else []:
                rel = p.relative_to(self.ws).as_posix()
                have[rel.lower()] = rel
        for f in files:
            rel = clean_path(f.get("path") if isinstance(f, dict) else "")
            if not rel.startswith(WRITE_ROOTS) or not any(rel == x or (x.endswith("/") and rel.startswith(x)) for x in lane):
                raise TeamError(f"This helper may not change {rel}.")
            if targets and not any(rel == x or rel.startswith(x.rstrip("/") + "/") for x in targets):
                raise TeamError(f"It changed {rel}, which wasn't part of this job. Ask again with that file included.")
            if Path(rel).suffix.lower() not in TEXT:
                raise TeamError(f"Only text files can come from another computer, not {rel}.")
            low = rel.lower()
            if low in seen or (low in have and have[low] != rel):
                raise TeamError(f"{rel} only differs in capital letters from {have.get(low, 'another file')}. Windows can't tell those apart.")
            seen.add(low)
            self.now(rel)          # refuses links, wherever they point
            if f.get("base") != base.get(rel):
                raise TeamError(f"{rel} doesn't match the version this job was given.")
            if f.get("data") is None:
                out.append({"path": rel, "base": base.get(rel), "new": None})
                continue
            try:
                data = base64.b64decode(f["data"], validate=True)
                data.decode("utf-8")
            except Exception:
                raise TeamError(f"{rel} isn't readable text.")
            total += len(data)
            if len(data) > MAX_FILE or total > MAX_ALL:
                raise TeamError("The changes are too big.")
            out.append({"path": rel, "base": base.get(rel), "new": self.blob(data)})
        return out

    def result(self, r, d):
        t = self.t
        j = self.lease(r, d)
        a = t.get_ask(j["ask"])
        # look at the files before taking the database: checking code can take a moment and nobody should wait for it
        files, problem = [], ""
        if d.get("ok") and j["state"] == "running" and a:
            try:
                files = self.check_files(a["agent"], [x for x in a["targets"].split("\n") if x], json.loads(j["base"]), d.get("files"))
            except TeamError as e:
                problem = str(e)
        checks = self.checks(files) if files else []
        with t.tx():
            j, a = self.lease(r, d), t.get_ask(j["ask"])
            if j["state"] == "done":
                return {"ok": True, "repeat": True}
            if j["state"] != "running" or not a or a["state"] != "working":
                raise TeamError("Too late: this job was already given up or stopped, so nothing was added.", 409)
            cost = d.get("cost") if isinstance(d.get("cost"), (int, float)) and 0 <= d["cost"] < 1000 else None
            t.run("UPDATE jobs SET state='done', ended=?, cost=? WHERE id=?", time.time(), cost, j["id"])
            short = str(d.get("summary") or "")[-1200:].split("DONE:")[-1].strip()[:600]
            if not d.get("ok"):
                t.move_ask(a["id"], ("working",), "blocked", result=short or "The helper stopped with a problem.")
            elif problem:
                t.move_ask(a["id"], ("working",), "blocked", result="Not accepted: " + problem)
                return {"ok": True, "refused": problem}
            else:
                if files:
                    self.add_change(a, files, short, checks)
                t.move_ask(a["id"], ("working",), "done", result=short or ("" if files else "Finished without changing files."))
            return {"ok": True}

    # ---------- proposals ----------
    def add_change(self, a, files, summary, checks=None):
        name, t = "change-" + a["id"][1:], self.t
        t.see_version("change", name, sha(json.dumps(files, sort_keys=True).encode()), a["agent"])
        rev = t.latest("change", name)["rev"]
        t.run("INSERT OR IGNORE INTO changes(game,name,rev,ask,member,title,summary,files,at,checks) VALUES(?,?,?,?,?,?,?,?,?,?)", t.game, name, rev, a["id"], a["member"], a["text"].splitlines()[0][:80],
              summary, json.dumps(files), time.time(), json.dumps(self.checks(files) if checks is None else checks))

    def checks(self, files):
        """does the code at least compile? Only when Luau is installed on the host, and only reading, never running it"""
        exe = shutil.which("luau-compile")
        code = [f for f in files if f["new"] and f["path"].endswith((".luau", ".lua"))]
        if not code:
            return []
        if not exe:
            return [["Code check", None, "Luau isn't installed on the host, so nobody checked if this compiles."]]
        bad = []
        with tempfile.TemporaryDirectory() as tmp:
            for i, f in enumerate(code):
                p = Path(tmp) / f"{i}.luau"
                p.write_bytes(self.read(f["new"]))
                try:
                    r = subprocess.run([exe, "--null", str(p)], capture_output=True, text=True, timeout=20)
                    if r.returncode:
                        bad.append(f["path"] + ": " + (r.stderr or r.stdout).strip().split(p.name, 1)[-1][:160])
                except Exception as e:
                    bad.append(f"{f['path']}: {type(e).__name__}")
        return [["Code compiles", not bad, "\n".join(bad)]]

    def change(self, name, rev=None):
        c = self.t.one("SELECT c.*, m.name by_name FROM changes c JOIN members m ON m.id=c.member WHERE c.game=? AND c.name=?" + (" AND c.rev=?" if rev else " ORDER BY c.rev DESC LIMIT 1"),
                       self.t.game, name, *([int(rev)] if rev else []))
        if not c:
            raise TeamError("That change isn't there anymore.", 404)
        c["files"], c["checks"] = json.loads(c["files"]), json.loads(c["checks"] or "[]")
        return c

    def conflicts(self, c):
        """files that changed in the game after this job started"""
        out = []
        for f in c["files"]:
            try:
                cur = self.now(f["path"])
            except TeamError:           # the place became a link meanwhile: nobody can add this
                out.append(f["path"])
                continue
            h = sha(cur) if cur is not None else None
            if h != f["base"] and h != f["new"]:
                out.append(f["path"])
        return out

    def cards(self):
        out = []
        for r in self.t.review_cards("change"):
            try:
                c = self.change(r["name"], r["rev"])
            except TeamError:
                continue
            clash = self.conflicts(c) if c["state"] == "open" and r["state"] != "changes" else []
            who = self.t.one("SELECT who, what FROM revisions WHERE game=? ORDER BY n DESC LIMIT 1", self.t.game) if clash else None
            out.append({**r, "title": c["title"], "by": c["by_name"], "owner_id": c["member"], "summary": c["summary"], "checks": c["checks"], "added": c["state"], "conflicts": clash, "last": who,
                        "files": [{"path": f["path"], "kind": "new" if not f["base"] else "deleted" if not f["new"] else "changed"} for f in c["files"]]})
        return out

    def compare(self, name, rev):
        """for people: the start version, the game now and the proposal, as readable differences"""
        c, out = self.change(name, rev), []

        def lines(data):
            return data.decode("utf-8", "replace").splitlines()
        for f in c["files"]:
            base, new, cur = self.read(f["base"]), self.read(f["new"]), self.now(f["path"]) or b""
            row = {"path": f["path"], "diff": "\n".join(list(difflib.unified_diff(lines(base), lines(new), "before", "proposal", lineterm="", n=3))[2:])[:60000]}
            if c["state"] == "open" and sha(cur) != (f["base"] or sha(b"")) and sha(cur) != (f["new"] or sha(b"")):
                row["since"] = "\n".join(list(difflib.unified_diff(lines(base), lines(cur), "before", "game now", lineterm="", n=3))[2:])[:60000]
            out.append(row)
        return {"files": out, "rev": c["rev"], "conflicts": self.conflicts(c) if c["state"] == "open" else []}

    # ---------- adding a proposal to the game ----------
    def in_use(self, paths):
        """is one of the host's own helpers writing in these places right now?"""
        h = self.web.host
        for aid, s in h.stats.items():
            if s["status"] == "working" and any(p.startswith(x) if x.endswith("/") else p == x for p in paths for x in h.AGENTS[aid]["writes"]):
                return h.AGENTS[aid]["name"]
        return ""

    def write_all(self, files, folder):
        """all files or none: copies of the old ones and a note on disk first, so a crash halfway is undone at the next start"""
        iid, before = new_id("w"), []
        folder.mkdir(parents=True, exist_ok=True)
        for f in files:
            cur = self.now(f["path"])
            before.append({"path": f["path"], "was": self.blob(cur) if cur is not None else None})
        self.t.run("INSERT INTO intents VALUES(?,?,?,?,'open',?)", iid, self.t.game, str(self.ws), json.dumps(before), time.time())
        try:
            for f in files:
                self.put(self.ws, f["path"], self.read(f["new"]) if f["new"] else None)
                self.web.host.note_write(f["path"], "@team")
        except BaseException:
            self.put_back(self.ws, before)
            self.t.run("UPDATE intents SET state='undone' WHERE id=?", iid)
            raise
        return iid

    @staticmethod
    def put(ws, rel, data):
        p = ws / rel
        if data is None:
            p.unlink(missing_ok=True)
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".village-")
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp, p)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def put_back(self, ws, before):
        for b in before:
            self.put(ws, b["path"], self.read(b["was"]) if b["was"] else None)

    def repair(self):
        """the app stopped while a change was being added: put every file back the way it was"""
        n = 0
        for i in self.t.all("SELECT * FROM intents WHERE state='open'"):
            self.put_back(Path(i["folder"]), json.loads(i["files"]))
            self.t.run("UPDATE intents SET state='undone' WHERE id=?", i["id"])
            n += 1
        return n

    def add(self, w, name, rev):
        """the owner adds a proposal to the game. Refused when any file changed since the job started"""
        t = self.t
        c = self.change(name, rev)
        if t.latest("change", name)["rev"] != int(rev):
            raise TeamError("A newer version is ready. Compare it first.", 409)
        if c["state"] != "open":
            raise TeamError("This version was already added.", 409)
        paths = [f["path"] for f in c["files"]]
        busy = self.in_use(paths)
        if busy:
            raise TeamError(f"The {busy} on the host is working in the same files right now. Try again when it's done.", 409)
        clash = self.conflicts(c)
        if clash:
            raise TeamError(f"{', '.join(clash[:3])} changed after this job started. Nothing was overwritten. Compare the versions first.", 409)
        t.decide(w["name"], "change", name, rev, True)
        iid = self.write_all(c["files"], self.folder("base"))
        with t.tx():
            n = self.bump(w["name"], f"added “{c['title']}” by {c['by_name']}", f"{name}:{rev}")
            t.run("UPDATE changes SET state='added' WHERE game=? AND name=? AND rev=?", t.game, name, int(rev))
            t.run("UPDATE intents SET state='done' WHERE id=?", iid)
            t.note(w["member"], "add", f"added “{c['title']}” to the game (version {n})")
        self.known = (t.game, self.fingerprint())
        return n

    def take_back(self, w, name, rev):
        """undo one added change. Files that someone edited afterwards are protected: then nothing is touched"""
        t, c = self.t, self.change(name, rev)
        if c["state"] != "added":
            raise TeamError("This change isn't in the game.", 409)
        busy = self.in_use([f["path"] for f in c["files"]])
        if busy:
            raise TeamError(f"The {busy} is working in the same files right now. Try again when it's done.", 409)
        newer = [f["path"] for f in c["files"] if (sha(d) if (d := self.now(f["path"])) is not None else None) != f["new"]]
        if newer:
            raise TeamError(f"{', '.join(newer[:3])} was changed again after this. Taking it back would lose that work, so nothing was changed.", 409)
        iid = self.write_all([{"path": f["path"], "new": f["base"]} for f in c["files"]], self.folder("base"))
        with t.tx():
            n = self.bump(w["name"], f"took back “{c['title']}”", f"{name}:{rev}")
            t.run("UPDATE changes SET state='taken back' WHERE game=? AND name=? AND rev=?", t.game, name, int(rev))
            t.run("UPDATE intents SET state='done' WHERE id=?", iid)
            t.note(w["member"], "add", f"took back “{c['title']}” (version {n})")
        self.known = (t.game, self.fingerprint())
        return n

    def combine(self, w, name, rev):
        """both changed the same file in different places: put them together as a NEW version that needs a fresh review"""
        c, t = self.change(name, rev), self.t
        if w["role"] != "owner" and c["member"] != w["member"]:
            raise TeamError("Only the person who made this change or the owner can do that.", 403)
        if c["state"] != "open" or t.latest("change", name)["rev"] != int(rev):
            raise TeamError("That isn't the newest version anymore.", 409)
        git, out = shutil.which("git"), []
        for f in c["files"]:
            cur = self.now(f["path"])
            h = sha(cur) if cur is not None else None
            if h == f["new"]:
                continue
            if h == f["base"]:
                out.append(f)
                continue
            if not git or cur is None or not f["base"] or not f["new"]:
                raise TeamError(f"{f['path']} can't be combined automatically. Ask the helper for a new version instead.", 409)
            with tempfile.TemporaryDirectory() as tmp:
                p = [Path(tmp) / n for n in ("now", "base", "new")]
                for x, data in zip(p, (cur, self.read(f["base"]), self.read(f["new"]))):
                    x.write_bytes(data)
                r = subprocess.run([git, "merge-file", "-p", *map(str, p)], capture_output=True, timeout=20)
            if r.returncode:
                raise TeamError(f"Both changed the same lines of {f['path']}. Both versions are kept: ask the helper for a new version.", 409)
            out.append({"path": f["path"], "base": self.blob(cur), "new": self.blob(r.stdout)})
        if not out:
            raise TeamError("The game already has all of this.", 409)
        a = t.get_ask(c["ask"])
        self.add_change(a, out, c["summary"] + "\n(Combined with the newer game files.)")
        t.note(w["member"], "add", f"combined “{c['title']}” with newer files")

    def prune(self):
        """old file versions nobody can use anymore (open and added changes keep theirs)"""
        d = self.folder("base")
        if not d.is_dir():
            return
        used = {h for c in self.t.all("SELECT files FROM changes") for f in json.loads(c["files"]) for h in (f["base"], f["new"]) if h}
        used |= {f["was"] for i in self.t.all("SELECT files FROM intents WHERE at>?", time.time() - 30 * 86400) for f in json.loads(i["files"]) if f["was"]}
        for p in d.iterdir():
            if p.name not in used and time.time() - p.stat().st_mtime > 2 * 86400:
                p.unlink(missing_ok=True)

    # ---------- version number of the game ----------
    def revision(self):
        r = self.t.one("SELECT MAX(n) n FROM revisions WHERE game=?", self.t.game)
        return (r and r["n"]) or 1

    def bump(self, who, what, change=""):
        n = self.revision() + 1
        self.t.run("INSERT INTO revisions VALUES(?,?,?,?,?,?)", self.t.game, n, time.time(), who, what, change)
        return n

    def fingerprint(self):
        h = hashlib.sha256()
        for root in ("src", "tests", "installers"):
            for p in sorted((self.ws / root).rglob("*")) if (self.ws / root).is_dir() else []:
                if p.is_file() and not p.is_symlink() and p.stat().st_size < 4 * MAX_FILE:
                    h.update(p.relative_to(self.ws).as_posix().encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
        return h.hexdigest()

    def notice(self, who):
        """the host's own helpers write straight into the game: count that as a new version too"""
        f = (self.t.game, self.fingerprint())
        old, self.known = self.known, f
        if old and old[0] == f[0] and old[1] != f[1]:
            self.bump(who, "changed the game's files")
            return True
        return False
