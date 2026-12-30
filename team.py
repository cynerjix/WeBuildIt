"""Playing together: people, devices, invites, requests and receipts. One small SQLite file on the host PC (team/team.db).

Nothing here talks to the network or to an AI. Secrets (invite links, device cookies) are only stored as SHA-256 digests.
Everything belongs to ONE shared game: a guest never gets a list of your other games.
"""
import hashlib
import json
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from uuid import uuid4

ROLES = ("viewer", "reviewer", "editor", "owner")
ROLE_TEXT = {
    "viewer": "Can watch the board, reviews and people. Can't change anything.",
    "reviewer": "Can watch, comment on reviews and vote. Can't run, install or publish anything.",
    "editor": "Can ask helpers for work, comment, vote and send changes for review. Can't install, publish, see your keys or spend your plan unless you allow it.",
    "owner": "Runs the project: people, approvals, installs and settings.",
}
MAX_PEOPLE = 4            # the owner and three guests (config "team_max_people")
INVITE_HOURS = (1, 24, 72, 168)
PAIR_SECONDS = 600
GUEST_DAYS, OWNER_DAYS = 30, 180
DAY = 86400

SCHEMA = [   # one entry per version: only ever add to the end
    """
    CREATE TABLE meta (key TEXT PRIMARY KEY, val TEXT NOT NULL);
    CREATE TABLE members (id TEXT PRIMARY KEY, name TEXT NOT NULL, color TEXT NOT NULL, owner INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
    CREATE UNIQUE INDEX one_owner ON members(owner) WHERE owner = 1;
    CREATE TABLE memberships (game TEXT NOT NULL, member TEXT NOT NULL REFERENCES members(id), role TEXT NOT NULL, host_jobs INTEGER NOT NULL DEFAULT 0,
        joined REAL NOT NULL, ended REAL, PRIMARY KEY (game, member));
    CREATE TABLE devices (id TEXT PRIMARY KEY, member TEXT NOT NULL REFERENCES members(id), name TEXT NOT NULL, digest TEXT NOT NULL UNIQUE,
        created REAL NOT NULL, expires REAL NOT NULL, seen REAL NOT NULL, revoked REAL);
    CREATE TABLE invites (id TEXT PRIMARY KEY, game TEXT NOT NULL, label TEXT NOT NULL, role TEXT NOT NULL, digest TEXT NOT NULL UNIQUE, by TEXT NOT NULL,
        created REAL NOT NULL, expires REAL NOT NULL, used REAL, used_by TEXT, revoked REAL);
    CREATE TABLE pairs (id TEXT PRIMARY KEY, member TEXT NOT NULL, digest TEXT NOT NULL UNIQUE, code TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL,
        device TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'open');
    CREATE TABLE asks (id TEXT PRIMARY KEY, game TEXT NOT NULL, member TEXT NOT NULL, agent TEXT NOT NULL, text TEXT NOT NULL, state TEXT NOT NULL,
        payer TEXT NOT NULL DEFAULT '', result TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', created REAL NOT NULL, updated REAL NOT NULL);
    CREATE TABLE receipts (game TEXT NOT NULL, member TEXT NOT NULL, request TEXT NOT NULL, body TEXT NOT NULL, outcome TEXT, at REAL NOT NULL,
        PRIMARY KEY (game, member, request));
    CREATE TABLE audit (n INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT NOT NULL, at REAL NOT NULL, member TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL);
    """,
    # reviews: every version of a card has its own votes, comments and decision
    """
    CREATE TABLE reviews (game TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL, rev INTEGER NOT NULL, digest TEXT NOT NULL, author TEXT NOT NULL, state TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '', decided_by TEXT NOT NULL DEFAULT '', decided_at REAL, created REAL NOT NULL, PRIMARY KEY (game, kind, name, rev));
    CREATE TABLE comments (n INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL, rev INTEGER NOT NULL, member TEXT NOT NULL,
        text TEXT NOT NULL, at REAL NOT NULL);
    CREATE TABLE votes (game TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL, rev INTEGER NOT NULL, member TEXT NOT NULL, vote TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY (game, kind, name, rev, member));
    CREATE TABLE installs (game TEXT NOT NULL, name TEXT NOT NULL, rev INTEGER NOT NULL, state TEXT NOT NULL, by TEXT NOT NULL, at REAL NOT NULL, result TEXT NOT NULL DEFAULT '',
        PRIMARY KEY (game, name, rev));
    """,
    # friends' own computers: jobs with a lease, proposals, and the game's version number (runs.py)
    """
    ALTER TABLE asks ADD COLUMN targets TEXT NOT NULL DEFAULT '';
    ALTER TABLE asks ADD COLUMN extra TEXT NOT NULL DEFAULT '';
    CREATE TABLE runners (id TEXT PRIMARY KEY, game TEXT NOT NULL, member TEXT NOT NULL REFERENCES members(id), name TEXT NOT NULL DEFAULT '', digest TEXT NOT NULL UNIQUE,
        state TEXT NOT NULL, roles TEXT NOT NULL, slots INTEGER NOT NULL, day INTEGER NOT NULL, usd REAL NOT NULL, pool INTEGER NOT NULL DEFAULT 0, paused INTEGER NOT NULL DEFAULT 0,
        created REAL NOT NULL, expires REAL NOT NULL, seen REAL NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE jobs (id TEXT PRIMARY KEY, game TEXT NOT NULL, ask TEXT NOT NULL, runner TEXT NOT NULL, payer TEXT NOT NULL, fence INTEGER NOT NULL, state TEXT NOT NULL,
        deadline REAL NOT NULL, base TEXT NOT NULL, started REAL NOT NULL, ended REAL, cost REAL);
    CREATE UNIQUE INDEX one_lease ON jobs(ask) WHERE state='running';
    CREATE TABLE changes (game TEXT NOT NULL, name TEXT NOT NULL, rev INTEGER NOT NULL, ask TEXT NOT NULL, member TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL,
        files TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'open', at REAL NOT NULL, checks TEXT NOT NULL DEFAULT '', PRIMARY KEY (game, name, rev));
    CREATE TABLE revisions (game TEXT NOT NULL, n INTEGER NOT NULL, at REAL NOT NULL, who TEXT NOT NULL, what TEXT NOT NULL, change TEXT NOT NULL DEFAULT '', PRIMARY KEY (game, n));
    CREATE TABLE intents (id TEXT PRIMARY KEY, game TEXT NOT NULL, folder TEXT NOT NULL, files TEXT NOT NULL, state TEXT NOT NULL, at REAL NOT NULL);
    """,
]


