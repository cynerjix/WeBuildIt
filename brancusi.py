"""Brancusi (github.com/6xvl/brancusi): a Blender modelling skill the owner can install on his own PC.

Its license lets you use it and sell what you make with it, but not pass the skill on. So the app only ships a list of file
names and checksums (library/brancusi.json); the button downloads the files from the author's GitHub into knowledge/addons/,
which is never committed, copied into a game or sent to friends. Each PC installs its own.

Helpers can't use a command line. run() is the one way the Modeler can use it: fixed steps, only scripts in its own model
folder, checked before they start, no keys in the environment, one at a time, with a time limit.
"""
import ast
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import cloud
import skillscan

LIST = Path(__file__).resolve().parent / "library" / "brancusi.json"
MIN_BLENDER = (5, 0)
STEPS = {"shape": "model.py without textures, seconds", "build": "model.py with the bake", "paint": "paint.py", "audit": "pass or fail checks",
         "look": "close-up pictures from all sides (close.png)", "export": "FBX for Roblox"}
FLAGS = re.compile(r"--(detail (light|normal|high)|explode|sheets|(jointed|skip|only|crisp) [\w,]{1,80}|show [\w:.,]{1,80}|hang (floor|wall|ceiling)|"
                   r"colors \w+=[0-9a-f]{6}(,\w+=[0-9a-f]{6}){0,15}|shots [a-z,]{1,40})|real|cartoon|retro|solid")
SAFE_IMPORTS = {"math", "random", "json", "colorsys", "itertools", "functools", "collections", "os", "sys", "numpy", "PIL", "bpy", "bmesh", "mathutils"}
OS_OK = {"path", "makedirs", "listdir"}
SYS_OK = {"path", "argv"}
BAD_NAMES = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint", "globals", "locals", "vars", "getattr", "setattr", "delattr"}
BAD_ATTRS = {"script", "url_open", "url_open_preset", "as_module", "driver_add", "driver_namespace", "app", "ctypeslib", "f2py", "tofile", "fromfile", "loads", "system", "popen", "open", "codecs", "builtins",
             "save_as_mainfile", "open_mainfile", "libraries"}
lock = threading.Lock()


class BrancusiError(Exception):
    pass


def listing():
    return json.loads(LIST.read_text(encoding="utf-8"))


def installed(folder):
    try:
        return (Path(folder) / ".commit").read_text().strip() == listing()["commit"]
    except OSError:
        return False


def install(folder, fetch=cloud.download):
    """every file from the author's GitHub at the version we checked; a changed file stops the install"""
    folder, li = Path(folder), listing()
    folder.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="brancusi-", dir=folder.parent))
    try:
        for path, blob in li["files"].items():
            data = fetch(f"{cloud.HOST}{li['repo']}/{li['commit']}/{path}")
            if cloud.blob_id(data) != blob:
                raise BrancusiError(f"{path} changed since it was checked, so nothing was installed.")
            f = tmp / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        bad = skillscan.scan_skill(tmp)
        if bad:
            raise BrancusiError(f"The safety check stopped it: {bad[0]['rule']} in {bad[0]['file']}.")
        (tmp / ".commit").write_text(li["commit"])
        shutil.rmtree(folder, ignore_errors=True)
        tmp.replace(folder)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return len(li["files"])


def find_blender(config=None):
    """(path, version) of the newest Blender on this PC, or ("", ())"""
    tries = [str((config or {}).get("blender_path") or ""), os.environ.get("BLENDER", ""), shutil.which("blender") or ""]
    for pat in (r"C:\Program Files\Blender Foundation\Blender *\blender.exe", r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
                "/Applications/Blender*.app/Contents/MacOS/Blender", "/snap/bin/blender"):
        tries += glob.glob(pat)
    best = ("", ())
    for p in dict.fromkeys(t for t in tries if t and Path(t).is_file()):
        try:
            out = subprocess.run([p, "--version"], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, errors="replace").stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        m = re.search(r"Blender (\d+)\.(\d+)", out)
        if m and (int(m[1]), int(m[2])) > best[1]:
            best = (p, (int(m[1]), int(m[2])))
    return best


