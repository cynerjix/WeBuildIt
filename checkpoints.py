"""Local snapshots of the Rojo source and saved workspace-root place files."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile


GAME_DIRS = ("src", "tests", "installers", "models")


def save_checkpoint(workspace: Path, destination: Path, build=True):
    if destination.is_file():
        return  # A resumed phase keeps its original starting point.
    source = workspace / "src"
    if source.is_symlink() or not source.is_dir():
        raise ValueError("workspace/src must be a local directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=destination.parent)
    os.close(fd)
    try:
        with ZipFile(tmp, "w", ZIP_DEFLATED) as archive:
            places = [p for p in workspace.iterdir() if p.suffix.lower() in {".rbxl", ".rbxlx"}
                      and p.name != ".village-build.rbxl"]
            paths = list(places)
            for folder in GAME_DIRS:
                tree = workspace / folder
                if tree.is_dir():
                    paths.extend([tree, *sorted(tree.rglob("*"))])
            for path in paths:
                if path.is_symlink():
                    raise ValueError(f"Cannot snapshot symbolic link: {path.name}")
                archive.write(path, path.relative_to(workspace))
            if build and not places and shutil.which("rojo") and (workspace / "default.project.json").is_file():
                with tempfile.TemporaryDirectory() as build:
                    place = Path(build) / "VillageSourceBuild.rbxl"
                    subprocess.run(["rojo", "build", "default.project.json", "-o", str(place)],
                                   cwd=workspace, check=True, timeout=90, capture_output=True)
                    archive.write(place, place.name)
        os.replace(tmp, destination)
    finally:
        Path(tmp).unlink(missing_ok=True)


def commit_checkpoint(archive, key):
    """A private host repository keeps snapshots independent of the game's Git index."""
    repo = archive.parent / "source-history"
    repo.mkdir(exist_ok=True)

    def git(*args, check=True):
        return subprocess.run(["git", "-c", "user.name=Village", "-c", "user.email=village@localhost",
                               "-c", "commit.gpgsign=false", *args], cwd=repo, check=check,
                              capture_output=True, text=True, timeout=60)

    git("init", "-q")
    if git("rev-parse", "--verify", "refs/tags/" + key, check=False).returncode == 0:
        return
    shutil.rmtree(repo / "src", ignore_errors=True)
    with ZipFile(archive) as z:
        z.extractall(repo, [n for n in z.namelist() if n.startswith("src/")])
    git("add", "-A", "-f", "--", "src")
    git("commit", "--allow-empty", "-qm", "Phase save " + key)
    git("tag", key)


def restore_checkpoint(workspace, archive):
    """Swap staged files with rollback copies, retaining an independent pre-undo ZIP."""
    key = uuid4().hex
    save_checkpoint(workspace, archive.parent / (key + ".zip"))
    stage = Path(tempfile.mkdtemp(dir=workspace.parent))
    moved, installed = [], []
    try:
        with ZipFile(archive) as z:
            for n in z.namelist():
                path = Path(n)
                if (path.is_absolute() or ".." in path.parts or "\\" in n or ":" in n or
                    not (any(n.startswith(d + "/") for d in GAME_DIRS) or (len(path.parts) == 1 and path.suffix.lower() in {".rbxl", ".rbxlx"}))):
                    raise ValueError("Invalid phase save")
            z.extractall(stage / "new")
        new = stage / "new"
        if not (new / "src").is_dir():
            raise ValueError("Phase save has no source tree")
        (stage / "old").mkdir()
        for file in list(new.iterdir()):
            target = workspace / file.name
            if target.exists():
                target.rename(stage / "old" / file.name)
                moved.append(target)
            file.rename(target)
            installed.append(target)
    except BaseException:
        for target in reversed(installed):
            target.rename(new / target.name)
        for target in reversed(moved):
            (stage / "old" / target.name).rename(target)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return key


# ---------- per-job save points (Undo on a job card) ----------
JOB_ID = re.compile(r"J[0-9a-f]{10}")


def job_folder(root: Path, workspace: Path):
    """one folder per game, so an Undo can never restore another game's files"""
    return Path(root) / "checkpoints" / "jobs" / Path(workspace).name


def save_job_point(root, workspace, job_id, keep=40):
    """zip src/tests/installers/models + any saved .rbxl/.rbxlx before a job that can change the game.
    No rojo build here (too slow for every job). Keeps the newest `keep` saves."""
    if not JOB_ID.fullmatch(job_id):
        raise ValueError("bad job id")
    folder = job_folder(root, workspace)
    dest = folder / (job_id + ".zip")
    save_checkpoint(Path(workspace), dest, build=False)
    saves = sorted((p for p in folder.glob("J*.zip") if JOB_ID.fullmatch(p.stem)), key=lambda p: p.stat().st_mtime)
    for old in saves[:-keep]:
        old.unlink(missing_ok=True)
        old.with_suffix(".json").unlink(missing_ok=True)
    return dest


