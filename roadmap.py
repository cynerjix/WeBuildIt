"""Plan templates and helper-specific views used by the village."""
import asyncio
import difflib
import re
import shutil
from zipfile import ZipFile
from checkpoints import GAME_DIRS

GENRES = {
    "Simulator": ("Earn a resource, buy a multiplier, and unlock a second zone.", "Daylight", "Balance the first upgrade so the player can buy it within one minute."),
    "Tycoon": ("Claim a plot, collect income, and buy the first production upgrade.", "Daylight", "Test plot ownership and the income collection loop with two players."),
    "Obby": ("Clear three obstacles, activate a checkpoint, and retry from that checkpoint.", "Sunset", "Test checkpoint respawning and every jump on a phone."),
    "Tower defense": ("Place a tower, defend three waves, then upgrade between waves.", "Moonlight", "Check wave pacing, targeting and the first tower upgrade."),
    "Horror": ("Find a clue, evade a threat, unlock the exit and escape.", "Moonlight", "Check that clues and safe routes stay readable in darkness."),
}

ROLE_VIEWS = {
    "librarian": ("Library", ["library/*.md", "research/*/GAME.md", "research/*.md"]),
    "planner": ("Roadmap", ["plan.md"]), "artist": ("Style", ["design/style-guide.md", "blueprints/*.md"]),
    "critic": ("Reviews", ["reports/*critic*.md", "reports/*review*.md"]), "director": ("Decisions", ["debates/*.md", "reports/*.md"]),
    "modeler": ("Models", ["blueprints/*.md"]), "scripter": ("Systems", ["../src/server/services/*.luau", "../src/shared/networking/*.luau"]),
    "ui": ("Screens", ["../src/client/controllers/*UI*.luau"]), "vfx": ("Effects", ["../src/client/controllers/*Fx*.luau"]),
    "bugtester": ("Bugs", ["bugs.md"]), "playtester": ("Playtests", ["playtests/*.md", "design/first-minute.md"]),
    "scout": ("Research", ["research/*.md"]), "gamepass": ("Store", ["../src/shared/config/Items.luau", "monetization.md"]),
    "sound": ("Sounds", ["sounds.md"]), "cinematic": ("Shots", ["trailer.md"]), "economy": ("Economy chart", ["economy.md"]),
    "security": ("Security", ["reports/*security*.md", "bugs.md"]),
}


def template_tasks(genre, lighting):
    loop, _, test = GENRES[genre]
    return [
        {"phase": 1, "agent": "artist", "task": f"Update vault/design/style-guide.md for {genre}. Specify palette, contrast and the {lighting} lighting preset."},
        {"phase": 2, "agent": "modeler", "task": f"Block out the smallest playable space for this loop: {loop} Apply Shared.LightingPresets.apply('{lighting}') after checking the style guide."},
        {"phase": 2, "agent": "scripter", "task": f"Implement the server-side loop: {loop} Use playerdata/Ledger for currency and receipts; extend tests/game_logic.luau for new logic."},
        {"phase": 3, "agent": "ui", "task": f"Show one clear goal, progress and success feedback for this loop: {loop}"},
        {"phase": 4, "agent": "playtester", "task": test}]


ASSERT_RE = re.compile(r"\bassert\s*\(")


def test_snapshot(workspace):
    """tests/*.luau -> how many assert( calls each has (comments ignored). Taken before a job to catch tampering."""
    out = {}
    for f in sorted((workspace / "tests").glob("*.luau")):
        try:
            src = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        src = re.sub(r"--\[(=*)\[.*?\]\1\]", "", src, flags=re.S)
        src = re.sub(r"--[^\n]*", "", src)
        out[f.name] = len(ASSERT_RE.findall(src))
    return out


def tamper_check(before, after):
    """a builder may add tests, never delete a test file or drop asserts to make the gate pass"""
    if before is None:
        return ""
    gone = sorted(set(before) - set(after))
    if gone:
        return "test file(s) deleted: " + ", ".join(gone) + ". Put them back; only the Bug Tester/Security change tests."
    fewer = [f"{n} ({before[n]} -> {after[n]} asserts)" for n in sorted(before) if after.get(n, 0) < before[n]]
    if fewer:
        return "assertions removed from " + ", ".join(fewer) + ". Fix the code, not the tests."
    return ""


async def logic_gate(workspace):
    binary = shutil.which("luau")
    if not binary:
        return "Luau CLI missing. Install the workspace toolchain with rokit install and retry."
    tests = sorted((workspace / "tests").glob("*.luau"))
    if workspace / "tests/game_logic.luau" not in tests:
        return "Required tests/game_logic.luau is missing."
    for script in tests:
        proc = await asyncio.create_subprocess_exec(binary, str(script), cwd=workspace,
                                                   stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            output, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return f"{script.name} timed out"
        if proc.returncode:
            return f"{script.name}: {output.decode(errors='replace')[-900:]}"
    return ""


def lane_diff(workspace, archive, lanes):
    if not archive or not archive.is_file():
        return ""
    with ZipFile(archive) as z:
        live = {p.relative_to(workspace).as_posix(): p for folder in GAME_DIRS for p in (workspace / folder).rglob("*")
                if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(workspace.resolve())}
        saved = {n for n in z.namelist() if any(n.startswith(d + "/") for d in GAME_DIRS) and not n.endswith("/")}
        chunks = []
        for name in sorted(set(live) | saved):
            if not any(name == lane.rstrip("/") or name.startswith(lane.rstrip("/") + "/") for lane in lanes):
                continue
            old = z.read(name) if name in saved else b""
            new = live[name].read_bytes() if name in live else b""
            if old != new:
                patch = difflib.unified_diff(old.decode(errors="replace").splitlines(), new.decode(errors="replace").splitlines(),
                                             "before/" + name, "current/" + name, lineterm="")
                chunks.append("\n".join(patch))
            if sum(map(len, chunks)) > 20000:
                break
        return "\n".join(chunks)[:20000]


def role_data(aid, vault):
    label, patterns = ROLE_VIEWS[aid]
    docs = []
    for pattern in patterns:
        for f in sorted(vault.glob(pattern), reverse=True)[:8]:
            if f.is_file() and f.resolve().is_relative_to(vault.parent.resolve()):
                docs.append({"name": f.name, "text": f.read_text(errors="replace")[:3500]})
    prices = {}
    if aid == "economy":
        items = vault.parent / "src/shared/config/Items.luau"
        if items.is_file():
            prices = {k: int(v) for k,v in re.findall(r'(\w+)\s*=\s*\{[^{}]*?price\s*=\s*(\d+)', items.read_text())}
    return {"label": label, "docs": docs, "prices": prices}
