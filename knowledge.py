"""Shared knowledge library: one SQLite file for ALL games (knowledge/library.db next to the app).

Books hold entries. An entry has a scope:
  global      reusable mechanic / pattern / technical guidance (every game sees it)
  game        only for one game (scope_game = its slug), never shown to other games
  agent       a role's lesson (still searchable by everyone, ranked up for that role)
  preference  an explicit user like/dislike (user can edit/delete; never overrides a newer instruction)
  lesson      a verified development lesson (root cause + fix + test)
Evidence status is separate from user approval:
  status:   observed | inferred | proposed | tested_sim | verified_live | outdated | rejected
  approval: none | approved | rejected
Every change writes a revision row; deletes are soft (deleted=1) so nothing is lost.
Search uses FTS5 when the Python sqlite has it, LIKE otherwise. No AI in here at all.
"""
import hashlib
import json
import re
import shutil
import sqlite3
import threading
import time
import uuid
import zipfile
from pathlib import Path

SCHEMA_VERSION = 1
SCOPES = {"global", "game", "agent", "preference", "lesson"}
STATUSES = ["observed", "inferred", "proposed", "tested_sim", "verified_live", "outdated", "rejected"]
APPROVALS = {"none", "approved", "rejected"}
KINDS = {"note", "mechanic", "report", "lesson", "preference", "guide", "source", "rule", "brief"}
CATEGORIES = [
    ("mechanics", "Gameplay mechanics", "#e76f51"), ("core-loops", "Core loops", "#f4a261"),
    ("rng", "Rarity / RNG", "#e9c46a"), ("loot", "Loot", "#d4a017"), ("progression", "Progression", "#2a9d8f"),
    ("economy", "Economy", "#3a86ff"), ("combat", "Combat", "#d62828"), ("inventory", "Inventory", "#8d6e63"),
    ("retention", "Retention", "#9b5de5"), ("first-minute", "First-minute experience", "#f15bb5"),
    ("ui-ux", "UI / UX", "#00bbf9"), ("vfx", "VFX", "#ff7b00"), ("animation", "Animation", "#06d6a0"),
    ("sound", "Sound", "#118ab2"), ("world", "Maps / world building", "#52b788"),
    ("monetization", "Monetization", "#ffbe0b"), ("data", "Data persistence", "#577590"),
    ("architecture", "Roblox architecture", "#4361ee"), ("security", "Security / anti-exploit", "#495057"),
    ("performance", "Performance", "#6a994e"), ("mobile", "Mobile", "#bc6c25"), ("testing", "Testing", "#7209b7"),
    ("bugs", "Bugs / solutions", "#9d0208"), ("research", "Game research", "#264653"), ("rules", "Learned rules", "#0f766e"),
    ("preferences", "User preferences", "#ff006e"),
]
CATEGORY_IDS = {c[0] for c in CATEGORIES}
# what each helper usually needs (used to rank its knowledge packet)
ROLE_CATEGORIES = {
    "director": ["core-loops", "retention", "preferences", "first-minute", "bugs"],
    "planner": ["research", "core-loops", "first-minute", "retention", "preferences", "mechanics", "progression", "economy"],
    "scout": ["research", "monetization", "retention", "mechanics"],
    "librarian": [c[0] for c in CATEGORIES],
    "modeler": ["world", "performance", "mobile", "animation", "preferences"],
    "scripter": ["architecture", "mechanics", "rng", "data", "bugs", "testing", "security", "inventory", "combat", "performance"],
    "ui": ["ui-ux", "mobile", "first-minute", "preferences"],
    "artist": ["ui-ux", "world", "preferences"],
    "vfx": ["vfx", "animation", "rng", "preferences"],
    "sound": ["sound", "preferences"],
    "cinematic": ["animation", "vfx", "first-minute"],
    "critic": ["first-minute", "retention", "ui-ux", "preferences"],
    "bugtester": ["bugs", "testing", "security"],
    "playtester": ["first-minute", "retention", "testing", "preferences"],
    "security": ["security", "data", "architecture"],
    "gamepass": ["monetization", "economy", "preferences"],
    "economy": ["economy", "rng", "loot", "progression", "monetization"],
}
LIMITS = {"title": 160, "summary": 1200, "body": 20000, "tags": 20, "sources": 20, "field": 4000}
# never store secrets in shared knowledge
SECRET_RE = re.compile(r"(github_pat_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9_\-]{10,}|"
                       r"sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                       r"\.ROBLOSECURITY|password\s*[:=]\s*\S+|x-api-key\s*[:=]\s*\S+)", re.I)


class KnowledgeError(Exception):
    pass


def now():
    return time.time()


def new_id(prefix):
    return prefix + uuid.uuid4().hex[:10]


def clean(s, n):
    s = "" if s is None else str(s)
    return s.replace("\x00", "")[:n]


def check_secret(*texts):
    for t in texts:
        if t and SECRET_RE.search(str(t)):
            raise KnowledgeError("That looks like a password, token or key. Secrets never go in the shared library.")


def content_hash(title, body, scope_game=""):
    norm = re.sub(r"\s+", " ", (title + "\n" + body).lower()).strip()
    return hashlib.sha256((scope_game + "|" + norm).encode()).hexdigest()[:24]