class TeamError(Exception):
    """a short message that is safe to show"""
    def __init__(self, text, status=400):
        super().__init__(text)
        self.status = status


def digest(secret):
    return hashlib.sha256(str(secret).encode()).hexdigest()


def clean_name(s, fallback="Guest", n=24):
    return re.sub(r"\s+", " ", re.sub(r"[<>\x00-\x1f]", "", str(s or ""))).strip()[:n] or fallback


def clean_color(c):
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c or "")) else "#64748b"


def new_id(prefix):
    return prefix + uuid4().hex[:12]


class Team:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "team.db"
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self._migrate()
        # the app stopped in the middle of these: nobody knows if they happened, so say that instead of running them again
        self.run("UPDATE receipts SET outcome=? WHERE outcome IS NULL", json.dumps({"ok": False, "unknown": True, "error": "The host restarted during this. Check the project before trying again."}))
        self.run("UPDATE asks SET state='stopped', reason='The host restarted while this was running. Check what is there before asking again.', updated=? WHERE state='working' AND payer NOT LIKE 'run:%'", time.time())
        self.run("UPDATE jobs SET deadline=? WHERE state='running'", time.time() + 75)      # friends' computers kept working: give them time to call back
        self.run("UPDATE installs SET state='unsure', result='The host restarted during this install. Look in Studio before you do anything else.' WHERE state='running'")

    def close(self):
        with self.lock:
            self.db.close()

    def _migrate(self):
        have = self.db.execute("PRAGMA user_version").fetchone()[0]
        if have > len(SCHEMA):
            raise RuntimeError("team/team.db was made by a newer version of the village. Update the app first.")
        if 0 < have < len(SCHEMA):
            self.backup(f"before-v{len(SCHEMA)}")
        for i in range(have, len(SCHEMA)):
            self.db.executescript(f"BEGIN;{SCHEMA[i]};PRAGMA user_version={i + 1};COMMIT;")

    def backup(self, label=None):
        dest = self.folder / "backups" / f"team-{label or time.strftime('%Y%m%d-%H%M%S')}.db"
        dest.parent.mkdir(exist_ok=True)
        with self.lock:
            out = sqlite3.connect(dest)
            self.db.backup(out)
            out.close()
        for old in sorted(dest.parent.glob("team-2*.db"))[:-10]:
            old.unlink()
        return dest

    # ---------- small helpers ----------
    def tx(self):
        return _Tx(self)

    def one(self, sql, *a):
        with self.lock:
            r = self.db.execute(sql, a).fetchone()
        return dict(r) if r else None

    def all(self, sql, *a):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, a).fetchall()]

    def run(self, sql, *a):
        with self.lock:
            return self.db.execute(sql, a).rowcount

    def get(self, key, default=""):
        r = self.one("SELECT val FROM meta WHERE key=?", key)
        return r["val"] if r else default

    def put(self, key, val):
        self.run("INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET val=excluded.val", key, str(val))

    def note(self, member, kind, text):
        self.run("INSERT INTO audit(game,at,member,kind,text) VALUES(?,?,?,?,?)", self.game, time.time(), member, kind, text[:300])

    @property
    def sharing(self):
        return self.get("sharing") == "1"

    @property
    def game(self):
        return self.get("game")

    @property
    def since(self):
        return float(self.get("since", "0") or 0)

    # ---------- the owner ----------
    def owner(self):
        return self.one("SELECT * FROM members WHERE owner=1")

    def make_owner(self, name, color, device="This PC"):
        """the first time you share: you become the owner and this browser becomes your first device"""
        with self.tx():
            o = self.owner()
            if not o:
                o = {"id": new_id("m"), "name": clean_name(name, "Host"), "color": clean_color(color)}
                self.run("INSERT INTO members VALUES(?,?,?,1,?)", o["id"], o["name"], o["color"], time.time())
            return self.add_device(o["id"], device, OWNER_DAYS)

    def start_sharing(self, game):
        with self.tx():
            o = self.owner()
            if not o:
                raise TeamError("Set up the owner first.")
            if self.sharing and self.game != game:
                raise TeamError("You're already sharing another game. Make that one solo first.")
            if not self.sharing:
                for k, v in (("game", game), ("sharing", "1"), ("since", time.time())):
                    self.put(k, v)
                self.run("INSERT INTO memberships(game,member,role,joined) VALUES(?,?,'owner',?) ON CONFLICT(game,member) DO UPDATE SET role='owner', ended=NULL",
                         game, o["id"], time.time())
                self.note(o["id"], "share", "started sharing")

    def solo_preview(self):
        g, now = self.game, time.time()
        return {"people": [m["name"] for m in self.members() if m["role"] != "owner"],
                "invites": self.one("SELECT COUNT(*) n FROM invites WHERE game=? AND used IS NULL AND revoked IS NULL AND expires>?", g, now)["n"],
                "asks": self.one("SELECT COUNT(*) n FROM asks WHERE game=? AND state IN ('asked','queued','working','interrupted')", g)["n"]}

    def stop_sharing(self):
        """guests lose access and open links stop working. Accepted work, history and your own devices stay"""
        now, g = time.time(), self.game
        with self.tx():
            o = self.owner()
            gone = [m["id"] for m in self.members() if m["role"] != "owner"]
            self.run("UPDATE memberships SET ended=? WHERE game=? AND role!='owner' AND ended IS NULL", now, g)
            self.run("UPDATE invites SET revoked=? WHERE game=? AND used IS NULL AND revoked IS NULL", now, g)
            self.run("UPDATE pairs SET state='closed' WHERE state IN ('open','asking')")
            for m in gone:
                self.run("UPDATE devices SET revoked=? WHERE member=? AND revoked IS NULL", now, m)
            self.run("UPDATE asks SET state='stopped', reason='Sharing ended before this ran', updated=? WHERE game=? AND state IN ('asked','queued','interrupted')", now, g)
            self.note(o["id"], "solo", "made the project solo again")
            self.put("sharing", "0")
            return gone

    # ---------- people and devices ----------
    def add_device(self, member, name, days):
        secret, now, did = secrets.token_urlsafe(32), time.time(), new_id("d")
        self.run("INSERT INTO devices VALUES(?,?,?,?,?,?,?,NULL)", did, member, clean_name(name, "Browser", 40), digest(secret), now, now + days * DAY, now)
        return did, secret

    def who(self, secret):
        """device cookie -> the person, or None. Guests only count while their game is shared and they are still in it"""
        if not secret:
            return None
        now = time.time()
        r = self.one("SELECT d.id device, d.name device_name, d.expires, d.seen, m.id member, m.name, m.color, m.owner FROM devices d JOIN members m ON m.id=d.member "
                     "WHERE d.digest=? AND d.revoked IS NULL AND d.expires>?", digest(secret), now)
        if not r:
            return None
        if r["owner"]:
            r["role"] = "owner"
        else:
            s = self.sharing and self.one("SELECT role FROM memberships WHERE game=? AND member=? AND ended IS NULL", self.game, r["member"])
            if not s:
                return None
            r["role"] = s["role"]
        if now - r["seen"] > 60:
            self.run("UPDATE devices SET seen=? WHERE id=?", now, r["device"])
        return r

    def still_ok(self, device):
        """does this device still have access, and with which role? (checked again while people stay connected)"""
        r = self.one("SELECT digest FROM devices WHERE id=? AND revoked IS NULL AND expires>?", device, time.time())
        if not r:
            return None
        m = self.one("SELECT m.id, m.owner FROM devices d JOIN members m ON m.id=d.member WHERE d.id=?", device)
        if m["owner"]:
            return "owner"
        s = self.sharing and self.one("SELECT role FROM memberships WHERE game=? AND member=? AND ended IS NULL", self.game, m["id"])
        return s["role"] if s else None

    def members(self):
        return self.all("SELECT m.id, m.name, m.color, s.role, s.host_jobs, s.joined FROM memberships s JOIN members m ON m.id=s.member "
                        "WHERE s.game=? AND s.ended IS NULL ORDER BY s.joined", self.game)

    def member(self, mid):
        return next((m for m in self.members() if m["id"] == mid), None)

    def devices(self, member=None):
        rows = self.all("SELECT id, member, name, created, seen, expires FROM devices WHERE revoked IS NULL AND expires>? ORDER BY created", time.time())
        return [r for r in rows if member in (None, r["member"])]

    def rename(self, member, name, color):
        self.run("UPDATE members SET name=?, color=? WHERE id=?", clean_name(name), clean_color(color), member)

    def set_role(self, member, role):
        if role not in ROLES[:-1]:
            raise TeamError("Pick Viewer, Reviewer or Editor.")
        with self.tx():
            m = self.member(member)
            if not m or m["role"] == "owner":
                raise TeamError("That person isn't a guest in this project.", 404)
            self.run("UPDATE memberships SET role=?, host_jobs=CASE WHEN ?='editor' THEN host_jobs ELSE 0 END WHERE game=? AND member=?", role, role, self.game, member)
            self.note(self.owner()["id"], "role", f"made {m['name']} {role}")

    def set_host_jobs(self, member, n):
        """how many jobs a day this editor may run on the OWNER's plan without asking. 0 = always ask"""
        m = self.member(member)
        if not m or m["role"] != "editor":
            raise TeamError("Only an Editor can get jobs on your plan.")
        self.run("UPDATE memberships SET host_jobs=? WHERE game=? AND member=?", max(0, min(50, int(n))), self.game, member)
        self.note(self.owner()["id"], "allow", f"{m['name']} may run {int(n)} jobs a day on the host's plan")

    def remove(self, member):
        with self.tx():
            m, now = self.member(member), time.time()
            if not m or m["role"] == "owner":
                raise TeamError("That person isn't a guest in this project.", 404)
            self.run("UPDATE memberships SET ended=? WHERE game=? AND member=?", now, self.game, member)
            self.run("UPDATE devices SET revoked=? WHERE member=? AND revoked IS NULL", now, member)
            self.run("UPDATE asks SET state='stopped', reason='They left the project before this ran', updated=? WHERE game=? AND member=? AND state IN ('asked','queued')", now, self.game, member)
            self.note(self.owner()["id"], "remove", f"removed {m['name']}")
            return m

    def sign_out(self, device, by):
        """your own device, or any device when you're the owner"""
        with self.tx():
            d = self.one("SELECT * FROM devices WHERE id=? AND revoked IS NULL", device)
            if not d or (by["role"] != "owner" and d["member"] != by["member"]):
                raise TeamError("That device isn't yours to sign out.", 404)
            self.run("UPDATE devices SET revoked=? WHERE id=?", time.time(), device)
            self.note(by["member"], "device", f"signed out {d['name']}")
            return d

    # ---------- invites ----------
    def invite(self, by, label, role, hours, limit=MAX_PEOPLE):
        if role not in ROLES[:-1]:
            raise TeamError("Pick Viewer, Reviewer or Editor.")
        if int(hours) not in INVITE_HOURS:
            raise TeamError("Pick one of the times in the list.")
        if not self.sharing:
            raise TeamError("Start sharing first.")
        now = time.time()
        with self.tx():
            waiting = self.one("SELECT COUNT(*) n FROM invites WHERE game=? AND used IS NULL AND revoked IS NULL AND expires>?", self.game, now)["n"]
            if len(self.members()) + waiting >= limit:
                raise TeamError(f"This project is set up for {limit} people. Remove someone or cancel an open invite first.")
            secret, iid = secrets.token_urlsafe(32), new_id("i")
            self.run("INSERT INTO invites VALUES(?,?,?,?,?,?,?,?,NULL,NULL,NULL)", iid, self.game, clean_name(label, "Friend"), role, digest(secret), by, now, now + int(hours) * 3600)
            self.note(by, "invite", f"invited {clean_name(label, 'Friend')} as {role}")
        return iid, secret

    def invites(self):
        out = []
        for i in self.all("SELECT i.*, m.name by_name, u.name joined_name FROM invites i JOIN members m ON m.id=i.by LEFT JOIN members u ON u.id=i.used_by "
                          "WHERE i.game=? ORDER BY i.created DESC LIMIT 20", self.game):
            i.pop("digest")
            i["state"] = "joined" if i["used"] else "revoked" if i["revoked"] else "expired" if i["expires"] < time.time() else "pending"
            out.append(i)
        return out

    def revoke_invite(self, iid, by):
        if not self.run("UPDATE invites SET revoked=? WHERE id=? AND game=? AND used IS NULL AND revoked IS NULL", time.time(), iid, self.game):
            raise TeamError("That invite is already used or cancelled.")
        self.note(by, "invite", "cancelled an invite")

    def look(self, secret):
        """what an invite is for, before anyone accepts it"""
        i = self.one("SELECT i.*, m.name by_name FROM invites i JOIN members m ON m.id=i.by WHERE i.digest=?", digest(secret))
        if not i:
            raise TeamError("This link isn't valid. Ask for a new one.", 404)
        if i["used"]:
            raise TeamError("This link was already used. Each person needs their own link.", 410)
        if i["revoked"] or not self.sharing or i["game"] != self.game:
            raise TeamError("This invite was cancelled. Ask for a new one.", 410)
        if i["expires"] < time.time():
            raise TeamError("This link ran out. Ask for a new one.", 410)
        return i

    def accept(self, secret, name, color, device, current=None, limit=MAX_PEOPLE):
        """uses the link up and gives this browser a device cookie. Two people racing for one link: one gets in"""
        with self.tx():
            i, now = self.look(secret), time.time()
            if current and current["role"] == "owner":
                raise TeamError("You own this project, so you don't need an invite. Open this link on your friend's computer.")
            if not self.run("UPDATE invites SET used=? WHERE id=? AND used IS NULL AND revoked IS NULL", now, i["id"]):
                raise TeamError("This link was already used. Each person needs their own link.", 410)
            mid = current["member"] if current else None
            if not mid:
                if len(self.members()) >= limit:
                    raise TeamError(f"This project is full ({limit} people). Nobody was removed. Ask the owner to make room.", 409)
                mid = new_id("m")
                self.run("INSERT INTO members VALUES(?,?,?,0,?)", mid, clean_name(name), clean_color(color), now)
            self.run("INSERT INTO memberships(game,member,role,joined) VALUES(?,?,?,?) ON CONFLICT(game,member) DO UPDATE SET role=excluded.role, ended=NULL",
                     i["game"], mid, i["role"], now)
            self.run("UPDATE invites SET used_by=? WHERE id=?", mid, i["id"])
            self.note(mid, "join", f"joined as {i['role']}")
            return self.add_device(mid, device, GUEST_DAYS)

    # ---------- a second computer of the same person ----------
    def pair_start(self, member):
        secret, pid, now = secrets.token_urlsafe(32), new_id("p"), time.time()
        with self.tx():
            self.run("UPDATE pairs SET state='closed' WHERE member=? AND state IN ('open','asking')", member)
            self.run("INSERT INTO pairs(id,member,digest,code,created,expires) VALUES(?,?,?,?,?,?)", pid, member, digest(secret), f"{secrets.randbelow(10000):04d}", now, now + PAIR_SECONDS)
        return pid, secret

    def pair(self, secret):
        p = self.one("SELECT p.*, m.name member_name, m.owner FROM pairs p JOIN members m ON m.id=p.member WHERE p.digest=?", digest(secret))
        if not p or p["expires"] < time.time() or p["state"] in ("closed", "done"):
            raise TeamError("This link ran out or was already used. Make a new one on your other computer.", 410)
        return p

    def pair_ask(self, secret, device):
        with self.tx():
            p = self.pair(secret)
            if p["state"] == "open":
                self.run("UPDATE pairs SET state='asking', device=? WHERE id=? AND state='open'", clean_name(device, "New computer", 40), p["id"])
            return self.pair(secret)

    def pair_answer(self, member, pid, ok):
        """pressed on the computer that is already signed in"""
        if not self.run("UPDATE pairs SET state=? WHERE id=? AND member=? AND state='asking' AND expires>?", "allowed" if ok else "closed", pid, member, time.time()):
            raise TeamError("That request is gone. Start again.")

    def pair_finish(self, secret):
        """the new computer asks: am I in yet? Returns (device id, cookie) once, None while waiting"""
        with self.tx():
            p = self.pair(secret)
            if p["state"] != "allowed":
                return None
            self.run("UPDATE pairs SET state='done' WHERE id=?", p["id"])
            self.note(p["member"], "device", f"added {p['device']}")
            return self.add_device(p["member"], p["device"], OWNER_DAYS if p["owner"] else GUEST_DAYS)

    def pair_waiting(self, member):
        return self.one("SELECT id, device, code FROM pairs WHERE member=? AND state='asking' AND expires>?", member, time.time())

    # ---------- asking the host's helpers for work ----------
    def ask(self, member, agent, text, targets=""):
        aid, now = new_id("a"), time.time()
        open_ = self.one("SELECT COUNT(*) n FROM asks WHERE game=? AND member=? AND state IN ('asked','queued','working')", self.game, member)["n"]
        if open_ >= 6:
            raise TeamError("You already have 6 open requests. Wait for one to finish.")
        self.run("INSERT INTO asks(id,game,member,agent,text,targets,state,created,updated) VALUES(?,?,?,?,?,?,'asked',?,?)", aid, self.game, member, agent, str(text).strip()[:4000], targets, now, now)
        return self.get_ask(aid)

    def get_ask(self, aid):
        return self.one("SELECT a.*, m.name, m.color FROM asks a JOIN members m ON m.id=a.member WHERE a.id=? AND a.game=?", aid, self.game)

    def asks(self, n=60):
        return self.all("SELECT a.*, m.name, m.color FROM asks a JOIN members m ON m.id=a.member WHERE a.game=? ORDER BY a.updated DESC LIMIT ?", self.game, n)

    def move_ask(self, aid, was, now_, **more):
        """was -> now, only if nobody moved it first. True when this call did it"""
        cols = "".join(f", {k}=?" for k in more if k in ("payer", "result", "reason", "extra"))
        vals = [str(v)[:12000] for k, v in more.items() if k in ("payer", "result", "reason", "extra")]
        marks = ",".join("?" * len(was))
        return bool(self.run(f"UPDATE asks SET state=?, updated=?{cols} WHERE id=? AND game=? AND state IN ({marks})", now_, time.time(), *vals, aid, self.game, *was))

    def host_jobs_used(self, member):
        return self.one("SELECT COUNT(*) n FROM asks WHERE game=? AND member=? AND payer='allowed' AND created>?", self.game, member, time.time() - DAY)["n"]

    # ---------- reviews ----------
    def see_version(self, kind, name, digest_, author):
        """the files behind a card changed -> a new version with a fresh review. Old votes and approvals stay on the old one"""
        with self.tx():
            last = self.one("SELECT * FROM reviews WHERE game=? AND kind=? AND name=? ORDER BY rev DESC LIMIT 1", self.game, kind, name)
            if last and last["digest"] == digest_:
                return False
            self.run("INSERT INTO reviews(game,kind,name,rev,digest,author,state,created) VALUES(?,?,?,?,?,?,'review',?)",
                     self.game, kind, name, (last["rev"] if last else 0) + 1, digest_, author, time.time())
            return True

    def latest(self, kind, name):
        return self.one("SELECT * FROM reviews WHERE game=? AND kind=? AND name=? ORDER BY rev DESC LIMIT 1", self.game, kind, name)

    def _version(self, kind, name, rev):
        r = self.one("SELECT * FROM reviews WHERE game=? AND kind=? AND name=? AND rev=?", self.game, kind, name, int(rev or 0))
        if not r:
            raise TeamError("That card isn't there anymore.", 404)
        return r

    def comment(self, member, kind, name, rev, text):
        self._version(kind, name, rev)          # a late comment stays with the version it was written for
        text = str(text or "").strip()[:2000]
        if not text:
            raise TeamError("Write something first.")
        self.run("INSERT INTO comments(game,kind,name,rev,member,text,at) VALUES(?,?,?,?,?,?,?)", self.game, kind, name, int(rev), member, text, time.time())

    def vote(self, member, kind, name, rev, vote):
        self._version(kind, name, rev)
        if self.latest(kind, name)["rev"] != int(rev):
            raise TeamError("A newer version is ready. Look at that one before you vote.", 409)
        if vote not in ("good", "change"):
            self.run("DELETE FROM votes WHERE game=? AND kind=? AND name=? AND rev=? AND member=?", self.game, kind, name, int(rev), member)
        else:
            self.run("INSERT INTO votes VALUES(?,?,?,?,?,?,?) ON CONFLICT(game,kind,name,rev,member) DO UPDATE SET vote=excluded.vote, at=excluded.at",
                     self.game, kind, name, int(rev), member, vote, time.time())

    def decide(self, by, kind, name, rev, ok, note=""):
        """one decision per version. If two people press at the same time, the second hears who was first"""
        with self.tx():
            self._version(kind, name, rev)
            now_ = self.latest(kind, name)
            if now_["rev"] != int(rev):
                raise TeamError("A newer version is ready. Compare it first.", 409)
            if not self.run("UPDATE reviews SET state=?, note=?, decided_by=?, decided_at=? WHERE game=? AND kind=? AND name=? AND rev=? AND state='review'",
                            "approved" if ok else "changes", str(note or "")[:500], by, time.time(), self.game, kind, name, int(rev)):
                r = self._version(kind, name, rev)
                raise TeamError(f"{r['decided_by']} already decided: {'approved' if r['state'] == 'approved' else 'changes wanted'}.", 409)

    def install_claim(self, by, name, rev, digest_):
        """an approved version is installed at most once, whatever happens to the connection"""
        with self.tx():
            r = self._version("preview", name, rev)
            if self.latest("preview", name)["rev"] != int(rev) or r["digest"] != digest_:
                raise TeamError("The files changed after the approval. Review the new version first.", 409)
            if r["state"] != "approved":
                raise TeamError("Approve this version first.", 409)
            old = self.one("SELECT * FROM installs WHERE game=? AND name=? AND rev=?", self.game, name, int(rev))
            if old and old["state"] != "failed":
                raise TeamError(f"{old['by']} already started this install ({old['state']}).", 409)
            self.run("INSERT INTO installs VALUES(?,?,?,'running',?,?,'') ON CONFLICT(game,name,rev) DO UPDATE SET state='running', by=excluded.by, at=excluded.at, result=''",
                     self.game, name, int(rev), by, time.time())

    def install_reset(self, by, name, rev):
        """after a restart nobody knows if the install went through: only the owner, after looking in Studio, may allow it again"""
        if not self.run("UPDATE installs SET state='failed' WHERE game=? AND name=? AND rev=? AND state='unsure'", self.game, name, int(rev)):
            raise TeamError("There is nothing to sort out here.", 409)
        self.note(by, "install", f"checked Studio: {name} was not installed")

    def install_done(self, name, rev, ok, result):
        self.run("UPDATE installs SET state=?, result=? WHERE game=? AND name=? AND rev=? AND state='running'", "done" if ok else "failed", str(result or "")[:400], self.game, name, int(rev))

    def review_cards(self, kind=None):
        """newest version of every card, with its votes, all comments (each says its version) and the install"""
        rows = self.all("SELECT * FROM reviews r WHERE game=? AND rev=(SELECT MAX(rev) FROM reviews x WHERE x.game=r.game AND x.kind=r.kind AND x.name=r.name) ORDER BY created DESC", self.game)
        for r in rows:
            r["comments"] = self.all("SELECT c.rev, c.text, c.at, m.name, m.color FROM comments c JOIN members m ON m.id=c.member WHERE c.game=? AND c.kind=? AND c.name=? ORDER BY c.n DESC LIMIT 60",
                                     self.game, r["kind"], r["name"])[::-1]
            r["votes"] = self.all("SELECT v.vote, v.member, m.name, m.color FROM votes v JOIN members m ON m.id=v.member WHERE v.game=? AND v.kind=? AND v.name=? AND v.rev=?",
                                  self.game, r["kind"], r["name"], r["rev"])
            r["install"] = self.one("SELECT state, by, at, result FROM installs WHERE game=? AND name=? AND rev=?", self.game, r["name"], r["rev"]) if r["kind"] == "preview" else None
            r["older"] = [x for x in self.all("SELECT rev, state, decided_by FROM reviews WHERE game=? AND kind=? AND name=? AND rev<? ORDER BY rev DESC LIMIT 8", self.game, r["kind"], r["name"], r["rev"])]
        return [r for r in rows if kind in (None, r["kind"])]

    def recent(self, n=12):
        return self.all("SELECT a.at, a.kind, a.text, m.name, m.color FROM audit a LEFT JOIN members m ON m.id=a.member WHERE a.game=? ORDER BY a.n DESC LIMIT ?", self.game, n)

    # ---------- receipts: the same request never runs twice ----------
    def receipt(self, member, request, body):
        """None = new, go ahead. A dict = this was already answered. Raises when the id was used for something else"""
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", str(request or "")):
            raise TeamError("Missing request id.")
        d = digest(json.dumps(body, sort_keys=True))
        with self.tx():
            r = self.one("SELECT * FROM receipts WHERE game=? AND member=? AND request=?", self.game, member, request)
            if r:
                if r["body"] != d:
                    raise TeamError("That request id was already used for something else.", 409)
                return json.loads(r["outcome"]) if r["outcome"] else {"ok": False, "pending": True, "error": "Still working on that one."}
            self.run("INSERT INTO receipts VALUES(?,?,?,?,NULL,?)", self.game, member, request, d, time.time())
            self.run("DELETE FROM receipts WHERE at<?", time.time() - 7 * DAY)
        return None

    def finish(self, member, request, outcome):
        self.run("UPDATE receipts SET outcome=? WHERE game=? AND member=? AND request=?", json.dumps(outcome), self.game, member, request)

    def outcome(self, member, request):
        r = self.one("SELECT outcome FROM receipts WHERE game=? AND member=? AND request=?", self.game, member, request)
        return None if not r else json.loads(r["outcome"]) if r["outcome"] else {"ok": False, "pending": True}


class _Tx:
    """with team.tx(): everything inside happens, or nothing does. Can be nested"""
    def __init__(self, t):
        self.t = t

    def __enter__(self):
        self.t.lock.acquire()
        self.outer = not self.t.db.in_transaction
        if self.outer:
            try:
                self.t.db.execute("BEGIN IMMEDIATE")
            except BaseException:
                self.t.lock.release()
                raise

    def __exit__(self, kind, *_):
        try:
            if self.outer:
                self.t.db.execute("ROLLBACK" if kind else "COMMIT")
        finally:
            self.t.lock.release()
