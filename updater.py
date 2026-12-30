"""Update button: pulls the newest app files from your private GitHub repo.

How it works
- check(): asks GitHub for the newest commit on the branch (needs a read-only token for a private repo)
- apply(): downloads that commit as a zip, copies over ONLY app files, skips your stuff (PROTECTED),
  backs up every file it replaces into backups/<time>/, deletes files the old version had but the new one doesn't
- the starter model library lives in library/ so updates bring new models too (library/mine/ is yours, never touched)
- after apply the app exits with code 42 and start.bat starts it again
"""
import io
import json
import shutil
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
STATE_FILE = ROOT / ".update-state.json"
TOKEN_FILE = ROOT / ".update-token"
RESTART_CODE = 42
LAUNCHERS = {"start.bat", "start.sh"}

# never overwritten or deleted by an update (folders end with /)
PROTECTED = ["knowledge/", "config.json", "prefs.json", ".update-token", ".update-state.json", ".venv/", "__pycache__/", "workspace/", "games/",
             "games.json", "checkpoints/", "team/", "backups/", "library/mine/", ".git/", "start.bat.next", "start.sh.next"]


class UpdateError(Exception):
    pass


# app content inside protected folders that updates SHOULD refresh (helper skills/settings)
ALLOWED = ["workspace/.claude/"]


def is_protected(rel):
    rel = rel.replace("\\", "/")
    if any(rel.startswith(a) for a in ALLOWED):
        return "/__pycache__/" in "/" + rel
    for p in PROTECTED:
        if p.endswith("/"):
            if rel.startswith(p):
                return True
        elif rel == p:
            return True
    return "/__pycache__/" in "/" + rel   # python cache folders anywhere


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {}


def save_state(st):
    STATE_FILE.write_text(json.dumps(st, indent=1))


def get_token():
    try:
        return TOKEN_FILE.read_text().strip()
    except Exception:
        return ""


def set_token(tok):
    tok = (tok or "").strip()
    if tok and not (tok.startswith("github_pat_") or tok.startswith("ghp_")):
        raise UpdateError("That doesn't look like a GitHub token (they start with github_pat_ or ghp_).")
    if tok:
        TOKEN_FILE.write_text(tok)
    elif TOKEN_FILE.exists():
        TOKEN_FILE.unlink()


def gh(url, token, raw=False, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "RobloxAgentVillage-updater",
                                               "Accept": "application/vnd.github+json"})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise UpdateError("GitHub said no. The token is missing, expired, or can't read this repo.") from e
        if e.code == 404:
            raise UpdateError("Repo not found. Private repos look 'not found' without a working token.") from e
        raise UpdateError(f"GitHub error {e.code}.") from e
    except Exception as e:
        raise UpdateError(f"Couldn't reach GitHub ({str(e)[:100]}).") from e
    return data if raw else json.loads(data.decode())


def check(repo, branch="main", fetch=gh):
    """returns a status dict for the UI"""
    st = load_state()
    out = {"repo": repo, "current": st.get("sha", ""), "latest": "", "available": False, "error": "",
           "has_token": bool(get_token()), "checked": time.time(), "message": "", "date": ""}
    if not repo:
        out["error"] = "No update repo set (update_repo in config.json)."
        return out
    try:
        c = fetch(f"https://api.github.com/repos/{repo}/commits/{branch}", get_token())
    except UpdateError as e:
        out["error"] = str(e)
        return out
    out["latest"] = c.get("sha", "")
    out["message"] = ((c.get("commit") or {}).get("message") or "").split("\n")[0][:120]
    out["date"] = ((c.get("commit") or {}).get("committer") or {}).get("date", "")
    out["available"] = bool(out["latest"]) and out["latest"] != out["current"]
    return out


def files_in_zip(zbytes):
    """{relative path: bytes} from a GitHub zipball (strips the top folder)"""
    files = {}
    with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            parts = info.filename.split("/", 1)
            if len(parts) < 2 or not parts[1]:
                continue
            rel = parts[1]
            if ".." in rel.split("/") or rel.startswith("/"):
                continue   # no funny paths
            files[rel] = z.read(info)
    return files


def apply(repo, sha, fetch=gh, root=ROOT):
    """download commit sha and install it. returns a summary dict"""
    if not sha:
        raise UpdateError("Nothing to update to. Press Check first.")
    zbytes = fetch(f"https://api.github.com/repos/{repo}/zipball/{sha}", get_token(), raw=True, timeout=120)
    new = {k: v for k, v in files_in_zip(zbytes).items() if not is_protected(k)}
    if "app.py" not in new:
        raise UpdateError("The download doesn't look like the village app (no app.py). Nothing was changed.")

    st = load_state()
    old_list = set(st.get("files", []))
    backup = root / "backups" / time.strftime("%Y%m%d-%H%M%S")
    changed, added, removed = [], [], []

    def back_up(rel):
        src = root / rel
        if src.is_file():
            dst = backup / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    for rel, data in new.items():
        dst = root / rel
        if dst.is_file():
            if dst.read_bytes() == data:
                continue
            back_up(rel)
            changed.append(rel)
        else:
            added.append(rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel in LAUNCHERS:
            # the launcher is running right now and cmd/bash read it line by line, so never swap it in place:
            # leave start.bat.next and start.bat swaps it in itself on restart
            dst.with_name(dst.name + ".next").write_bytes(data)
            continue
        tmp = dst.with_name(dst.name + ".updating")
        tmp.write_bytes(data)
        tmp.replace(dst)

    # only delete files WE put there before (never random files of yours)
    for rel in sorted(old_list - set(new)):
        if is_protected(rel):
            continue
        p = root / rel
        if p.is_file():
            back_up(rel)
            p.unlink()
            removed.append(rel)

    st.update({"sha": sha, "files": sorted(new), "updated": time.time(), "repo": repo,
               "backup": backup.relative_to(root).as_posix() if (changed or removed) else ""})
    save_state(st)
    return {"sha": sha, "changed": changed, "added": added, "removed": removed, "backup": st["backup"]}
