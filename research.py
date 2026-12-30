"""Deterministic half of "Research a game" (no AI here):
- work out what the reference is (Roblox link / id / name / web link / attachments only)
- collect Roblox's public data with the vendored rbx-research tool (roblox-gamesmith, MIT)
- optional DevForum search for a technical question (vendored devforum tool)
- squeeze it into a short brief for the Scout, and parse the Scout's structured answer back

The Scout (AI) only does what needs judgement: watching/reading sources and turning them into findings.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
VENDOR = ROOT / "vendor" / "gamesmith"
AREAS = ["core loop", "first five minutes", "reward pacing", "RNG / rarity / loot", "progression", "economy", "combat",
         "inventory", "UI / UX", "animation", "VFX", "audio", "maps / world", "retention", "social", "monetization",
         "technical design / performance"]


class ResearchError(Exception):
    pass


def parse_reference(ref, roblox=None):
    """roblox=False: the user said it's not a Roblox game, so a plain name is never looked up on Roblox"""
    ref = (ref or "").strip()
    if not ref:
        return {"kind": "empty"}
    if roblox is False and not re.match(r"https?://", ref, re.I):
        return {"kind": "outside", "query": ref[:120]}
    m = re.search(r"roblox\.com/(?:[a-z]{2}/)?games/(\d+)", ref)
    if m:
        return {"kind": "roblox", "place_id": m.group(1), "query": ref, "url": f"https://www.roblox.com/games/{m.group(1)}"}
    if "roblox.com/share" in ref:
        return {"kind": "roblox_share", "query": ref, "url": ref}
    if re.fullmatch(r"\d{4,15}", ref):
        return {"kind": "roblox", "place_id": ref, "query": ref, "url": f"https://www.roblox.com/games/{ref}"}
    if re.match(r"https?://", ref, re.I):
        video = bool(re.search(r"(youtube\.com|youtu\.be|tiktok\.com|twitch\.tv|vimeo\.com|medal\.tv)", ref, re.I))
        return {"kind": "video" if video else "web", "url": ref, "query": ref}
    return {"kind": "name", "query": ref[:120]}


def _norm(s):
    return re.findall(r"[a-z0-9]+", (s or "").lower())


def names_match(query, name):
    """does the Roblox game the search found look like the game the user typed?
    'exact' = same words, 'close' = every typed word is in the found name (could still be a copy), '' = different game"""
    q, n = _norm(query), _norm(name)
    if not q or not n:
        return ""
    if q == n or "".join(q) == "".join(n):
        return "exact"
    words = {w for w in q if len(w) > 1 or w.isdigit()}
    if words and words <= set(n) and len(n) <= len(q) + 4:
        return "close"
    import difflib
    return "close" if difflib.SequenceMatcher(None, " ".join(q), " ".join(n)).ratio() >= 0.85 else ""


def slug(s, n=60):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n] or "game"


