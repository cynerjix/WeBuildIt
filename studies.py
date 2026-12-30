"""Game studies: an evidence-backed research database for the Dashboard.

A study follows a PLAYER JOURNEY (what the player sees -> does -> how the game responds -> what opens up next) and
stores every finding with the evidence it rests on: a screenshot or video frame (with a timestamp and boxes drawn on
it), a wiki page, or Roblox's public data. Every source is labelled so you always know what kind of evidence it is:

    live_playtest   someone played it and captured it
    user_recording  a video or screenshots you imported
    public_footage  someone else's published gameplay
    documentation   wikis, guides, official posts
    roblox_data     Roblox's public game API (players now, prices, badges)

Rules the database enforces (so the dashboard can be trusted):
- An "observed" finding must point at evidence. Without it, it's saved as "inferred".
- CCU is stored with its source and the time it was read; AI-involvement claims are stored separately, each with a link.
- A follow-up question that the evidence can't answer stays OPEN for the next playtest/recording.

Pure Python + SQLite. No AI here: the Scout writes through the tools in app.py, people read through the dashboard.
"""
import json
import re
import sqlite3
import time
import uuid
from pathlib import Path

SOURCE_KINDS = {"live_playtest": "Live playtest", "user_recording": "Your recording", "public_footage": "Public footage",
                "documentation": "Wiki / docs", "roblox_data": "Roblox public data"}
DEVICES = ("phone", "tablet", "desktop", "console", "unknown")
AREAS = {"onboarding": "Onboarding & core loop", "progression": "Progression & economy", "ui": "UI & interaction",
         "models": "Models & world design", "social": "Multiplayer & return incentives", "monetization": "Monetization"}
MOMENTS = {"spawn": "Spawn / first look", "first_prompt": "First prompt or hint", "first_action": "First action",
           "first_reward": "First reward", "loop_repeat": "Loop repeats", "shop_open": "Opening a shop",
           "cant_afford": "Not enough currency", "first_upgrade": "First upgrade", "new_area": "New area unlocked",
           "rebirth": "Rebirth / prestige", "daily_reward": "Daily / return reward", "social_prompt": "Social prompt",
           "event": "Event / limited-time", "other": "Other"}
ROLES = {"ui": "UI Designer", "scripter": "Scripter", "builder": "Builder", "modeler": "Modeler", "vfx": "VFX & Animation",
         "planner": "Planner", "sound": "Sound Designer"}
BRIEF_KINDS = {"ui": ("ui", "ui-ux"), "scripter": ("scripter", "mechanics"), "builder": ("builder", "world")}
STATUSES = ("observed", "inferred", "unknown")

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, name TEXT, universe_id INTEGER, place_id INTEGER, url TEXT,
  genre TEXT, tags TEXT, ccu INTEGER, ccu_source TEXT, ccu_at REAL, ai_evidence TEXT, kb_book TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS analyses (id TEXT PRIMARY KEY, game_id TEXT, status TEXT, question TEXT, started REAL,
  finished REAL, summary TEXT, message TEXT, by TEXT);
CREATE TABLE IF NOT EXISTS sources (id TEXT PRIMARY KEY, game_id TEXT, analysis_id TEXT, kind TEXT, title TEXT, url TEXT,
  file TEXT, device TEXT, captured_at REAL, note TEXT);
CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, game_id TEXT, source_id TEXT, kind TEXT, file TEXT, url TEXT,
  t REAL, caption TEXT, notes TEXT, created REAL);
CREATE TABLE IF NOT EXISTS steps (id TEXT PRIMARY KEY, game_id TEXT, analysis_id TEXT, seq INTEGER, moment TEXT, sees TEXT,
  action TEXT, response TEXT, unlocks TEXT, elapsed TEXT, unclear TEXT, device TEXT, evidence TEXT, source_id TEXT);
CREATE TABLE IF NOT EXISTS findings (id TEXT PRIMARY KEY, game_id TEXT, analysis_id TEXT, area TEXT, moment TEXT,
  question TEXT, title TEXT, device TEXT, observed TEXT, result TEXT, evidence TEXT, interpretation TEXT, uncertainty TEXT,
  resolve TEXT, idea TEXT, role TEXT, evaluate TEXT, status TEXT, mechanics TEXT, kb_id TEXT, created REAL);