def missing_python():
    from importlib.util import find_spec
    return [n for n, mod in (("numpy", "numpy"), ("pillow", "PIL")) if not find_spec(mod)]


def check_script(text, local=()):
    """why this script may not run, or "". Modelling needs shapes, numbers and pictures: no files, programs or internet"""
    try:
        t = ast.parse(text)
    except (SyntaxError, ValueError) as e:
        return f"it doesn't parse: {e}"
    ok = SAFE_IMPORTS | set(local)
    for n in ast.walk(t):
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or "."] if isinstance(n, ast.ImportFrom) else []
        for m in mods:
            if m.split(".")[0] not in ok:
                return f"line {n.lineno}: import {m} isn't allowed"
        if isinstance(n, ast.ImportFrom) and n.module in ("os", "sys") and any(a.name not in (OS_OK if n.module == "os" else SYS_OK) for a in n.names):
            return f"line {n.lineno}: use {n.module}.path instead of importing from {n.module}"
        if isinstance(n, ast.ImportFrom) and any(a.name in BAD_ATTRS for a in n.names):
            return f"line {n.lineno}: that import isn't allowed"
        if isinstance(n, (ast.Import, ast.ImportFrom)) and any(a.asname and a.name in ("os", "sys") for a in n.names):
            return f"line {n.lineno}: import os and sys under their own names"
        if isinstance(n, ast.Name) and (n.id in BAD_NAMES or (n.id.startswith("__") and n.id not in ("__file__", "__name__"))):
            return f"line {n.lineno}: {n.id} isn't allowed"
        if isinstance(n, ast.Attribute):
            who = n.value.id if isinstance(n.value, ast.Name) else ""
            if n.attr.startswith("_") or n.attr in BAD_ATTRS or (who == "os" and n.attr not in OS_OK) or (who == "sys" and n.attr not in SYS_OK):
                return f"line {n.lineno}: .{n.attr} isn't allowed"
            if n.attr in ("os", "sys", "subprocess", "shutil"):
                return f"line {n.lineno}: .{n.attr} isn't allowed"
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id in ("os", "sys"):
            return f"line {n.lineno}: don't rename {n.value.id}"
    return ""


def clean_env(skill, blender):
    keep = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "COMSPEC", "LANG", "LC_ALL",
            "DISPLAY", "LD_LIBRARY_PATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE"}
    e = {k: v for k, v in os.environ.items() if k.upper() in keep}
    return {**e, "BLENDER": blender, "PYTHONPATH": str(Path(skill) / "tools"), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}


def call(cmd, cwd, env, timeout):
    p = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", **({"start_new_session": True} if os.name != "nt" else {}))
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        raise BrancusiError(f"It took longer than {timeout // 60} minutes and was stopped. Use --detail light or fewer shapes.")
    return p.returncode, out


KEEP = re.compile(r"^(PASS|FAIL|RESULT|FORGE|EXPORT|VIEW|SHEET|FONT|TOPOLOGY|COST|SIZE|\s+at )|Error|error:|^  File .*(model|paint|layout|atlas|lay)\.py", re.M)


def short(out, bad):
    """only the lines that matter, so a helper doesn't pay for Blender's long log"""
    lines = [x[:300] for x in out.splitlines() if KEEP.search(x)]
    return "\n".join(lines[:40]) or (out[-1200:] if bad else "Done.")