class Library:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "library.db"
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(self.path), check_same_thread=False, timeout=15)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.fts = self._has_fts()
        self.migrate()
        self.seed_books()

    # ---------- schema ----------
    def _has_fts(self):
        try:
            self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _fts_probe USING fts5(x)")
            self.db.execute("DROP TABLE _fts_probe")
            return True
        except sqlite3.OperationalError:
            return False

    def migrate(self):
        with self.lock, self.db:
            v = self.db.execute("PRAGMA user_version").fetchone()[0]
            if v < 1:
                self.db.executescript("""
                CREATE TABLE IF NOT EXISTS books (
                  id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'category',
                  scope_game TEXT NOT NULL DEFAULT '', color TEXT NOT NULL DEFAULT '#888888', description TEXT NOT NULL DEFAULT '',
                  meta TEXT NOT NULL DEFAULT '{}', created REAL NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS entries (
                  id TEXT PRIMARY KEY, book_id TEXT NOT NULL REFERENCES books(id), kind TEXT NOT NULL DEFAULT 'note',
                  title TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '', body TEXT NOT NULL DEFAULT '',
                  category TEXT NOT NULL, scope TEXT NOT NULL DEFAULT 'global', scope_game TEXT NOT NULL DEFAULT '',
                  scope_agent TEXT NOT NULL DEFAULT '', chapter TEXT NOT NULL DEFAULT '',
                  status TEXT NOT NULL DEFAULT 'proposed', approval TEXT NOT NULL DEFAULT 'none', confidence REAL NOT NULL DEFAULT 0.5,
                  tags TEXT NOT NULL DEFAULT '[]', sources TEXT NOT NULL DEFAULT '[]', fields TEXT NOT NULL DEFAULT '{}',
                  source_game TEXT NOT NULL DEFAULT '', created_by TEXT NOT NULL, updated_by TEXT NOT NULL,
                  created REAL NOT NULL, updated REAL NOT NULL, rev INTEGER NOT NULL DEFAULT 1, hash TEXT NOT NULL,
                  deleted INTEGER NOT NULL DEFAULT 0);
                CREATE INDEX IF NOT EXISTS ix_entries_book ON entries(book_id);
                CREATE INDEX IF NOT EXISTS ix_entries_scope ON entries(scope, scope_game);
                CREATE INDEX IF NOT EXISTS ix_entries_hash ON entries(hash);
                CREATE TABLE IF NOT EXISTS revisions (
                  entry_id TEXT NOT NULL, rev INTEGER NOT NULL, data TEXT NOT NULL, by TEXT NOT NULL, at REAL NOT NULL,
                  note TEXT NOT NULL DEFAULT '', PRIMARY KEY (entry_id, rev));
                CREATE TABLE IF NOT EXISTS links (
                  a TEXT NOT NULL, b TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'related', by TEXT NOT NULL, at REAL NOT NULL,
                  PRIMARY KEY (a, b, kind));
                CREATE TABLE IF NOT EXISTS usage (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, entry_id TEXT NOT NULL, game TEXT NOT NULL DEFAULT '',
                  agent TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL, task TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
                  at REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS ix_usage_entry ON usage(entry_id);
                CREATE TABLE IF NOT EXISTS favorites (entry_id TEXT PRIMARY KEY, at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS imports (hash TEXT PRIMARY KEY, path TEXT NOT NULL, entry_id TEXT NOT NULL, at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS activity (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT NOT NULL, kind TEXT NOT NULL, ref TEXT NOT NULL DEFAULT '',
                  text TEXT NOT NULL DEFAULT '', at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS sources (
                  url TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT '', fetched REAL NOT NULL, hash TEXT NOT NULL DEFAULT '',
                  data TEXT NOT NULL DEFAULT '{}');
                """)
                if self.fts:
                    self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5(id UNINDEXED, title, summary, body, tags)")
                self.db.execute("PRAGMA user_version=1")
            # future migrations: if v < 2: ...; PRAGMA user_version=2

    def seed_books(self):
        with self.lock, self.db:
            t = now()
            for cid, title, color in CATEGORIES:
                self.db.execute("INSERT OR IGNORE INTO books(id,title,category,kind,color,created,updated) VALUES(?,?,?,?,?,?,?)",
                                ("cat-" + cid, title, cid, "category", color, t, t))

    # ---------- helpers ----------
    def _entry_dict(self, row, full=True):
        if not row:
            return None
        d = dict(row)
        for k in ("tags", "sources", "fields"):
            d[k] = json.loads(d[k] or ("{}" if k == "fields" else "[]"))
        if not full:
            d.pop("body", None)
            d.pop("fields", None)
        return d

    def _index(self, e):
        if not self.fts:
            return
        self.db.execute("DELETE FROM entries_fts WHERE id=?", (e["id"],))
        if not e["deleted"]:
            self.db.execute("INSERT INTO entries_fts(id,title,summary,body,tags) VALUES(?,?,?,?,?)",
                            (e["id"], e["title"], e["summary"], e["body"], " ".join(json.loads(e["tags"]) if isinstance(e["tags"], str) else e["tags"])))

    def _activity(self, agent, kind, ref="", text=""):
        self.db.execute("INSERT INTO activity(agent,kind,ref,text,at) VALUES(?,?,?,?,?)", (agent, kind, ref, text[:200], now()))

    # ---------- books ----------
    def books(self, game=""):
        """category books + research books (+ this game's own book)"""
        with self.lock:
            rows = self.db.execute("""SELECT b.*, (SELECT COUNT(*) FROM entries e WHERE e.book_id=b.id AND e.deleted=0
                AND (e.scope!='game' OR e.scope_game=?)) AS n FROM books b
                WHERE b.kind!='game' OR b.scope_game=? OR b.scope_game='' ORDER BY b.kind, b.title""", (game, game)).fetchall()
            return [dict(r, meta=json.loads(r["meta"])) for r in rows]

    def rules(self):
        """learned rules (self-improvement loop) that are in force: not deleted, not rejected/outdated, with usage"""
        with self.lock:
            rows = self.db.execute("""SELECT * FROM entries WHERE kind='rule' AND deleted=0 AND approval!='rejected'
                AND status NOT IN ('outdated','rejected') ORDER BY created""").fetchall()
            out = []
            for r in rows:
                d = self._entry_dict(r)
                d["usage"] = [dict(u) for u in self.db.execute(
                    "SELECT kind, agent, note, at FROM usage WHERE entry_id=? AND kind IN ('failed','applied') ORDER BY at DESC LIMIT 10", (r["id"],))]
                out.append(d)
            return out

    def graph(self, game="", limit=1500):
        """stars + constellation lines for the Library star map. Same visibility as search (no other game's
        game-scoped entries). Newest/most used first when there are more than `limit`."""
        with self.lock:
            rows = self.db.execute("""SELECT e.id, e.book_id, e.title, e.category, e.status, e.kind, e.scope, e.updated,
                (SELECT COUNT(*) FROM usage u WHERE u.entry_id=e.id) AS uses FROM entries e
                WHERE e.deleted=0 AND (e.scope!='game' OR e.scope_game=?) ORDER BY uses DESC, e.updated DESC LIMIT ?""",
                (game, int(limit))).fetchall()
            nodes = [dict(r) for r in rows]
            ids = {n["id"] for n in nodes}
            links = [dict(r) for r in self.db.execute("SELECT a, b, kind FROM links").fetchall() if r["a"] in ids and r["b"] in ids]
            return {"nodes": nodes, "links": links}

    def game_book(self, key, title, game_scope="", meta=None):
        """research book for a studied game (key: e.g. roblox universe id or slug). game_scope='' = visible to all games"""
        bid = "game-" + re.sub(r"[^a-z0-9-]", "-", key.lower())[:60]
        with self.lock, self.db:
            t = now()
            row = self.db.execute("SELECT * FROM books WHERE id=?", (bid,)).fetchone()
            if row:
                m = json.loads(row["meta"])
                m.update(meta or {})
                self.db.execute("UPDATE books SET title=?, meta=?, updated=? WHERE id=?", (clean(title, 160), json.dumps(m), t, bid))
            else:
                self.db.execute("INSERT INTO books(id,title,category,kind,scope_game,color,meta,created,updated) VALUES(?,?,?,?,?,?,?,?,?)",
                                (bid, clean(title, 160), "research", "research", game_scope, "#264653", json.dumps(meta or {}), t, t))
        return bid

    def project_book(self, game_slug, game_name):
        """the game you're building gets its own (game-scoped) book"""
        bid = "proj-" + re.sub(r"[^a-z0-9-]", "-", game_slug.lower())[:60]
        with self.lock, self.db:
            t = now()
            self.db.execute("INSERT OR IGNORE INTO books(id,title,category,kind,scope_game,color,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                            (bid, clean(game_name, 160) + " (this game)", "research", "game", game_slug, "#6d597a", t, t))
        return bid

    # ---------- entries ----------
    def add(self, data, actor, game=""):
        """create an entry (or return the existing one if it's an exact duplicate). returns (entry, created)"""
        title = clean(data.get("title"), LIMITS["title"]).strip()
        if not title:
            raise KnowledgeError("title is required")
        summary = clean(data.get("summary"), LIMITS["summary"])
        body = clean(data.get("body"), LIMITS["body"])
        check_secret(title, summary, body, json.dumps(data.get("fields", {}))[:LIMITS["field"] * 4])
        category = data.get("category") or "mechanics"
        if category not in CATEGORY_IDS:
            raise KnowledgeError(f"unknown category '{category}'. Use one of: {', '.join(sorted(CATEGORY_IDS))}")
        scope = data.get("scope") or "global"
        if scope not in SCOPES:
            raise KnowledgeError(f"scope must be one of {sorted(SCOPES)}")
        scope_game = game if scope == "game" else ""
        if scope == "game" and not scope_game:
            raise KnowledgeError("game-scoped knowledge needs an active game")
        status = data.get("status") or "proposed"
        if status not in STATUSES:
            raise KnowledgeError(f"status must be one of {STATUSES}")
        kind = data.get("kind") or ("preference" if scope == "preference" else "lesson" if scope == "lesson" else "note")
        if kind not in KINDS:
            raise KnowledgeError(f"kind must be one of {sorted(KINDS)}")
        if scope == "preference":
            category = "preferences"
        book_id = data.get("book_id") or ("cat-" + category)
        tags = [clean(t, 40) for t in (data.get("tags") or [])][:LIMITS["tags"]]
        sources = []
        for s in (data.get("sources") or [])[:LIMITS["sources"]]:
            if isinstance(s, str):
                s = {"ref": s}
            sources.append({k: clean(v, 600) for k, v in s.items() if k in ("ref", "url", "title", "note", "at", "grade")})
        fields = {clean(k, 60): clean(v, LIMITS["field"]) if not isinstance(v, (list, dict)) else v
                  for k, v in (data.get("fields") or {}).items()}
        h = content_hash(title, body or summary, scope_game)
        with self.lock, self.db:
            if not self.db.execute("SELECT 1 FROM books WHERE id=?", (book_id,)).fetchone():
                raise KnowledgeError(f"no book '{book_id}'")
            dup = self.db.execute("SELECT * FROM entries WHERE hash=? AND deleted=0", (h,)).fetchone()
            if dup:
                return self._entry_dict(dup), False
            eid = new_id("K")
            t = now()
            row = dict(id=eid, book_id=book_id, kind=kind, title=title, summary=summary, body=body, category=category,
                       scope=scope, scope_game=scope_game, scope_agent=clean(data.get("scope_agent") or (actor if scope == "agent" else ""), 40),
                       chapter=clean(data.get("chapter"), 80), status=status,
                       approval=data.get("approval") if data.get("approval") in APPROVALS else "none",
                       confidence=max(0.0, min(1.0, float(data.get("confidence", 0.5) or 0.5))),
                       tags=json.dumps(tags), sources=json.dumps(sources), fields=json.dumps(fields),
                       source_game=clean(data.get("source_game"), 160), created_by=actor, updated_by=actor,
                       created=t, updated=t, rev=1, hash=h, deleted=0)
            self.db.execute(f"INSERT INTO entries({','.join(row)}) VALUES({','.join('?' * len(row))})", list(row.values()))
            self.db.execute("INSERT INTO revisions(entry_id,rev,data,by,at,note) VALUES(?,?,?,?,?,?)",
                            (eid, 1, json.dumps(row), actor, t, "created"))
            self.db.execute("UPDATE books SET updated=? WHERE id=?", (t, book_id))
            self._index(row)
            self._activity(actor, "add", eid, title)
            return self._entry_dict(self.db.execute("SELECT * FROM entries WHERE id=?", (eid,)).fetchone()), True

    def get(self, eid, game=""):
        with self.lock:
            row = self.db.execute("SELECT * FROM entries WHERE id=? AND deleted=0", (eid,)).fetchone()
            if not row or (row["scope"] == "game" and row["scope_game"] != game):
                return None
            e = self._entry_dict(row)
            e["links"] = [dict(r) for r in self.db.execute(
                "SELECT l.kind, CASE WHEN l.a=? THEN l.b ELSE l.a END AS other, e.title FROM links l "
                "JOIN entries e ON e.id = CASE WHEN l.a=? THEN l.b ELSE l.a END WHERE (l.a=? OR l.b=?) AND e.deleted=0 "
                "AND (e.scope!='game' OR e.scope_game=?)", (eid, eid, eid, eid, game)).fetchall()]
            e["revisions"] = [dict(r) for r in self.db.execute(
                "SELECT rev, by, at, note FROM revisions WHERE entry_id=? ORDER BY rev DESC LIMIT 30", (eid,)).fetchall()]
            e["usage"] = [dict(r) for r in self.db.execute(
                "SELECT game, agent, kind, task, note, at FROM usage WHERE entry_id=? ORDER BY at DESC LIMIT 30", (eid,)).fetchall()]
            e["favorite"] = bool(self.db.execute("SELECT 1 FROM favorites WHERE entry_id=?", (eid,)).fetchone())
            return e

    def update(self, eid, changes, actor, game="", expected_rev=None, note=""):
        with self.lock, self.db:
            row = self.db.execute("SELECT * FROM entries WHERE id=? AND deleted=0", (eid,)).fetchone()
            if not row or (row["scope"] == "game" and row["scope_game"] != game):
                raise KnowledgeError("no such entry")
            if expected_rev is not None and int(expected_rev) != row["rev"]:
                raise KnowledgeError(f"entry changed since you read it (now rev {row['rev']}). Read it again and retry.")
            cur = dict(row)
            allowed = {"title", "summary", "body", "category", "chapter", "status", "approval", "confidence", "tags",
                       "sources", "fields", "kind", "book_id"}
            for k, v in changes.items():
                if k not in allowed:
                    continue
                if k == "status" and v not in STATUSES:
                    raise KnowledgeError(f"status must be one of {STATUSES}")
                if k == "approval" and v not in APPROVALS:
                    raise KnowledgeError("approval must be none|approved|rejected")
                if k == "category" and v not in CATEGORY_IDS:
                    raise KnowledgeError("unknown category")
                if k == "kind" and v not in KINDS:
                    raise KnowledgeError("unknown kind")
                if k in ("tags", "sources", "fields"):
                    if k == "sources":   # new sources add to old ones, contradicting evidence is kept
                        old = json.loads(cur["sources"])
                        v = old + [s if isinstance(s, dict) else {"ref": s} for s in (v or []) if s not in old]
                    cur[k] = json.dumps(v)[:LIMITS["body"]]
                elif k == "confidence":
                    cur[k] = max(0.0, min(1.0, float(v)))
                else:
                    cur[k] = clean(v, LIMITS.get(k, 200))
            check_secret(cur["title"], cur["summary"], cur["body"], cur["fields"])
            cur["rev"] += 1
            cur["updated"], cur["updated_by"] = now(), actor
            cur["hash"] = content_hash(cur["title"], cur["body"] or cur["summary"], cur["scope_game"])
            sets = ",".join(f"{k}=?" for k in cur if k != "id")
            self.db.execute(f"UPDATE entries SET {sets} WHERE id=?", [v for k, v in cur.items() if k != "id"] + [eid])
            self.db.execute("INSERT INTO revisions(entry_id,rev,data,by,at,note) VALUES(?,?,?,?,?,?)",
                            (eid, cur["rev"], json.dumps(cur), actor, cur["updated"], clean(note, 300)))
            self._index(cur)
            self._activity(actor, "update", eid, cur["title"])
            return self._entry_dict(self.db.execute("SELECT * FROM entries WHERE id=?", (eid,)).fetchone())

    def delete(self, eid, actor, game=""):
        with self.lock, self.db:
            row = self.db.execute("SELECT * FROM entries WHERE id=? AND deleted=0", (eid,)).fetchone()
            if not row or (row["scope"] == "game" and row["scope_game"] != game):
                raise KnowledgeError("no such entry")
            cur = dict(row, deleted=1, rev=row["rev"] + 1, updated=now(), updated_by=actor)
            self.db.execute("UPDATE entries SET deleted=1, rev=?, updated=?, updated_by=? WHERE id=?",
                            (cur["rev"], cur["updated"], actor, eid))
            self.db.execute("INSERT INTO revisions(entry_id,rev,data,by,at,note) VALUES(?,?,?,?,?,?)",
                            (eid, cur["rev"], json.dumps(cur), actor, cur["updated"], "removed"))
            self._index(cur)
            self._activity(actor, "remove", eid, row["title"])

    def restore_revision(self, eid, rev, actor, game=""):
        with self.lock:
            row = self.db.execute("SELECT data FROM revisions WHERE entry_id=? AND rev=?", (eid, int(rev))).fetchone()
            if not row:
                raise KnowledgeError("no such revision")
            old = json.loads(row["data"])
            if old.get("scope") == "game" and old.get("scope_game") != game:
                raise KnowledgeError("no such entry")
            with self.db:
                self.db.execute("UPDATE entries SET deleted=0 WHERE id=?", (eid,))
            return self.update(eid, {k: (json.loads(old[k]) if k in ("tags", "sources", "fields") else old[k])
                                     for k in ("title", "summary", "body", "category", "chapter", "status", "approval",
                                               "confidence", "tags", "sources", "fields", "kind")},
                               actor, game, note=f"restored rev {rev}")

    def link(self, a, b, actor, kind="related", game=""):
        if a == b:
            raise KnowledgeError("can't link an entry to itself")
        if not self.get(a, game) or not self.get(b, game):
            raise KnowledgeError("both entries must exist")
        with self.lock, self.db:
            x, y = sorted([a, b]) if kind == "related" else (a, b)
            self.db.execute("INSERT OR IGNORE INTO links(a,b,kind,by,at) VALUES(?,?,?,?,?)", (x, y, clean(kind, 30), actor, now()))
            self._activity(actor, "link", a, b)

    def favorite(self, eid, on=True):
        with self.lock, self.db:
            if on:
                self.db.execute("INSERT OR IGNORE INTO favorites(entry_id,at) VALUES(?,?)", (eid, now()))
            else:
                self.db.execute("DELETE FROM favorites WHERE entry_id=?", (eid,))

    def record_use(self, eid, kind, game="", agent="", task="", note=""):
        if kind not in ("retrieved", "read", "applied", "failed", "failed_after", "verified", "requested"):
            raise KnowledgeError("bad usage kind")
        with self.lock, self.db:
            self.db.execute("INSERT INTO usage(entry_id,game,agent,kind,task,note,at) VALUES(?,?,?,?,?,?,?)",
                            (eid, game, agent, kind, clean(task, 80), clean(note, 300), now()))
            if kind in ("read", "applied", "failed", "verified"):
                self._activity(agent or "user", kind, eid, "")

    # ---------- search ----------
    def _visible(self, game):
        return "(e.scope!='game' OR e.scope_game=?)", [game]

    def search(self, query="", game="", category=None, scope=None, status=None, agent=None, book_id=None,
               favorites=False, limit=20, offset=0):
        """returns light rows (no body). Other games' game-scoped entries are never returned."""
        limit = max(1, min(int(limit), 100))
        where, args = [ "e.deleted=0" ], []
        vis, va = self._visible(game)
        where.append(vis); args += va
        for col, val in (("e.category", category), ("e.scope", scope), ("e.status", status), ("e.book_id", book_id)):
            if val:
                where.append(f"{col}=?"); args.append(val)
        if agent:
            where.append("(e.scope_agent='' OR e.scope_agent=?)"); args.append(agent)
        if favorites:
            where.append("e.id IN (SELECT entry_id FROM favorites)")
        q = (query or "").strip()
        with self.lock:
            if q and self.fts:
                terms = [re.sub(r'["*^():]', " ", w).strip() for w in q.split()]
                terms = [w for w in terms if w][:12]
                match = " OR ".join(f'"{w}"*' for w in terms) if terms else '""'
                sql = (f"SELECT e.*, bm25(entries_fts, 0, 5.0, 2.0, 1.0, 3.0) AS score FROM entries_fts f JOIN entries e ON e.id=f.id "
                       f"WHERE entries_fts MATCH ? AND {' AND '.join(where)} ORDER BY score LIMIT ? OFFSET ?")
                rows = self.db.execute(sql, [match] + args + [limit, offset]).fetchall()
            elif q:
                like = [f"%{w}%" for w in q.split()[:8]]
                cond = " OR ".join("(e.title LIKE ? OR e.summary LIKE ? OR e.body LIKE ? OR e.tags LIKE ?)" for _ in like)
                sql = f"SELECT e.*, 0 AS score FROM entries e WHERE ({cond}) AND {' AND '.join(where)} ORDER BY e.updated DESC LIMIT ? OFFSET ?"
                rows = self.db.execute(sql, [x for w in like for x in (w, w, w, w)] + args + [limit, offset]).fetchall()
            else:
                sql = f"SELECT e.*, 0 AS score FROM entries e WHERE {' AND '.join(where)} ORDER BY e.updated DESC LIMIT ? OFFSET ?"
                rows = self.db.execute(sql, args + [limit, offset]).fetchall()
            return [self._entry_dict(r, full=False) for r in rows]

    def book_entries(self, book_id, game="", limit=150):
        """a book's own entries + the canonical entries they link to (game books link into topic books)"""
        own = self.search("", game=game, book_id=book_id, limit=limit)
        ids = {e["id"] for e in own}
        with self.lock:
            rows = self.db.execute(
                "SELECT DISTINCT e.* FROM links l JOIN entries e ON e.id = CASE WHEN l.a IN (SELECT id FROM entries WHERE book_id=?) "
                "THEN l.b ELSE l.a END WHERE (l.a IN (SELECT id FROM entries WHERE book_id=?) OR l.b IN (SELECT id FROM entries WHERE book_id=?)) "
                "AND e.deleted=0 AND e.book_id!=? AND (e.scope!='game' OR e.scope_game=?) LIMIT ?",
                (book_id, book_id, book_id, book_id, game, limit)).fetchall()
        linked = [dict(self._entry_dict(r, full=False), chapter="Findings in topic books") for r in rows if r["id"] not in ids]
        return own + linked

    def packet(self, task_text, agent, game="", budget_chars=1800, k=6):
        """small knowledge packet for the start of a job: role-ranked, game-safe, verified first. no AI."""
        cats = ROLE_CATEGORIES.get(agent, [])
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9]{3,}", task_text or "")][:20]
        hits = self.search(" ".join(words), game=game, limit=30) if words else []
        prefs = self.search("", game=game, scope="preference", limit=10)
        rank = {s: i for i, s in enumerate(["verified_live", "tested_sim", "observed", "inferred", "proposed"])}

        def score(e, i):
            s = -i
            if e["category"] in cats:
                s += 8
            if e["scope_agent"] == agent:
                s += 6
            if e["scope"] == "game" and e["scope_game"] == game:
                s += 4
            s += 5 - rank.get(e["status"], 6)
            if e["status"] in ("outdated", "rejected"):
                s -= 50
            return s
        hits = [e for e in hits if e.get("kind") != "rule"]   # learned rules are given separately (improve.pick_rules)
        ranked = sorted(enumerate(hits), key=lambda p: -score(p[1], p[0]))
        picked, out, used = set(), [], 0
        for e in [p[1] for p in ranked if score(p[1], p[0]) > -40][:k] + [p for p in prefs if p["category"] == "preferences"][:4]:
            if e["id"] in picked:
                continue
            line = f"- [{e['id']}] {e['title']} ({e['category']}, {e['status']}): {e['summary'][:220]}"
            if used + len(line) > budget_chars:
                break
            picked.add(e["id"])
            out.append(line)
            used += len(line)
        for eid in picked:
            self.record_use(eid, "retrieved", game, agent)
        return "\n".join(out), list(picked)

    # ---------- dedupe / conflicts (no AI) ----------
    def find_duplicates(self, game=""):
        """same normalised title inside a category = likely duplicates (exact-content ones never get in)"""
        with self.lock:
            rows = self.db.execute("SELECT id, title, category, status, updated FROM entries e WHERE deleted=0 AND "
                                   "(scope!='game' OR scope_game=?)", (game,)).fetchall()
        groups = {}
        for r in rows:
            key = (r["category"], re.sub(r"[^a-z0-9]+", " ", r["title"].lower()).strip())
            groups.setdefault(key, []).append(dict(r))
        return [g for g in groups.values() if len(g) > 1]

    def merge(self, keep, drop, actor, game=""):
        a, b = self.get(keep, game), self.get(drop, game)
        if not a or not b:
            raise KnowledgeError("both entries must exist")
        self.update(keep, {"sources": b["sources"], "tags": sorted(set(a["tags"]) | set(b["tags"])),
                           "body": a["body"] + ("\n\n---\nMerged from " + drop + ":\n" + b["body"] if b["body"] and b["body"] not in a["body"] else "")},
                    actor, game, note=f"merged {drop}")
        with self.lock, self.db:
            self.db.execute("UPDATE OR IGNORE links SET a=? WHERE a=?", (keep, drop))
            self.db.execute("UPDATE OR IGNORE links SET b=? WHERE b=?", (keep, drop))
            self.db.execute("DELETE FROM links WHERE a=? OR b=?", (drop, drop))
            self.db.execute("UPDATE usage SET entry_id=? WHERE entry_id=?", (keep, drop))
        self.delete(drop, actor, game)

    def stale(self, days=180, game=""):
        cut = now() - days * 86400
        with self.lock:
            rows = self.db.execute("SELECT id,title,category,status,updated FROM entries WHERE deleted=0 AND updated<? AND "
                                   "status IN ('observed','inferred') AND (scope!='game' OR scope_game=?)", (cut, game)).fetchall()
        return [dict(r) for r in rows]

    # ---------- stats / activity ----------
    def activity(self, limit=40):
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT agent,kind,ref,text,at FROM activity ORDER BY id DESC LIMIT ?", (limit,))]

    def stats(self, game=""):
        with self.lock:
            q = lambda s, *a: self.db.execute(s, a).fetchone()[0]
            return {"entries": q("SELECT COUNT(*) FROM entries WHERE deleted=0 AND (scope!='game' OR scope_game=?)", game),
                    "books": len(self.books(game)),
                    "mechanics": q("SELECT COUNT(*) FROM entries WHERE deleted=0 AND kind='mechanic'"),
                    "verified": q("SELECT COUNT(*) FROM entries WHERE deleted=0 AND status='verified_live'"),
                    "preferences": q("SELECT COUNT(*) FROM entries WHERE deleted=0 AND scope='preference'"),
                    "retrievals": q("SELECT COUNT(*) FROM usage WHERE kind='retrieved'"),
                    "applied": q("SELECT COUNT(*) FROM usage WHERE kind='applied'"),
                    "fts": self.fts, "schema": SCHEMA_VERSION}

    def analytics(self, game=""):
        """numbers for the Stats view. Plain SQL, no AI."""
        vis = "deleted=0 AND (scope!='game' OR scope_game=?)"
        with self.lock:
            q = lambda s, *a: [dict(r) for r in self.db.execute(s, a)]
            return {
                "by_category": q(f"SELECT category, COUNT(*) AS n FROM entries WHERE {vis} GROUP BY category ORDER BY n DESC", game),
                "by_status": q(f"SELECT status, COUNT(*) AS n FROM entries WHERE {vis} GROUP BY status ORDER BY n DESC", game),
                "by_author": q(f"SELECT created_by AS agent, COUNT(*) AS n FROM entries WHERE {vis} GROUP BY created_by ORDER BY n DESC LIMIT 20", game),
                "top_used": q("""SELECT e.id, e.title, e.category, e.status, COUNT(u.id) AS uses FROM entries e JOIN usage u ON u.entry_id=e.id
                    WHERE e.deleted=0 AND (e.scope!='game' OR e.scope_game=?) GROUP BY e.id ORDER BY uses DESC LIMIT 10""", game),
                "usage": q("SELECT kind, COUNT(*) AS n FROM usage GROUP BY kind ORDER BY n DESC"),
                "readers": q("SELECT agent, COUNT(*) AS n FROM usage WHERE kind IN ('retrieved','read') AND agent!='' GROUP BY agent ORDER BY n DESC LIMIT 20"),
                "recent": q(f"SELECT id, title, category, status, updated, created_by FROM entries WHERE {vis} ORDER BY updated DESC LIMIT 10", game),
                "applications": q("""SELECT e.id, e.title, SUM(u.kind='applied') AS applied, SUM(u.kind='failed') AS failed,
                    SUM(u.kind='requested') AS requested FROM usage u JOIN entries e ON e.id=u.entry_id
                    WHERE u.kind IN ('applied','failed','requested') GROUP BY e.id ORDER BY MAX(u.at) DESC LIMIT 10"""),
                "db_bytes": self.path.stat().st_size if self.path.exists() else 0,
            }

    def reconcile(self, game="", stale_days=180, limit=20):
        """everything the Librarian could tidy, found by code: duplicates, stale guesses, contradictions,
        unsourced observations. Empty lists = nothing to do = no AI run needed."""
        with self.lock:
            contra = [dict(r) for r in self.db.execute("""SELECT l.a, l.b, ea.title AS a_title, eb.title AS b_title FROM links l
                JOIN entries ea ON ea.id=l.a JOIN entries eb ON eb.id=l.b WHERE l.kind='contradicts' AND ea.deleted=0 AND eb.deleted=0
                AND (ea.scope!='game' OR ea.scope_game=?) AND (eb.scope!='game' OR eb.scope_game=?) LIMIT ?""", (game, game, limit))]
            unsourced = [dict(r) for r in self.db.execute("""SELECT id, title, category FROM entries WHERE deleted=0 AND status='observed'
                AND sources='[]' AND kind!='report' AND (scope!='game' OR scope_game=?) LIMIT ?""", (game, limit))]
        return {"duplicates": self.find_duplicates(game)[:limit], "stale": self.stale(stale_days, game)[:limit],
                "contradictions": contra, "unsourced": unsourced}

    # ---------- backup / export / restore ----------
    def backup(self, keep=10):
        """consistent copy via sqlite's backup API into knowledge/backups/, keeps the newest `keep`"""
        bdir = self.folder / "backups"
        bdir.mkdir(exist_ok=True)
        out = bdir / time.strftime("library-%Y%m%d-%H%M%S.db")
        n = 1
        while out.exists():
            out = bdir / time.strftime(f"library-%Y%m%d-%H%M%S-{n}.db")
            n += 1
        with self.lock:
            dst = sqlite3.connect(str(out))
            self.db.backup(dst)
            dst.close()
        if not self.check_file(out):   # never keep (or rotate good ones out for) a broken copy
            out.unlink(missing_ok=True)
            raise KnowledgeError("backup failed its integrity check; nothing was rotated")
        olds = sorted(bdir.glob("library-*.db"))
        for f in olds[:-keep]:
            f.unlink()
        return out

    @staticmethod
    def check_file(path):
        """True if a library .db file passes sqlite's integrity check and has the entries table"""
        try:
            c = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
            try:
                ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                c.execute("SELECT COUNT(*) FROM entries").fetchone()
                return ok
            finally:
                c.close()
        except sqlite3.Error:
            return False

    def export_json(self):
        with self.lock:
            dump = {"format": "village-knowledge", "schema": SCHEMA_VERSION, "exported": now()}
            for t in ("books", "entries", "revisions", "links", "usage", "favorites"):
                dump[t] = [dict(r) for r in self.db.execute(f"SELECT * FROM {t}")]
            return dump

    def export_zip(self, out_path: Path):
        """portable export: library.json + one Markdown file per book"""
        dump = self.export_json()
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("library.json", json.dumps(dump, indent=1))
            by_book = {}
            for e in dump["entries"]:
                if not e["deleted"]:
                    by_book.setdefault(e["book_id"], []).append(e)
            for b in dump["books"]:
                es = by_book.get(b["id"], [])
                if not es:
                    continue
                md = [f"# {b['title']}\n"]
                for e in sorted(es, key=lambda x: (x["chapter"], x["title"])):
                    md.append(f"## {e['title']}\n*{e['category']} · {e['scope']}{(' (' + e['scope_game'] + ')') if e['scope_game'] else ''} · "
                              f"{e['status']} · {e['id']} · rev {e['rev']}*\n\n{e['summary']}\n\n{e['body']}\n")
                    srcs = json.loads(e["sources"])
                    if srcs:
                        md.append("Sources:\n" + "\n".join(f"- {s.get('title') or ''} {s.get('url') or s.get('ref') or ''}".strip() for s in srcs) + "\n")
                z.writestr(f"books/{b['id']}.md", "\n".join(md))
        return out_path

    def restore_json(self, dump, actor="restore"):
        """restore from an export: backs up first, then replaces everything (same format only)"""
        if not isinstance(dump, dict) or dump.get("format") != "village-knowledge":
            raise KnowledgeError("not a village knowledge export")
        self.backup()
        with self.lock, self.db:
            for t in ("favorites", "usage", "links", "revisions", "entries", "books"):
                self.db.execute(f"DELETE FROM {t}")
            if self.fts:
                self.db.execute("DELETE FROM entries_fts")
            for t in ("books", "entries", "revisions", "links", "usage", "favorites"):
                for r in dump.get(t, []):
                    if t == "usage":
                        r = {k: v for k, v in r.items() if k != "id"}
                    self.db.execute(f"INSERT OR REPLACE INTO {t}({','.join(r)}) VALUES({','.join('?' * len(r))})", list(r.values()))
            for r in dump.get("entries", []):
                self._index(r)
            self._activity(actor, "restore", "", f"{len(dump.get('entries', []))} entries")
        self.seed_books()

    def restore_backup(self, path: Path):
        path = Path(path)
        if path.parent.resolve() != (self.folder / "backups").resolve() or not path.is_file():
            raise KnowledgeError("pick one of the library's own backups")
        if not self.check_file(path):
            raise KnowledgeError("that backup is damaged (integrity check failed); your library was not touched")
        self.backup()
        with self.lock:
            src = sqlite3.connect(str(path))
            src.backup(self.db)
            src.close()
            self.fts = self._has_fts()

    # ---------- import from per-game vaults (explicit, idempotent, originals untouched) ----------
    def import_markdown(self, path: Path, game_slug, actor, category="research", scope="game", book_id=None):
        text = Path(path).read_text(encoding="utf-8", errors="replace")[:LIMITS["body"]]
        if not text.strip():
            return None, False
        h = hashlib.sha256((str(Path(path).name) + "|" + game_slug + "|" + text).encode()).hexdigest()[:32]
        with self.lock:
            done = self.db.execute("SELECT entry_id FROM imports WHERE hash=?", (h,)).fetchone()
        if done:
            return done[0], False
        title = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.strip()), Path(path).stem)[:150]
        try:
            check_secret(text)
        except KnowledgeError:
            return None, False   # skip files with secrets in them, never copy them
        e, created = self.add({"title": title or Path(path).stem, "summary": text[:300], "body": text, "category": category,
                               "scope": scope, "status": "inferred", "kind": "report", "book_id": book_id,
                               "sources": [{"ref": f"{game_slug}:{Path(path).name}", "note": "imported from the game vault"}],
                               "source_game": game_slug}, actor, game=game_slug)
        with self.lock, self.db:
            self.db.execute("INSERT OR IGNORE INTO imports(hash,path,entry_id,at) VALUES(?,?,?,?)", (h, str(path), e["id"], now()))
        return e["id"], created

    def seed(self, pack, actor="librarian"):
        """load a curated knowledge pack (JSON: books, entries, links). Idempotent: an unchanged entry is skipped,
        a changed one is updated in place (new revision), so shipping a better pack later refreshes the library
        without duplicates. Entries the user deleted stay deleted. Returns (added, updated, skipped)."""
        pid = str(pack.get("id", "pack"))[:60]
        added = updated = skipped = 0
        books = {}
        for b in pack.get("books", []):
            bid = self.game_book(b["key"], b["title"], b.get("game_scope", ""), b.get("meta"))
            books[b["key"]] = bid
        ids = {}
        for e in pack.get("entries", []):
            key = f"seed:{pid}:{e['key']}"
            data = {k: v for k, v in e.items() if k not in ("key", "book")}
            if e.get("book") in books:
                data["book_id"] = books[e["book"]]
            elif e.get("book"):
                data["book_id"] = e["book"]
            h = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:32]
            with self.lock:
                row = self.db.execute("SELECT hash, entry_id FROM imports WHERE path=?", (key,)).fetchone()
            if row and row["hash"] == h:
                ids[e["key"]] = row["entry_id"]
                skipped += 1
                continue
            if row:
                cur = self.db.execute("SELECT deleted FROM entries WHERE id=?", (row["entry_id"],)).fetchone()
                if not cur or cur["deleted"]:
                    skipped += 1   # the user removed it: respect that
                    continue
                self.update(row["entry_id"], {k: v for k, v in data.items() if k in ("title", "summary", "body", "status",
                                              "sources", "tags", "fields", "category")}, actor, note=f"refreshed from {pid}")
                with self.lock, self.db:
                    self.db.execute("UPDATE imports SET hash=?, at=? WHERE path=?", (h, now(), key))
                ids[e["key"]] = row["entry_id"]
                updated += 1
                continue
            ent, created = self.add(data, actor)
            with self.lock, self.db:
                self.db.execute("INSERT OR REPLACE INTO imports(hash,path,entry_id,at) VALUES(?,?,?,?)", (h, key, ent["id"], now()))
            ids[e["key"]] = ent["id"]
            added += int(created)
            skipped += int(not created)
        def resolve(k):   # "key" in this pack, or "other-pack:key" for a page another pack seeded
            if k in ids:
                return ids[k]
            if ":" in k:
                row = self.db.execute("SELECT entry_id FROM imports WHERE path=?", (f"seed:{k}",)).fetchone()
                return row["entry_id"] if row else None
            return None
        for a, b, kind in pack.get("links", []):
            ia, ib = resolve(a), resolve(b)
            if ia and ib:
                try:
                    self.link(ia, ib, actor, kind=kind)
                except KnowledgeError:
                    pass
        return added, updated, skipped

    def close(self):
        with self.lock:
            self.db.close()


def safe_copy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
