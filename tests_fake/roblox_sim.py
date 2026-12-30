"""Runs our Studio scripts and UI kit in a pretend Roblox with the real Luau runtime (needs `luau` on PATH)."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HAVE = shutil.which("luau")


def lua(v):
    if isinstance(v, dict):
        return "{" + ",".join(f"[{lua(k)}]={lua(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "{" + ",".join(map(lua, v)) + "}"
    return json.dumps(v) if not isinstance(v, bool) else str(v).lower()


def long_string(s):
    n = 1
    while "]" + "=" * n + "]" in s:
        n += 1
    return "[" + "=" * n + "[\n" + s + "]" + "=" * n + "]"


def run(code, modules=()):
    """code runs after the pretend place is ready. modules: [(service, path, source)]. Returns what it printed; raises on any error"""
    api = json.loads((HERE / "roblox_api.json").read_text())
    parts = ["local API = " + lua({"classes": api["classes"], "enums": api["enums"]}), (HERE / "roblox_env.luau").read_text()]
    parts += [f"SIM.module(game:GetService({lua(svc)}), {lua(path)}, {long_string(src)})" for svc, path, src in modules]
    parts += [f"local main = assert(loadstring({long_string(code)}, '=test'))", "main()",
              "SIM.advance(30)", "assert(#SIM.errors == 0, table.concat(SIM.errors, '\\n'))"]
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "sim.luau"
        f.write_text("\n".join(parts), encoding="utf-8")
        r = subprocess.run([HAVE, str(f)], capture_output=True, text=True, timeout=60)
    if r.returncode or r.stderr.strip():
        raise AssertionError((r.stderr or r.stdout)[-1500:])
    return r.stdout


def kit(folder=ROOT / "workspace"):
    """the UI kit + style config as modules, in the places Rojo puts them"""
    out = [("ReplicatedStorage", "Shared/config/Style.luau", (folder / "src/shared/config/Style.luau").read_text())]
    return out + [("ReplicatedStorage", "Client/ui/kit/" + f.name, f.read_text()) for f in sorted((folder / "src/client/ui/kit").glob("*.luau"))]