def run(skill, game, name, step, flags="", blender="", timeout=600):
    """one step for vault/models/<name>/ -> text for the helper"""
    if step not in STEPS:
        raise BrancusiError("Steps: " + ", ".join(STEPS))
    if not re.fullmatch(r"[A-Za-z0-9][\w-]{0,39}", str(name or "")):
        raise BrancusiError("Give the model a simple name, like register.")
    root = (Path(game) / "vault" / "models").resolve()
    d = (root / name).resolve()
    if d.parent != root or not d.is_dir():
        raise BrancusiError(f"Write your scripts in vault/models/{name}/ first (model.py, paint.py, layout.py).")
    args = []
    for part in re.findall(r"--\w+(?: [^-\s]\S*)?|\S+", str(flags or "")):
        if not FLAGS.fullmatch(part):
            raise BrancusiError(f"Unknown option: {part[:60]}")
        args += part.split(" ")
    files = sorted(d.glob("*.py"))
    tools = {f.stem for f in (Path(skill) / "tools").glob("*.py")}
    clash = [f.name for f in files if f.stem in tools | SAFE_IMPORTS or f.is_symlink()]
    if clash:
        raise BrancusiError(f"Rename {clash[0]}: that name belongs to a tool.")
    if step in ("shape", "build", "paint"):
        for f in files:
            why = check_script(f.read_text(encoding="utf-8", errors="replace"), {x.stem for x in files} | tools)
            if why:
                raise BrancusiError(f"{f.name} may not run: {why}.")
    script = d / ("paint.py" if step == "paint" else "model.py")
    if step in ("shape", "build", "paint") and not script.is_file():
        raise BrancusiError(f"vault/models/{name}/{script.name} doesn't exist yet.")
    out, T = d / "out", Path(skill) / "tools"
    out.mkdir(exist_ok=True)
    if step in ("audit", "look", "export"):
        blends = sorted(out.glob("*.blend"), key=lambda f: f.stat().st_mtime)
        if not blends:
            raise BrancusiError("Nothing built yet: run shape or build first.")
        B = [blender, "-q", "-b", str(blends[-1]), "--disable-autoexec", "--python-exit-code", "3", "-P"]
        cmd = {"audit": B + [str(T / "audit.py"), "--", *args], "look": B + [str(T / "view.py"), "--", str(out / "look"), "--close", *args],
               "export": B + [str(T / "export.py"), "--", str(out / "roblox"), "--preset", "roblox", *args]}[step]
        if step == "look" and (out / "screen.png").is_file():
            cmd += ["--screen", f"Screen={out / 'screen.png'}"]
    elif step == "paint":
        cmd = [sys.executable, str(script), str(out)]
    else:
        cmd = [blender, "-q", "-b", "--factory-startup", "--python-exit-code", "3", "-P", str(script), "--", str(out), *(["--no-bake"] if step == "shape" else []), *args]
    if not lock.acquire(timeout=timeout):
        raise BrancusiError("Another model is still being built. Try again in a few minutes.")
    try:
        code, text = call(cmd, d, clean_env(skill, blender), timeout)
    finally:
        lock.release()
    new = {"look": "out/look/close.png", "export": "out/roblox/", "paint": "out/"}.get(step, "out/")
    head = "OK" if code == 0 else "NOT OK"
    tail = {"look": f"\nLook at it: Read vault/models/{name}/{new}", "export": "\nFBX: " + ", ".join(
        f"vault/models/{name}/out/roblox/{f.name}" for f in sorted((out / "roblox").glob("*.fbx"))) + ". Ask for the upload with request_asset(file=...)."}.get(step, "")
    return f"{head} ({step})\n{short(text, code != 0)}" + (tail if code == 0 else "")


def self_test(skill, blender):
    """build the author's crate and run its checks -> (ok, message). No bake, so it takes seconds"""
    with tempfile.TemporaryDirectory(prefix="brancusi-test-", ignore_cleanup_errors=True) as t:
        d = Path(t) / "vault" / "models" / "crate"
        d.mkdir(parents=True)
        shutil.copy(Path(skill) / "examples" / "crate.py", d / "model.py")
        r = run(skill, t, "crate", "shape", blender=blender, timeout=300)
        if not r.startswith("OK"):
            return False, f"Blender couldn't build the test crate: {r[:300]}"
        return True, "Works: Blender built the test crate."