def has_place_file(archive):
    with ZipFile(archive) as z:
        return any("/" not in n and n.lower().endswith((".rbxl", ".rbxlx")) for n in z.namelist())


def _game_files(workspace):
    """{path: sha256} of everything a save point holds"""
    ws, out = Path(workspace), {}
    paths = [p for p in ws.iterdir() if p.suffix.lower() in {".rbxl", ".rbxlx"} and p.name != ".village-build.rbxl"]
    for d in GAME_DIRS:
        if (ws / d).is_dir():
            paths += (ws / d).rglob("*")
    for p in paths:
        if p.is_file() and not p.is_symlink():
            out[p.relative_to(ws).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _is_place(rel):
    return "/" not in rel and rel.lower().endswith((".rbxl", ".rbxlx"))


def finish_job_point(root, workspace, job_id, lane=None, others=()):
    """right after a job: note which files IT changed and how it left them. lane = where this helper may write,
    others = files somebody else wrote while it ran (those are theirs)"""
    archive = job_folder(root, workspace) / (job_id + ".zip")
    if not JOB_ID.fullmatch(job_id or "") or not archive.is_file():
        return {}
    with ZipFile(archive) as z:
        before = {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.endswith("/")}
    after, others = _game_files(workspace), set(others)
    mine = {}
    for rel in before.keys() | after.keys():
        if before.get(rel) == after.get(rel) or rel in others:
            continue
        if lane is not None and not _is_place(rel) and not any(rel == w or (w.endswith("/") and rel.startswith(w)) for w in lane):
            continue
        mine[rel] = after.get(rel)
    note = archive.with_suffix(".json")
    tmp = note.with_suffix(".tmp")
    tmp.write_text(json.dumps(mine), encoding="utf-8")
    os.replace(tmp, note)
    return mine


def undo_job(root, workspace, job_id):
    """take back only what this job changed. returns (backup key, was a place file put back, files put back).
    Refuses, and touches nothing, when somebody changed one of those files again afterwards"""
    if not JOB_ID.fullmatch(job_id or ""):
        raise ValueError("bad job id")
    ws, folder = Path(workspace), job_folder(root, workspace)
    archive = folder / (job_id + ".zip")
    if not archive.is_file():
        raise ValueError("No save point for that job (too old, or from another game)")
    note = archive.with_suffix(".json")
    if not note.is_file():      # saved by an older version, or the app stopped during the job: we don't know which files were its own
        newest = max(folder.glob("J*.zip"), key=lambda p: p.stat().st_mtime)
        if newest != archive:
            raise ValueError("This job is from before the app noted which files a job changes, and there is newer work. "
                             "Undoing it would wipe that too, so nothing was changed")
        return restore_checkpoint(ws, archive), has_place_file(archive), []
    mine = json.loads(note.read_text(encoding="utf-8"))
    now = _game_files(ws)
    if not mine:
        raise ValueError("That job didn't change any game files, so there is nothing to undo")
    # a place file saved again from Studio is newer than the job: leave it, and still undo the code
    todo = {r: h for r, h in mine.items() if not (_is_place(r) and now.get(r) != h)}
    newer = sorted(r for r, h in todo.items() if now.get(r) != h)
    if newer:
        raise ValueError(f"{', '.join(newer[:3])}{' and more' if len(newer) > 3 else ''} changed again after this job. Undoing would lose that newer work, "
                         "so nothing was changed. Undo the newer job first")
    backup = uuid4().hex
    save_checkpoint(ws, archive.parent.parent.parent / (backup + ".zip"), build=False)
    done = []
    with ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=ws.parent) as tmp:
        names = set(z.namelist())
        try:
            for i, rel in enumerate(sorted(todo)):
                target, keep = ws / rel, Path(tmp) / f"old{i}"
                if any(q.is_symlink() for q in [target, *target.parents] if q != ws and ws in q.parents):
                    raise ValueError(f"{rel} is a link, so it can't be put back safely")
                if target.exists():
                    os.replace(target, keep)
                done.append((target, keep))
                if rel in names:
                    fresh = Path(tmp) / f"new{i}"
                    fresh.write_bytes(z.read(rel))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(fresh, target)
        except BaseException:
            for target, keep in reversed(done):
                target.unlink(missing_ok=True)
                if keep.exists():
                    os.replace(keep, target)
            raise
    note.unlink(missing_ok=True)       # undone once is undone: a second press must not touch newer work
    archive.unlink(missing_ok=True)
    return backup, any(_is_place(r) for r in todo), sorted(todo)
