"""roblox-ai reference library (github.com/isaiahagi/roblox-ai): 12k Roblox UI/VFX/thumbnail/animation
reference images and 2,210 CC0 sound effects, kept OUTSIDE the repo in library/roblox-ai (about 1 GB).

Safety: we download one commit we checked (PIN) - never "whatever is on main today" - and before anything is
used, verify() checks every file really is the image/sound/video its name says. The library's own Python tools
are never run; searching is done here.

Rights: images are references only (look, don't copy). Only sfx/cc0-audio is free to put in a game (CC0).
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

REPO = "https://github.com/isaiahagi/roblox-ai"
PIN = "ff9640efb4667213666af75f68e57cd5b65c07b6"   # audited 2026-12-03: no network/exec code, all media real
COLLECTIONS = ["ui-styles", "previews", "visual-refs", "style-refs", "game-refs", "thumbnails", "logos", "vfx",
               "animations", "cutscenes", "motion-references", "roblox-docs", "sfx", "model-refs"]
KINDS = {".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image", ".gif": "image", ".mp3": "audio", ".mp4": "video"}
CC0_AUDIO = "sfx/cc0-audio/"
OK_OTHER = {"README.md", ".gitignore", ".gitattributes"}   # plain files we allow but never use
CODE_DIRS = ("tools/", "skill/", ".github/")              # their code: allowed on disk, never executed by us
STOP = {"the", "a", "of", "and", "ui", "user", "interface", "png", "jpg", "webp", "mp3", "wav", "ref", "refs", "img", "image"}


def default_root(root_dir: Path, config: dict) -> Path:
    return Path(config.get("roblox_refs_root") or (root_dir / "library" / "roblox-ai")).expanduser()


def sniff(f: Path) -> str:
    """what the file REALLY is, from its first bytes"""
    try:
        with open(f, "rb") as fh:
            h = fh.read(16)
    except OSError:
        return "?"
    if h.startswith(b"\x89PNG"):
        return "png"
    if h[:3] == b"\xff\xd8\xff":
        return "jpg"
    if h[:4] == b"GIF8":
        return "gif"
    if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
        return "webp"
    if h[:3] == b"ID3" or (len(h) > 1 and h[0] == 0xFF and h[1] & 0xE0 == 0xE0):
        return "mp3"
    if h[4:8] == b"ftyp":
        return "mp4"
    return "?"


SNIFF_OK = {".png": {"png"}, ".jpg": {"jpg"}, ".jpeg": {"jpg"}, ".gif": {"gif"}, ".webp": {"webp"},
            ".mp3": {"mp3"}, ".mp4": {"mp4"}}


def verify(root: Path, limit_bad=40):
    """every file must be real media (checked by content) or one of the few known text/code files.
    -> {"ok", "files", "bad": [(path, why)]}"""
    bad, n = [], 0
    for folder, subs, files in os.walk(root):
        subs[:] = [s for s in subs if s != ".git"]
        for name in files:
            f = Path(folder) / name
            rel = f.relative_to(root).as_posix()
            n += 1
            if f.is_symlink():
                bad.append((rel, "link"))
                continue
            if rel in OK_OTHER or rel.startswith(CODE_DIRS):
                continue
            ext = f.suffix.lower()
            if ext not in SNIFF_OK:
                bad.append((rel, "unexpected file type"))
            elif sniff(f) not in SNIFF_OK[ext]:
                bad.append((rel, f"says {ext} but is {sniff(f)}"))
            if len(bad) >= limit_bad:
                return {"ok": False, "files": n, "bad": bad}
    return {"ok": not bad, "files": n, "bad": bad}


def git(args, cwd=None, run=subprocess.run, timeout=3600):
    r = run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "git failed").strip()[-300:])
    return r.stdout.strip()


def current(root: Path, run=subprocess.run):
    """commit the library is on, or None"""
    if not (root / ".git").exists():
        return None
    try:
        return git(["rev-parse", "HEAD"], cwd=root, run=run, timeout=30)
    except Exception:
        return None


def install(root: Path, run=subprocess.run):
    """download (or move to) exactly PIN. Shallow: only that one commit, ~1 GB."""
    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").exists():
        if any(root.iterdir()):
            raise RuntimeError(f"{root} isn't empty and isn't a roblox-ai download; pick another folder (roblox_refs_root).")
        git(["init", "-q"], cwd=root, run=run)
        git(["remote", "add", "origin", REPO], cwd=root, run=run)
    git(["config", "core.longpaths", "true"], cwd=root, run=run)      # Windows: some paths are long
    git(["config", "core.symlinks", "false"], cwd=root, run=run)      # never create links from the download
    git(["fetch", "-q", "--depth", "1", "origin", PIN], cwd=root, run=run)
    git(["checkout", "-q", "--force", PIN], cwd=root, run=run)
    git(["clean", "-qfdx"], cwd=root, run=run)                       # drop anything that isn't part of PIN
    return current(root, run=run)


def words(rel: str):
    out = []
    for w in re.split(r"[\\/_\-.\s]+", rel.lower()):
        w = re.sub(r"\d+", "", w)
        if len(w) < 2 or w in STOP or re.fullmatch(r"[a-f]{6,}", w):   # drop ids/hashes
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def build_index(root: Path):
    items = []
    for col in COLLECTIONS:
        base = root / col
        if not base.is_dir():
            continue
        for folder, subs, files in os.walk(base):
            subs[:] = sorted(s for s in subs if not s.startswith("."))
            for name in sorted(files):
                kind = KINDS.get(Path(name).suffix.lower())
                if not kind:
                    continue
                rel = (Path(folder) / name).relative_to(root).as_posix()
                items.append({"p": rel, "c": col, "k": kind, "w": " ".join(dict.fromkeys(words(rel)))})
    return items


def load_index(root: Path, cache: Path, pin=None):
    """cached by commit, so a 14k-file walk only happens after an install/update"""
    pin = pin or current(root) or "none"
    try:
        data = json.loads(cache.read_text())
        if data.get("pin") == pin and data.get("root") == str(root):
            return data["items"]
    except (OSError, ValueError, KeyError):
        pass
    items = build_index(root)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"pin": pin, "root": str(root), "items": items}))
    return items


SYN = {"hud": ["hud", "health", "bar"], "shop": ["shop", "store", "buy"], "button": ["button", "btn"],
       "pet": ["pet", "egg", "hatch"], "click": ["click", "press", "tap"], "coin": ["coin", "cash", "money"],
       "inventory": ["inventory", "backpack", "item"], "thumbnail": ["thumbnail", "cover"], "sword": ["sword", "slash"]}


def search(items, query, kind=None, collection=None, limit=20):
    q = words(query)
    if not q:
        return []
    groups = [set(SYN.get(w, [w])) for w in q]
    scored = []
    for it in items:
        if kind and it["k"] != kind:
            continue
        if collection and it["c"] != collection:
            continue
        ws = it["w"].split()
        score = 0
        for g in groups:
            if g & set(ws):
                score += 3
            elif any(any(w.startswith(x) or x in w for x in g if len(x) > 3) for w in ws):
                score += 1
        if score:
            score += 1 if it["c"] in ("ui-styles", "visual-refs", "style-refs", "model-refs") else 0   # curated > bulk
            score += it.get("ok", 0)                                                     # approved by the owner > curated
            scored.append((-score, it["p"], it))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [dict(t[2], cc0=t[2]["p"].startswith((CC0_AUDIO, "models/"))) for t in scored[:limit]]


def best_approved(items, query, areas, k=2):
    """the owner's approved pictures for this kind of work, closest to the query first, then his favourites"""
    q = set(words(query))
    q |= {x for w in q for x in SYN.get(w, [])}
    ok = [i for i in items if i.get("ok") and i.get("area") in areas and i["k"] == "image"]
    return sorted(ok, key=lambda i: (-len(q & set(i["w"].split())), -i["ok"], i["p"]))[:k]


def safe_file(root: Path, rel: str):
    """a library media file by relative path, or None (no ../, no code, no links)"""
    rel = str(rel or "").replace("\\", "/").lstrip("/")
    if not rel or ".." in rel.split("/") or Path(rel).suffix.lower() not in KINDS or rel.split("/")[0] not in COLLECTIONS:
        return None
    f = (root / rel)
    try:
        f.resolve().relative_to(root.resolve())
    except ValueError:
        return None
    return f if f.is_file() and not f.is_symlink() else None


def stats(items):
    out = {}
    for it in items:
        out.setdefault(it["c"], 0)
        out[it["c"]] += 1
    return out


def copy_to(src: Path, dest_dir: Path, stem: str = ""):
    dest_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9_-]", "", stem) or re.sub(r"[^A-Za-z0-9_-]", "", src.stem)[:60]
    dest = dest_dir / (stem + src.suffix.lower())
    shutil.copyfile(src, dest)
    return dest