CREATE TABLE IF NOT EXISTS questions (id TEXT PRIMARY KEY, game_id TEXT, text TEXT, status TEXT, answer TEXT,
  finding_id TEXT, by TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS ideas (id TEXT PRIMARY KEY, title TEXT, note TEXT, pins TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS briefs (id TEXT PRIMARY KEY, kind TEXT, role TEXT, title TEXT, body TEXT, findings TEXT,
  evidence TEXT, idea_id TEXT, kb_id TEXT, status TEXT, created REAL);
CREATE INDEX IF NOT EXISTS f_game ON findings(game_id);
CREATE INDEX IF NOT EXISTS e_game ON evidence(game_id);
CREATE INDEX IF NOT EXISTS s_game ON steps(game_id);
"""
JSON_COLS = {"tags", "ai_evidence", "evidence", "notes", "mechanics", "pins", "findings"}


class StudyError(ValueError):
    pass


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def slug(s, n=40):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")[:n] or "game"


def _clip(v, n=2000):
    return str(v or "").strip()[:n]


class Studies:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "studies.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ---------- helpers
    def _row(self, r):
        if r is None:
            return None
        d = dict(r)
        for k in JSON_COLS & d.keys():
            try:
                d[k] = json.loads(d[k]) if d[k] else []
            except (TypeError, json.JSONDecodeError):
                d[k] = []
        return d

    def _rows(self, sql, args=()):
        return [self._row(r) for r in self.db.execute(sql, args)]

    def _insert(self, table, d):
        d = {k: (json.dumps(v) if k in JSON_COLS and not isinstance(v, str) else v) for k, v in d.items()}
        cols = ", ".join(d)
        self.db.execute(f"INSERT OR REPLACE INTO {table} ({cols}) VALUES ({', '.join('?' * len(d))})", list(d.values()))
        self.db.commit()

    def _update(self, table, rid, changes):
        if not changes:
            return
        changes = {k: (json.dumps(v) if k in JSON_COLS and not isinstance(v, str) else v) for k, v in changes.items()}
        self.db.execute(f"UPDATE {table} SET {', '.join(k + '=?' for k in changes)} WHERE id=?", [*changes.values(), rid])
        self.db.commit()

    def game_folder(self, game_id):
        d = self.folder / "games" / re.sub(r"[^A-Za-z0-9_-]", "", game_id)
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ---------- games
    def upsert_game(self, name, universe_id=None, place_id=None, url="", genre="", tags=None):
        gid = f"u{universe_id}" if universe_id else "n-" + slug(name)
        old = self.game(gid)
        d = {"id": gid, "name": _clip(name, 160) or (old or {}).get("name") or gid, "universe_id": universe_id or (old or {}).get("universe_id"),
             "place_id": place_id or (old or {}).get("place_id"), "url": url or (old or {}).get("url", ""),
             "genre": _clip(genre, 60) or (old or {}).get("genre", ""), "tags": tags if tags is not None else (old or {}).get("tags", []),
             "ccu": (old or {}).get("ccu"), "ccu_source": (old or {}).get("ccu_source"), "ccu_at": (old or {}).get("ccu_at"),
             "ai_evidence": (old or {}).get("ai_evidence", []), "kb_book": (old or {}).get("kb_book"), "updated": time.time()}
        self._insert("games", d)
        return self.game(gid)

    def game(self, gid):
        return self._row(self.db.execute("SELECT * FROM games WHERE id=?", (gid,)).fetchone())

    def games(self):
        out = self._rows("SELECT * FROM games ORDER BY updated DESC")
        for g in out:
            c = self.db.execute("SELECT (SELECT COUNT(*) FROM findings WHERE game_id=?), (SELECT COUNT(*) FROM evidence WHERE game_id=?),"
                                " (SELECT COUNT(*) FROM steps WHERE game_id=?), (SELECT COUNT(*) FROM questions WHERE game_id=? AND status='open')",
                                (g["id"],) * 4).fetchone()
            g.update(findings=c[0], evidence=c[1], steps=c[2], open_questions=c[3])
        return out

    def set_ccu(self, gid, ccu, source, at=None):
        if ccu is None:
            return
        self._update("games", gid, {"ccu": int(ccu), "ccu_source": _clip(source, 300), "ccu_at": at or time.time()})

    def add_ai_evidence(self, gid, claim, url, title=""):
        if not str(url).startswith("http"):
            raise StudyError("AI-involvement evidence needs a link")
        g = self.game(gid) or {}
        items = [x for x in g.get("ai_evidence", []) if x.get("url") != url]
        items.append({"claim": _clip(claim, 400), "url": _clip(url, 500), "title": _clip(title, 200), "at": time.time()})
        self._update("games", gid, {"ai_evidence": items[-12:]})

    # ---------- analyses + sources + evidence
    def start_analysis(self, gid, question="", by=""):
        aid = new_id("a")
        self._insert("analyses", {"id": aid, "game_id": gid, "status": "running", "question": _clip(question, 500),
                                  "started": time.time(), "finished": None, "summary": "", "message": "", "by": by})
        return aid

    def finish_analysis(self, aid, status, summary="", message=""):
        self._update("analyses", aid, {"status": status, "finished": time.time(), "summary": _clip(summary, 3000),
                                       "message": _clip(message, 500)})

    def analyses(self, gid=None):
        if gid:
            return self._rows("SELECT * FROM analyses WHERE game_id=? ORDER BY started DESC", (gid,))
        return self._rows("SELECT * FROM analyses ORDER BY started DESC LIMIT 40")

    def add_source(self, gid, kind, title="", url="", file="", device="unknown", analysis_id="", captured_at=None, note=""):
        if kind not in SOURCE_KINDS:
            raise StudyError(f"source kind must be one of {', '.join(SOURCE_KINDS)}")
        if url and not re.match(r"https?://", url):
            raise StudyError("source url must start with http")
        existing = self.db.execute("SELECT id FROM sources WHERE game_id=? AND kind=? AND url=? AND file=? AND title=? AND url||file != ''",
                                   (gid, kind, url, file, _clip(title, 200))).fetchone()
        if existing:
            return existing["id"]
        sid = new_id("s")
        self._insert("sources", {"id": sid, "game_id": gid, "analysis_id": analysis_id, "kind": kind, "title": _clip(title, 200),
                                 "url": _clip(url, 500), "file": file, "device": device if device in DEVICES else "unknown",
                                 "captured_at": captured_at or time.time(), "note": _clip(note, 500)})
        return sid

    def source(self, sid):
        return self._row(self.db.execute("SELECT * FROM sources WHERE id=?", (sid,)).fetchone())

    def add_evidence(self, gid, source_id, kind="image", file="", url="", t=None, caption="", notes=None):
        if not self.source(source_id):
            raise StudyError("unknown source")
        if not file and not url:
            raise StudyError("evidence needs a file or a link")
        eid = new_id("e")
        self._insert("evidence", {"id": eid, "game_id": gid, "source_id": source_id, "kind": kind, "file": file, "url": _clip(url, 500),
                                  "t": float(t) if t not in (None, "") else None, "caption": _clip(caption, 400),
                                  "notes": clean_notes(notes), "created": time.time()})
        return eid

    def annotate(self, eid, notes):
        self._update("evidence", eid, {"notes": clean_notes(notes)})

    def evidence(self, ids):
        ids = [i for i in (ids or []) if isinstance(i, str)]
        if not ids:
            return []
        rows = self._rows(f"SELECT e.*, s.kind AS source_kind, s.title AS source_title, s.url AS source_url, s.device AS device "
                          f"FROM evidence e JOIN sources s ON s.id=e.source_id WHERE e.id IN ({','.join('?' * len(ids))})", ids)
        order = {i: n for n, i in enumerate(ids)}
        return sorted(rows, key=lambda r: order.get(r["id"], 0))

    def game_evidence(self, gid, limit=400):
        return self._rows("SELECT e.*, s.kind AS source_kind, s.title AS source_title, s.url AS source_url, s.device AS device "
                          "FROM evidence e JOIN sources s ON s.id=e.source_id WHERE e.game_id=? ORDER BY e.created LIMIT ?", (gid, limit))

    def _check_evidence(self, gid, ids):
        ids = [str(i) for i in (ids or [])][:12]
        if not ids:
            return []
        ok = {r[0] for r in self.db.execute(f"SELECT id FROM evidence WHERE game_id=? AND id IN ({','.join('?' * len(ids))})", [gid, *ids])}
        bad = [i for i in ids if i not in ok]
        if bad:
            raise StudyError(f"unknown evidence for this game: {', '.join(bad[:5])}")
        return ids

    # ---------- journey + findings + questions
    def add_step(self, gid, analysis_id, d):
        ev = self._check_evidence(gid, d.get("evidence"))
        seq = d.get("seq")
        if seq is None:
            seq = (self.db.execute("SELECT MAX(seq) FROM steps WHERE game_id=? AND analysis_id=?", (gid, analysis_id)).fetchone()[0] or 0) + 1
        sid = new_id("j")
        self._insert("steps", {"id": sid, "game_id": gid, "analysis_id": analysis_id, "seq": int(seq),
                               "moment": d.get("moment") if d.get("moment") in MOMENTS else "other",
                               "sees": _clip(d.get("sees"), 800), "action": _clip(d.get("action"), 600),
                               "response": _clip(d.get("response"), 800), "unlocks": _clip(d.get("unlocks"), 600),
                               "elapsed": _clip(d.get("elapsed"), 40), "unclear": _clip(d.get("unclear"), 600),
                               "device": d.get("device") if d.get("device") in DEVICES else "unknown",
                               "evidence": ev, "source_id": _clip(d.get("source_id"), 40)})
        return sid

    def steps(self, gid, analysis_id=None):
        if analysis_id:
            return self._rows("SELECT * FROM steps WHERE game_id=? AND analysis_id=? ORDER BY seq", (gid, analysis_id))
        return self._rows("SELECT * FROM steps WHERE game_id=? ORDER BY analysis_id, seq", (gid,))

    def add_finding(self, gid, analysis_id, d):
        if not _clip(d.get("observed")) and not _clip(d.get("interpretation")):
            raise StudyError("a finding needs what was observed (or, if inferred, the interpretation)")
        ev = self._check_evidence(gid, d.get("evidence"))
        status = d.get("status") if d.get("status") in STATUSES else "inferred"
        note = ""
        if status == "observed" and not ev:
            status, note = "inferred", "saved as inferred: an observed finding needs evidence ids"
        fid = new_id("f")
        role = d.get("role") if d.get("role") in ROLES else ""
        self._insert("findings", {
            "id": fid, "game_id": gid, "analysis_id": analysis_id, "area": d.get("area") if d.get("area") in AREAS else "onboarding",
            "moment": d.get("moment") if d.get("moment") in MOMENTS else "other", "question": _clip(d.get("question"), 400),
            "title": _clip(d.get("title") or d.get("observed"), 160), "device": d.get("device") if d.get("device") in DEVICES else "unknown",
            "observed": _clip(d.get("observed"), 1500), "result": _clip(d.get("result"), 1000), "evidence": ev,
            "interpretation": _clip(d.get("interpretation"), 1500), "uncertainty": _clip(d.get("uncertainty"), 800),
            "resolve": _clip(d.get("resolve"), 600), "idea": _clip(d.get("idea"), 1200), "role": role,
            "evaluate": _clip(d.get("evaluate"), 800), "status": status,
            "mechanics": [slug(m, 30) for m in (d.get("mechanics") or []) if m][:8], "kb_id": "", "created": time.time()})
        return fid, note

    def finding(self, fid):
        return self._row(self.db.execute("SELECT * FROM findings WHERE id=?", (fid,)).fetchone())

    def set_finding_kb(self, fid, kb_id):
        self._update("findings", fid, {"kb_id": kb_id})

    def findings(self, gid=None, area=None, moment=None, device=None, source_kind=None, mechanic=None, genre=None, q=None, limit=300):
        sql = ("SELECT f.*, g.name AS game_name, g.genre AS genre FROM findings f JOIN games g ON g.id=f.game_id WHERE 1=1")
        args = []
        for col, v in (("f.game_id", gid), ("f.area", area), ("f.moment", moment), ("f.device", device), ("g.genre", genre)):
            if v:
                sql += f" AND {col}=?"
                args.append(v)
        if mechanic:
            sql += " AND f.mechanics LIKE ?"
            args.append(f'%"{slug(mechanic, 30)}"%')
        if q:
            sql += " AND (f.title LIKE ? OR f.observed LIKE ? OR f.interpretation LIKE ? OR f.question LIKE ? OR f.idea LIKE ?)"
            args += [f"%{q}%"] * 5
        sql += " ORDER BY f.created LIMIT ?"
        rows = self._rows(sql, [*args, limit])
        if source_kind:
            rows = [r for r in rows if any(e["source_kind"] == source_kind for e in self.evidence(r["evidence"]))]
        return rows

    def ask(self, gid, text, by="", status="open", answer="", finding_id=""):
        qid = new_id("q")
        self._insert("questions", {"id": qid, "game_id": gid, "text": _clip(text, 400), "status": status, "answer": _clip(answer, 2000),
                                   "finding_id": finding_id, "by": by, "created": time.time(), "updated": time.time()})
        return qid

    def answer(self, qid, answer, finding_id="", status="answered"):
        if status not in ("answered", "open"):
            status = "answered"
        self._update("questions", qid, {"answer": _clip(answer, 2000), "finding_id": finding_id, "status": status, "updated": time.time()})

    def questions(self, gid=None, status=None):
        sql, args = "SELECT * FROM questions WHERE 1=1", []
        if gid:
            sql, args = sql + " AND game_id=?", [*args, gid]
        if status:
            sql, args = sql + " AND status=?", [*args, status]
        return self._rows(sql + " ORDER BY created DESC", args)

    # ---------- ideas, pins, briefs
    def add_idea(self, title, note="", pins=None):
        iid = new_id("i")
        self._insert("ideas", {"id": iid, "title": _clip(title, 160) or "Untitled idea", "note": _clip(note, 3000),
                               "pins": [p for p in (pins or []) if self.finding(p)], "created": time.time(), "updated": time.time()})
        return iid

    def pin(self, idea_id, finding_id):
        idea = self._row(self.db.execute("SELECT * FROM ideas WHERE id=?", (idea_id,)).fetchone())
        if not idea or not self.finding(finding_id):
            raise StudyError("unknown idea or finding")
        pins = [p for p in idea["pins"] if p != finding_id] + [finding_id]
        self._update("ideas", idea_id, {"pins": pins[-40:], "updated": time.time()})

    def ideas(self):
        return self._rows("SELECT * FROM ideas ORDER BY updated DESC")

    def add_brief(self, kind, title, body, findings, evidence, idea_id="", role=""):
        bid = new_id("b")
        self._insert("briefs", {"id": bid, "kind": kind, "role": role or BRIEF_KINDS[kind][0], "title": _clip(title, 160), "body": body,
                                "findings": findings, "evidence": evidence, "idea_id": idea_id, "kb_id": "", "status": "new",
                                "created": time.time()})
        return bid

    def brief(self, bid):
        return self._row(self.db.execute("SELECT * FROM briefs WHERE id=?", (bid,)).fetchone())

    def set_brief(self, bid, **changes):
        self._update("briefs", bid, {k: v for k, v in changes.items() if k in ("kb_id", "status")})

    def briefs(self):
        return self._rows("SELECT * FROM briefs ORDER BY created DESC")

    # ---------- views
    def game_view(self, gid):
        g = self.game(gid)
        if not g:
            return None
        fs = self.findings(gid=gid)
        return {"game": g, "analyses": self.analyses(gid), "steps": self.steps(gid), "findings": fs,
                "evidence": self.game_evidence(gid), "questions": self.questions(gid),
                "sources": self._rows("SELECT * FROM sources WHERE game_id=? ORDER BY captured_at", (gid,)),
                "coverage": coverage(self.steps(gid), fs)}

    def compare(self, moment, game_ids=None, device=None, source_kind=None, genre=None, mechanic=None):
        """the same moment across games: each game's steps for that moment + matching findings + their evidence"""
        out = []
        for g in self.games():
            if game_ids and g["id"] not in game_ids:
                continue
            if genre and g.get("genre") != genre:
                continue
            steps = [s for s in self.steps(g["id"]) if s["moment"] == moment and (not device or s["device"] in (device, "unknown"))]
            fs = self.findings(gid=g["id"], moment=moment, device=device, source_kind=source_kind, mechanic=mechanic)
            if source_kind:   # only steps that rest on that kind of evidence
                kinds = {e["id"]: e["source_kind"] for e in self.evidence([i for s in steps for i in s["evidence"]])}
                steps = [s for s in steps if any(kinds.get(i) == source_kind for i in s["evidence"])]
            ev_ids = [i for s in steps for i in s["evidence"]] + [i for f in fs for i in f["evidence"]]
            ev = self.evidence(list(dict.fromkeys(ev_ids)))
            if source_kind:
                ev = [e for e in ev if e["source_kind"] == source_kind]
            if steps or fs:
                out.append({"game": g, "steps": steps, "findings": fs, "evidence": ev})
        return out


def clean_notes(notes):
    """annotation boxes on a screenshot, coordinates 0..1 of the image: [{x,y,w,h,label}]"""
    out = []
    for n in (notes or [])[:20]:
        try:
            box = {k: max(0.0, min(1.0, float(n.get(k, 0)))) for k in ("x", "y", "w", "h")}
        except (TypeError, ValueError, AttributeError):
            continue
        box["label"] = _clip(n.get("label"), 120)
        out.append(box)
    return out


def coverage(steps, findings):
    """how much of the player journey and the five study areas this game's evidence covers"""
    moments = {s["moment"] for s in steps} | {f["moment"] for f in findings}
    key = ["spawn", "first_action", "first_reward", "loop_repeat", "shop_open", "cant_afford", "first_upgrade"]
    with_ev = [f for f in findings if f["evidence"]]
    return {"journey": [m for m in key if m in moments], "journey_missing": [m for m in key if m not in moments],
            "areas": sorted({f["area"] for f in findings}), "findings": len(findings), "with_evidence": len(with_ev),
            "observed": sum(1 for f in findings if f["status"] == "observed"),
            "unknowns": sum(1 for f in findings if f["uncertainty"] or f["status"] == "unknown"),
            "actionable": sum(1 for f in findings if f["role"] and f["idea"] and f["evaluate"])}


# ---------- briefs (deterministic text from findings + evidence)
def _ev_lines(ev):
    out = []
    for e in ev:
        when = f" @ {fmt_t(e['t'])}" if e.get("t") is not None else ""
        boxes = "; ".join(n["label"] for n in e.get("notes") or [] if n.get("label"))
        out.append(f"- [{e['id']}] {SOURCE_KINDS.get(e['source_kind'], e['source_kind'])}{when}: {e.get('caption') or e.get('source_title') or ''}"
                   + (f" (marked: {boxes})" if boxes else "") + (f" {e.get('url') or e.get('source_url') or ''}" if e.get("url") or e.get("source_url") else ""))
    return out


def fmt_t(t):
    t = int(t or 0)
    return f"{t // 60}:{t % 60:02d}"


def make_brief(kind, findings, steps, ev, idea=None):
    """an implementation brief for one village role. Studied behaviour -> original build instructions."""
    if kind not in BRIEF_KINDS:
        raise StudyError("brief kind must be ui, scripter or builder")
    if not findings:
        raise StudyError("a brief needs at least one finding")
    games = sorted({f.get("game_name") or f["game_id"] for f in findings})
    title = {"ui": "UI brief", "scripter": "Scripter brief", "builder": "Builder brief"}[kind] + ": " + findings[0]["title"][:90]
    lines = [f"# {title}", "",
             f"Studied in: {', '.join(games)}. Build an ORIGINAL version for our game: learn the behaviour, don't copy names, art, "
             "text or code.", ""]
    if idea:
        lines += [f"**Idea:** {idea.get('title')}", idea.get("note") or "", ""]
    lines += ["## What we observed"]
    for f in findings:
        lines.append(f"- **{f['title']}** ({f['status']}, {f['device']}): {f['observed']}" + (f" → {f['result']}" if f.get("result") else "")
                     + f" [finding {f['id']}]")
    if kind == "ui":
        lines += ["", "## Interaction sequence (from the player journey)"]
        for s in steps or []:
            lines.append(f"{s['seq']}. Sees: {s['sees']} → does: {s['action']} → game: {s['response']}"
                         + (f" → opens: {s['unlocks']}" if s.get("unlocks") else "") + (f" (unclear: {s['unclear']})" if s.get("unclear") else ""))
        if not steps:
            lines.append("(no journey steps recorded for this moment yet)")
        lines += ["", "## Visual references", *_ev_lines(ev),
                  "", "## Build", "- Phone first: thumb-reachable buttons, readable at small size, safe areas.",
                  "- Every action gets feedback (sound + motion) and a clear way back to gameplay."]
    elif kind == "scripter":
        lines += ["", "## Behaviour to implement"]
        lines += [f"- {f['idea'] or f['interpretation'] or f['observed']}" for f in findings]
        lines += ["", "## Edge cases to handle",
                  "- Player can't afford it (what they see, where they're sent).",
                  "- Double taps / spamming the action; leaving or dying mid-action.",
                  "- Data saved after every purchase or reward; server decides, client only displays.",
                  *[f"- Unclear in the source: {f['uncertainty']}" for f in findings if f.get("uncertainty")],
                  "", "## Acceptance tests",
                  *[f"- {f['evaluate']}" for f in findings if f.get("evaluate")],
                  "- A test in tests/ covers the happy path and the can't-afford path.",
                  "", "## Evidence", *_ev_lines(ev)]
    else:
        lines += ["", "## Annotated world / model references", *_ev_lines(ev),
                  "", "## What to learn from them"]
        lines += [f"- {f['interpretation'] or f['observed']}" for f in findings]
        lines += ["", "## Build", "- Original shapes and colours in our style guide; same readability goal.",
                  "- Stay inside the part/triangle budget; check at in-game scale next to an avatar."]
    unknown = [f for f in findings if f.get("resolve")]
    if unknown:
        lines += ["", "## Still unknown (don't guess; ask or test)"] + [f"- {f['resolve']}" for f in unknown]
    return title, "\n".join(lines)


def score_old(entries):
    """how deep the OLD 'Research a game' output is, from its library entries (same yardstick as coverage())"""
    text = " ".join((e.get("title", "") + " " + e.get("summary", "") + " " + e.get("body", "")).lower() for e in entries)
    key = {"spawn": ["spawn"], "first_action": ["first action", "first thing"], "first_reward": ["first reward"],
           "loop_repeat": ["loop"], "shop_open": ["shop"], "cant_afford": ["afford", "not enough"], "first_upgrade": ["upgrade"]}
    found = [k for k, words in key.items() if any(w in text for w in words)]
    findings = [e for e in entries if e.get("kind") in ("note", "mechanic")]
    with_img = [e for e in findings if any(str(s.get("ref", "")).lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
                                           for s in e.get("sources") or [])]
    return {"journey_mentions": found, "findings": len(findings), "with_screenshot": len(with_img),
            "with_any_source": sum(1 for e in findings if e.get("sources")),
            "unknowns": text.count("unknown"), "briefs": 0, "steps": 0}


# ---------- recordings (the user's own gameplay videos)
def extract_recording(video, out_dir, every=2.0, max_frames=150, scene=0.35):
    """frames every `every` seconds + scene changes, with timestamps, and labelled contact sheets (needs ffmpeg).
    Returns [{"file", "t", "kind": frame|sheet, "caption"}] (files relative to out_dir's parent folder)."""
    import shutil
    import subprocess
    from PIL import Image, ImageDraw
    if not shutil.which("ffmpeg"):
        return []
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_scan"
    tmp.mkdir(exist_ok=True)
    vf = f"select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,{every})+gt(scene\\,{scene})',scale='min(960,iw)':-2,showinfo"
    p = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-i", str(video), "-vf", vf, "-vsync", "vfr", "-q:v", "4",
                        "-frames:v", str(max_frames), str(tmp / "f_%04d.jpg")], capture_output=True, text=True, timeout=600)
    times = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", p.stderr)]
    files = sorted(tmp.glob("f_*.jpg"))
    out = []
    for i, f in enumerate(files):
        t = times[i] if i < len(times) else i * every
        name = f"t{int(t * 10):06d}.jpg"
        f.replace(out_dir / name)
        out.append({"file": name, "t": round(t, 1), "kind": "frame", "caption": f"Frame at {fmt_t(t)}"})
    try:
        tmp.rmdir()
    except OSError:
        pass
    for n in range(0, len(out), 16):    # contact sheets: 4x4 frames with their timestamps
        chunk = out[n:n + 16]
        tw, th = 320, 180
        sheet = Image.new("RGB", (tw * 4, th * ((len(chunk) + 3) // 4)), "black")
        for i, fr in enumerate(chunk):
            im = Image.open(out_dir / fr["file"]).convert("RGB")
            im.thumbnail((tw, th))
            x, y = (i % 4) * tw, (i // 4) * th
            sheet.paste(im, (x, y))
            d = ImageDraw.Draw(sheet)
            d.rectangle([x, y, x + 52, y + 16], fill="black")
            d.text((x + 4, y + 2), fmt_t(fr["t"]), fill="yellow")
        name = f"sheet_{n // 16 + 1:02d}.jpg"
        sheet.save(out_dir / name, quality=85)
        out.append({"file": name, "t": chunk[0]["t"], "kind": "sheet",
                    "caption": f"Contact sheet {fmt_t(chunk[0]['t'])}-{fmt_t(chunk[-1]['t'])}"})
    return out
