"""Find, score and add knowledge vaults from GitHub, from inside the app.

The Scout scores repos (tools/vault_score.py: text only, nothing from a repo is ever run) and suggests the good ones.
Only the owner's click adds one: its notes are cleaned, weak notes and copies dropped, and saved in knowledge/vaults/, next to the
notes that ship with the app. shelf.py searches both.
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import build_reference_shelf as builder  # noqa: E402
import vault_score  # noqa: E402

MIN_SCORE = 58
REPO = re.compile(r"[A-Za-z0-9][\w.-]{0,38}/[\w.-]{1,100}")
SKIP = r"(^|/)(\.|node_modules|_?templates?|assets?|tests?)/|(^|/)(README|CHANGELOG|CONTRIBUTING|CLAUDE|AGENTS|LICENSE|SECURITY)[^/]*$"


def clean_repo(text):
    """owner/name from a name or a GitHub link, or "" """
    t = re.sub(r"^https?://(www\.)?github\.com/", "", str(text or "").strip()).split("?")[0].split("#")[0]
    t = "/".join(t.strip("/").split("/")[:2])
    t = re.sub(r"\.git$", "", t)
    return t if REPO.fullmatch(t) else ""


def score(repo, fetch=vault_score.fetch):
    d = tempfile.mkdtemp(prefix="vault-")
    try:
        return {"repo": repo, **vault_score.score(vault_score.read_repo(fetch(repo, d)), vault_score.shelf_shingles(repo))}
    except Exception as e:
        return {"repo": repo, "score": -1, "verdict": "failed", "license": "?", "may_ship": False, "notes": 0, "danger": [],
                "why": [f"couldn't read it ({type(e).__name__})"]}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def line(r):
    s = f"{r['score']}/100 {r['verdict']}: {r['repo']} (license {r['license']}, {r['notes']} notes). " + "; ".join(r["why"])
    return s + (f" CHECK BY HAND: {r['danger'][0]}" if r["danger"] else "")


def load_index(folder):
    try:
        return json.loads((Path(folder) / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"sources": []}


def add(repo, folder, shipped, fetch=vault_score.fetch):
    """download, check again, keep the good notes. -> (ok, message)"""
    folder = Path(folder)
    d = tempfile.mkdtemp(prefix="vault-")
    try:
        src = fetch(repo, d)
        r = vault_score.score(vault_score.read_repo(src), vault_score.shelf_shingles(repo))
        if not r["may_ship"]:
            return False, f"{repo} has no license that allows this ({r['license']}), so it wasn't added."
        if r["score"] < MIN_SCORE:
            return False, f"{repo} scores {r['score']}/100, below the bar of {MIN_SCORE}, so it wasn't added."
        idx = load_index(folder)
        taken = {s["file"] for s in idx["sources"] + load_index(shipped)["sources"]}
        old = next((s for s in idx["sources"] if s["repo"].lower() == f"https://github.com/{repo}".lower()), None)
        if any(s["repo"].lower() == f"https://github.com/{repo}".lower() for s in load_index(shipped)["sources"]):
            return False, f"{repo} already ships with the app."
        base = "my" + (re.sub(r"[^a-z]", "", repo.split("/")[1].lower())[:12] or "vault")
        sid, n = base, 0
        while not old and f"{sid}.jsonl.gz" in taken:
            sid, n = base + chr(97 + n % 26) * (1 + n // 26), n + 1
        sid = old["file"].split(".")[0] if old else sid
        drops = {}
        docs = builder.vault_docs((sid, repo, repo, r["license"], "", r"", SKIP), src, drops, vault_score.shelf_shingles(repo))
        if len(docs) < 3:
            return False, f"Only {len(docs)} notes of {repo} were good enough and new, so it wasn't added."
        builder.write(sid, docs, folder)
        idx["sources"] = [s for s in idx["sources"] if s is not old] + [
            {"file": f"{sid}.jsonl.gz", "title": repo, "repo": f"https://github.com/{repo}", "license": r["license"],
             "commit": builder.commit(src), "official": False, "count": len(docs), "score": r["score"]}]
        save_index(folder, idx)
        left = sum(drops.values())
        return True, f"Added {len(docs)} notes from {repo}" + (f" and left out {left} weak or copied ones." if left else ".")
    except Exception as e:
        return False, f"Couldn't add {repo}: {str(e)[:140]}"
    finally:
        shutil.rmtree(d, ignore_errors=True)


def save_index(folder, idx):
    tmp = Path(folder) / "index.tmp"
    tmp.write_text(json.dumps(idx, indent=1) + "\n", encoding="utf-8")
    tmp.replace(Path(folder) / "index.json")


def remove(file, folder):
    folder = Path(folder)
    idx = load_index(folder)
    s = next((s for s in idx["sources"] if s["file"] == file), None)
    if not s:
        return False, "That vault isn't one you added."
    idx["sources"].remove(s)
    save_index(folder, idx)
    (folder / s["file"]).unlink(missing_ok=True)
    return True, f"Removed {s['title']}."