def run_rbx_research(query, out_dir: Path, timeout=120):
    """runs the vendored tool; returns (raw dict, details text, folder). Raises ResearchError with its own message."""
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        p = subprocess.run([sys.executable, str(VENDOR / "rbx_research.py"), "game", query, "--out", str(out_dir)],
                           capture_output=True, text=True, timeout=timeout, cwd=str(out_dir),
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        raise ResearchError("Roblox's public data took too long to answer.") from e
    if p.returncode != 0:
        msg = (p.stderr or p.stdout or "").strip().splitlines()
        raise ResearchError((msg[-1] if msg else "rbx-research failed")[:300])
    raws = sorted(out_dir.glob("*/raw.json"), key=lambda f: f.stat().st_mtime)
    if not raws:
        raise ResearchError("rbx-research finished but saved no data")
    folder = raws[-1].parent
    raw = json.loads(raws[-1].read_text(encoding="utf-8"))
    details = (folder / "details.txt").read_text(encoding="utf-8", errors="replace") if (folder / "details.txt").is_file() else ""
    return raw, details, folder


def run_devforum(question, timeout=60, n=5):
    try:
        p = subprocess.run([sys.executable, str(VENDOR / "devforum.py"), "search", question[:200], "-n", str(n)],
                           capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return ""
    return p.stdout.strip()[:3000] if p.returncode == 0 else ""


def facts_from_raw(raw):
    """the public, checkable numbers (all 'observed' with the date they were read)"""
    g = raw.get("game") or {}
    v = raw.get("votes") or {}
    up, down = v.get("upVotes") or 0, v.get("downVotes") or 0
    passes = [{"name": p.get("name") or p.get("displayName"), "price": p.get("price")}
              for p in raw.get("passes", []) if p.get("isForSale") and p.get("price")]
    products = [{"name": p.get("Name") or p.get("name"), "price": p.get("PriceInRobux")}
                for p in raw.get("products", []) if p.get("IsForSale") and p.get("PriceInRobux")]
    badges = [{"name": b.get("name"), "awarded": (b.get("statistics") or {}).get("awardedCount"),
               "win_rate": (b.get("statistics") or {}).get("winRatePercentage")} for b in raw.get("badges", [])]
    return {
        "name": g.get("name"), "universe_id": g.get("id"), "root_place_id": g.get("rootPlaceId"),
        "creator": (g.get("creator") or {}).get("name"), "genre": g.get("genre_l1") or g.get("genre"),
        "created": g.get("created"), "updated": g.get("updated"), "playing": g.get("playing"), "visits": g.get("visits"),
        "favorites": g.get("favoritedCount"), "max_players": g.get("maxPlayers"),
        "like_pct": round(100 * up / (up + down), 1) if up + down else None,
        "description": (g.get("description") or "")[:1500],
        "passes": passes[:40], "products": products[:40], "badges": badges[:25],
        "age_rating": raw.get("age") if isinstance(raw.get("age"), (str, dict)) else None,
    }


def brief_from_facts(f, details=""):
    if not f:
        return "(no public Roblox data)"
    lines = [f"name: {f['name']}  (universe {f['universe_id']}, place {f['root_place_id']}) by {f['creator']}",
             f"genre: {f['genre']} · players now: {f['playing']} · visits: {f['visits']} · favorites: {f['favorites']} · "
             f"likes: {f['like_pct']}% · max players/server: {f['max_players']}",
             f"created {str(f['created'])[:10]} · last update {str(f['updated'])[:10]}",
             "game passes: " + (", ".join(f"{p['name']} {p['price']}R" for p in f["passes"][:20]) or "none for sale"),
             "developer products: " + (", ".join(f"{p['name']} {p['price']}R" for p in f["products"][:20]) or "none for sale"),
             "badges (win rate % = share of players who got it): " + (", ".join(
                 f"{b['name']} {b['win_rate']}%" for b in f["badges"][:15] if b.get("win_rate") is not None) or "n/a"),
             "description: " + (f["description"] or "").replace("\n", " ")[:900]]
    return "\n".join(lines)


JSON_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.S)


def parse_scout_answer(text):
    """the Scout ends with one ```json block. Returns (dict, problems). Never raises."""
    problems = []
    m = None
    for m in JSON_RE.finditer(text or ""):
        pass
    if not m:
        return None, ["no JSON block found"]
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        return None, [f"JSON didn't parse: {e}"]
    if not isinstance(data, dict):
        return None, ["JSON wasn't an object"]
    out = {"report": data.get("report") if isinstance(data.get("report"), dict) else {},
           "findings": [x for x in data.get("findings", []) if isinstance(x, dict) and x.get("title")][:60],
           "mechanics": [x for x in data.get("mechanics", []) if isinstance(x, dict) and x.get("title")][:20],
           "unknowns": [str(x)[:300] for x in data.get("unknowns", []) if x][:30],
           "sources": [x for x in data.get("sources", []) if isinstance(x, (dict, str))][:40]}
    if not out["report"].get("summary"):
        problems.append("report has no summary")
    return out, problems


ANSWER_FORMAT = """End your reply with ONE ```json block, exactly this shape (no comments):
{
 "report": {"title": "...", "summary": "3-5 sentences", "body": "markdown: core loop, first five minutes, and every area you covered"},
 "findings": [{"category": "<one of the categories>", "title": "...", "summary": "...", "status": "observed|inferred",
               "evidence": "where you saw it: link + timestamp/frame, or 'public data'", "sources": ["https://..."]}],
 "mechanics": [{"title": "theme-free name", "category": "...", "problem": "...", "applicability": "...",
                "logic": "original pseudocode", "parameters": "...", "failure_modes": "...", "security": "...",
                "tests": "...", "adaptation": "how to use it in a different genre", "status": "inferred"}],
 "unknowns": ["things you could not see or verify (exact odds, private metrics, server code)"],
 "sources": [{"url": "https://...", "title": "...", "grade": "O|M|V|C"}]
}"""


def _num(s):
    s = (s or "").strip().upper().replace(",", "")
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}.get(s[-1:], 1)
    try:
        return int(float(s.rstrip("KMB")) * mult)
    except ValueError:
        return None


def parse_chart_rows(text):
    """rows printed by `rbx_research.py charts`: '  1. Name | 1.3M now | 97% | Genre | ... | u123 p456'"""
    rows = []
    for line in text.splitlines():
        m = re.match(r"\s*(\d+)\.\s+(.+?)\s*\|\s*([0-9.,]+[KMB]?|\?|-)\s+now\s*\|(.*)\bu(\d+) p(\d+)", line)
        if not m:
            continue
        parts = [x.strip() for x in m.group(4).split("|")]
        rows.append({"rank": int(m.group(1)), "name": m.group(2).strip(), "ccu": _num(m.group(3)),
                     "genre": parts[1] if len(parts) > 1 else "", "universe_id": int(m.group(5)), "place_id": int(m.group(6)),
                     "url": f"https://www.roblox.com/games/{m.group(6)}"})
    return rows


def top_charts(n=40, timeout=120):
    """the Roblox charts' 'top playing now' list, read live (no AI)"""
    try:
        p = subprocess.run([sys.executable, str(VENDOR / "rbx_research.py"), "charts", "--sort", "top-playing-now", "-n", str(n)],
                           capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        raise ResearchError("Roblox's charts took too long to answer.") from e
    if p.returncode != 0:
        msg = (p.stderr or p.stdout or "").strip().splitlines()
        raise ResearchError((msg[-1] if msg else "charts failed")[:300])
    rows = parse_chart_rows(p.stdout)
    if not rows:
        raise ResearchError("Roblox's charts returned no games")
    return rows
