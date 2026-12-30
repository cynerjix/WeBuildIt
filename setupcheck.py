"""Setup checklist: every thing the village needs, checked for real, each with a Fix button when the app can fix it.

check_all() returns rows: {id, label, status: ok|fail|warn|info, detail, fix: {label, kind: run|open|copy, value}}
run_fix(id) does the fix (runs a command, edits config.json, opens a window). Windows first, works on Mac/Linux too.
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
STUDIO_WIN = {"command": "cmd.exe", "args": ["/c", "cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat"]}
STUDIO_MAC = {"command": "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP", "args": []}
BLENDER_VER = "2.7.0"        # pip package mcp-for-blender, run through uvx
STUDIO_MCP_VER = "3.7.0"     # npm package @chrrxs/robloxstudio-mcp
BLENDER = {"command": "uvx", "args": ["mcp-for-blender==" + BLENDER_VER]}
TOKEN_PAGE = "https://github.com/settings/personal-access-tokens/new"
WIN = sys.platform == "win32"


def plugins_dir():
    if WIN:
        return Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "Plugins"
    return Path.home() / "Documents" / "Roblox" / "Plugins"


def rojo_plugin_installed():
    d = plugins_dir()
    return d.is_dir() and any("rojo" in f.name.lower() for f in d.iterdir())


def rojo_serving():
    try:
        with urllib.request.urlopen("http://localhost:34872/api/rojo", timeout=2) as r:
            return json.loads(r.read().decode()).get("projectName", "") or "yes"
    except Exception:
        return ""


def project_name(ws):
    try:
        return json.loads((Path(ws) / "default.project.json").read_text(encoding="utf-8-sig")).get("name", "")
    except (OSError, ValueError, AttributeError):
        return ""


def rojo_state(ws):
    """off, ok, or other (it serves a different game's folder, so this game's code would never reach Studio)"""
    now = rojo_serving()
    want = project_name(ws)
    return "off" if not now else "other" if want and now not in ("yes", want) else "ok"


def stop_rojo():
    """end whatever Rojo listens on the port. Only ever a program called rojo"""
    try:
        if WIN:
            out = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, timeout=20).stdout
            pids = {x.split()[-1] for x in out.splitlines() if ":34872 " in x and "LISTENING" in x.upper()}
            for p in pids:
                who = subprocess.run(["tasklist", "/FI", f"PID eq {p}", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
                if p.isdigit() and who.lower().startswith('"rojo'):
                    subprocess.run(["taskkill", "/F", "/PID", p], capture_output=True, timeout=20)
        else:
            out = subprocess.run(["lsof", "-ti", "tcp:34872", "-sTCP:LISTEN"], capture_output=True, text=True, timeout=20).stdout
            for p in out.split():
                who = subprocess.run(["ps", "-o", "comm=", "-p", p], capture_output=True, text=True, timeout=20).stdout
                if "rojo" in who.lower():
                    os.kill(int(p), 15)
    except (OSError, subprocess.SubprocessError):
        pass


def start_rojo(ws):
    """sync this game's folder. Another game's sync is stopped first. -> True when it answers"""
    if rojo_state(ws) == "other":
        stop_rojo()
        for _ in range(20):
            if not rojo_serving():
                break
            time.sleep(0.25)
    if rojo_state(ws) == "off":
        if WIN:
            subprocess.Popen(["cmd.exe", "/c", "start", "Rojo serve - leave open", "/MIN", "rojo", "serve"], cwd=str(ws))
        else:
            subprocess.Popen(["rojo", "serve"], cwd=str(ws), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(24):
            if rojo_serving():
                break
            time.sleep(0.25)
    return rojo_state(ws) == "ok"


def refresh_path():
    """programs installed while the app runs: Windows only tells new windows about them, so look again ourselves"""
    dirs = [str(Path.home() / ".local" / "bin"), str(Path.home() / ".rokit" / "bin")]
    if WIN:
        try:
            import winreg
            for root, key in ((winreg.HKEY_CURRENT_USER, "Environment"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
                with winreg.OpenKey(root, key) as k:
                    dirs += [os.path.expandvars(d) for d in str(winreg.QueryValueEx(k, "Path")[0]).split(";") if d.strip()]
        except (OSError, ImportError):
            pass
    have = os.environ.get("PATH", "").split(os.pathsep)
    low = {d.rstrip("\\/").lower() if WIN else d.rstrip("/") for d in have}
    new = [d for d in dict.fromkeys(dirs) if (d.rstrip("\\/").lower() if WIN else d.rstrip("/")) not in low and Path(d).is_dir()]
    if new:
        os.environ["PATH"] = os.pathsep.join(have + new)


def studio_installed():
    if WIN:
        base = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox"
        return (base / "mcp.bat").is_file() or any((base / "Versions").glob("*/RobloxStudioBeta.exe"))
    return any((p / "RobloxStudio.app").is_dir() for p in (Path("/Applications"), Path.home() / "Applications"))


def studio_entry():
    return dict(STUDIO_WIN) if WIN else dict(STUDIO_MAC)


def studio_linked(config):
    """a Studio entry that can start (the example's PASTE... line can't)"""
    s = (config.get("mcp_servers") or {}).get("Roblox_Studio")
    if isinstance(s, dict):
        return bool(s.get("command")) and not str(s["command"]).startswith("PASTE")
    return any(isinstance(v, dict) and v.get("command") and not str(v["command"]).startswith("PASTE") and "studiomcp" in json.dumps(v).lower() + n.lower().replace("_", "")
               for n, v in (config.get("mcp_servers") or {}).items())


def claude_signed_in():
    if os.environ.get("ANTHROPIC_API_KEY"):
        return True
    if (Path.home() / ".claude" / ".credentials.json").is_file():
        return True
    try:      # Mac keeps the login itself in the keychain
        return sys.platform == "darwin" and bool(json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8")).get("oauthAccount"))
    except (OSError, ValueError, AttributeError):
        return False


def new_console(cmd, cwd):
    """open a visible terminal window running cmd (so the user sees what happens / can sign in)"""
    if WIN:
        subprocess.Popen(["cmd.exe", "/k", cmd], cwd=str(cwd), creationflags=subprocess.CREATE_NEW_CONSOLE)
    elif sys.platform == "darwin":
        subprocess.Popen(["osascript", "-e", f'tell app "Terminal" to do script "cd {cwd} && {cmd}"'])
    else:
        subprocess.Popen(["x-terminal-emulator", "-e", f"bash -c 'cd {cwd} && {cmd}; exec bash'"])


FIGMA_URL = "https://mcp.figma.com/mcp"   # Figma's official remote MCP server (works on all plans; writing needs a Full seat)


def unpinned(config):
    """mcp_servers entries that run a package without an exact version (npx pkg, pkg@latest, uvx pkg).
    returns ["server: package", ...]. Local commands (cmd.exe, a path) are fine."""
    bad = []
    for name, srv in (config.get("mcp_servers") or {}).items():
        if not isinstance(srv, dict):
            continue
        cmd = Path(str(srv.get("command", ""))).name.lower().replace(".cmd", "").replace(".exe", "")
        args = [str(a) for a in srv.get("args") or []]
        if cmd in ("cmd", "powershell"):   # Windows wrapper: cmd /c npx ... -> look past it
            for i, a in enumerate(args):
                if Path(a).name.lower().replace(".cmd", "") in ("npx", "uvx", "pipx"):
                    cmd, args = Path(a).name.lower().replace(".cmd", ""), args[i + 1:]
                    break
        if cmd not in ("npx", "uvx", "pipx", "bunx", "pnpx"):
            continue
        pkg = next((a for a in args if not a.startswith("-") and a not in ("run", "exec")), "")
        if not pkg:
            continue
        if cmd == "uvx" or cmd == "pipx":
            ok = "==" in pkg
        else:
            at = pkg.rfind("@")   # scoped packages start with @
            ver = pkg[at + 1:] if at > 0 else ""
            ok = bool(ver) and ver != "latest" and ver[0].isdigit()
        if not ok:
            bad.append(f"{name}: {pkg}")
    return bad


def row(id_, label, ok, detail, fix=None, optional=False):
    status = "ok" if ok else ("warn" if optional else "fail")
    return {"id": id_, "label": label, "status": status, "detail": detail, "fix": None if ok else fix,
            "optional": optional}


def check_all(config, workspace: Path, upload_error=""):
    refresh_path()
    servers = config.get("mcp_servers", {})
    studio = next((n for n in servers if ("roblox" in n.lower() or "studio" in n.lower())
                   and not str((servers[n] or {}).get("command", "")).startswith("PASTE")), None)
    rows = []
    rows.append(row("claude_cli", "Claude Code installed", bool(shutil.which("claude")),
                    "Found." if shutil.which("claude") else "The helpers use Claude Code to think. It isn't installed yet.",
                    {"label": "Install Claude Code", "kind": "run"}))
    rows.append(row("claude_login", "Signed in to Claude", claude_signed_in(),
                    "Signed in." if claude_signed_in() else "Opens a window: type /login there and approve it in the browser.",
                    {"label": "Open sign-in", "kind": "run"}))
    rows.append(row("studio_mcp", "Roblox Studio connection in config.json", bool(studio),
                    f"Using {studio}." if studio else "No Roblox Studio MCP entry, so helpers can't touch Studio.",
                    {"label": "Add it for me", "kind": "run"}))
    tools = {t: bool(shutil.which(t)) for t in ("rojo", "selene", "stylua")}
    rows.append(row("rokit", "Rojo + code checkers (Rokit)", all(tools.values()),
                    "Rojo, Selene and StyLua found." if all(tools.values()) else
                    "Missing: " + ", ".join(t for t, ok in tools.items() if not ok) +
                    (". Rokit, their installer, comes first: press Install Rokit, then Check again." if not shutil.which("rokit") else ""),
                    {"label": "Install tools", "kind": "run"} if shutil.which("rokit") else
                    {"label": "Install Rokit", "kind": "run", "value": "rokit_get"}))
    plug = rojo_plugin_installed()
    rows.append(row("rojo_plugin", "Rojo plugin in Studio", plug,
                    "Installed. In Studio: Plugins tab > Rojo > Connect (once per Studio session)." if plug else
                    "Studio needs Rojo's plugin to receive your code. Restart Studio after installing.",
                    {"label": "Install plugin", "kind": "run"}))
    state = rojo_state(workspace)
    rows.append(row("rojo_serve", "Rojo syncing this game's code", state == "ok",
                    "Rojo is sending this game's code. Press Connect in Studio's Rojo plugin if it isn't green." if state == "ok" else
                    "Rojo is sending ANOTHER game's code, so this game's code can't reach Studio." if state == "other" else
                    "Nothing is sending your code files to Studio right now.",
                    {"label": "Start syncing", "kind": "run"}))
    has_b = "blender" in servers
    rows.append(row("blender", "Blender connection (optional)", has_b and bool(shutil.which("uvx")),
                    "Set up. Keep Blender open with the MCP for Blender add-on ticked." if has_b and shutil.which("uvx") else
                    ("Blender is in config.json but uv isn't installed." if has_b else "Not set up. Modelers then build in Studio parts only."),
                    {"label": "Set up Blender", "kind": "run"}, optional=True))
    fig_on, fig_ok = bool(config.get("figma_enabled")), bool(config.get("figma_ok_at"))
    rows.append(row("figma", "Figma for UI / UX design (optional)", fig_on and fig_ok,
                    (f"Connected as {config.get('figma_user') or 'you'}. The UI Builder and Asset Artist design screens in Figma, "
                     "you approve them, then they're built in Roblox." if fig_on and fig_ok else
                     "Turned on, but not tested yet: press Test Figma (if it fails, sign in again with Connect Figma)."
                     if fig_on else
                     "Not connected. Helpers then design UI straight in Studio. Connect it to design and review screens in Figma first."),
                    {"label": ("Connect Figma again" if config.get("figma_failed") else "Test Figma") if fig_on else "Connect Figma",
                     "kind": "run"}, optional=True))
    folder = str(workspace)
    bad_folder = "approved" in upload_error.lower() or "directory" in upload_error.lower()
    rows.append(row("upload_folder", "Studio may upload from your game folder", not bad_folder,
                    "Last upload had no folder problem." if not bad_folder else
                    "Studio: Assistant settings > MCP Permissions > Open Cloud upload directories > Add directory, pick this "
                    "folder, Save: " + folder,
                    {"label": "Copy folder path", "kind": "copy", "value": folder}))
    loose = unpinned(config)
    rows.append(row("pinned", "Outside tools pinned to exact versions", not loose,
                    "All MCP packages have exact versions." if not loose else
                    "Not pinned (a surprise update could break or poison it): " + "; ".join(loose) +
                    f". Use @chrrxs/robloxstudio-mcp@{STUDIO_MCP_VER} and mcp-for-blender=={BLENDER_VER} like config.example.json.",
                    None, optional=True))
    token = (ROOT / ".update-token").is_file()
    rows.append(row("update_key", "Update key (for the Update button)", token,
                    "Saved on this PC." if token else
                    "Make a fine-grained token: only the roblox-agent-village repo, Contents: Read-only. Paste it in Updates above.",
                    {"label": "Open GitHub", "kind": "open", "value": TOKEN_PAGE}, optional=True))
    return rows


def _save_config(config, keys=("mcp_servers",)):
    path = ROOT / "config.json"
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    for k in keys:
        if k in config:
            raw[k] = config[k]
        else:
            raw.pop(k, None)
    path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")


def cli(name, *args):
    """a CLI call that also works for npm .cmd shims on Windows"""
    return (["cmd.exe", "/c", name, *args] if WIN else [name, *args])


async def run_cmd(args, cwd, timeout=300):
    p = await asyncio.create_subprocess_exec(*args, cwd=str(cwd), stdout=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.STDOUT)
    out, _ = await asyncio.wait_for(p.communicate(), timeout)
    return p.returncode, out.decode(errors="replace")[-300:]


async def run_fix(fix_id, config, workspace: Path):
    """returns (ok, message). config is the live CONFIG dict (edited in place for config fixes)"""
    ws = workspace if (workspace / "rokit.toml").is_file() else ROOT / "workspace"
    if fix_id == "claude_cli":
        if WIN:
            new_console('powershell -ExecutionPolicy ByPass -c "irm https://claude.ai/install.ps1 | iex"', ROOT)
        else:
            new_console("curl -fsSL https://claude.ai/install.sh | bash", ROOT)
        return True, "A window opened and is installing Claude Code. When it's done, press Open sign-in."
    if fix_id == "claude_login":
        new_console("claude", ROOT)
        return True, "A window opened with Claude Code: type /login, pick your Claude account, approve in the browser, then /exit."
    if fix_id == "studio_mcp":
        if not (ROOT / "config.json").is_file():       # first start: the example is only read, never written to
            shutil.copy(ROOT / "config.example.json", ROOT / "config.json")
        servers = config.setdefault("mcp_servers", {})
        servers["Roblox_Studio"] = studio_entry()
        _save_config(config)
        return True, "The app is linked to Studio. In Studio: Assistant > ... > Manage MCP Servers > turn on Enable Studio as MCP server."
    if fix_id == "rokit_get":      # Rokit's own installer, from its README
        if WIN:
            new_console('powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.ps1 | iex"', ROOT)
        else:
            new_console("curl -sSf https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.sh | bash", ROOT)
        return True, "A window opened and is installing Rokit. When it stops moving, close it."
    if fix_id == "rokit":
        if not shutil.which("rokit"):
            return False, "Install Rokit first (github.com/rojo-rbx/rokit), then press this again."
        new_console("rokit install", ws)   # its own window: rokit asks you to trust each tool (say yes)
        return True, ("A window opened running rokit install. Say yes to each tool, then press Check again so it "
                      "finds them.")
    if fix_id == "rojo_plugin":
        if not shutil.which("rojo"):
            return False, "Install the tools first (Rojo + code checkers row)."
        code, out = await run_cmd(["rojo", "plugin", "install"], ws, 60)
        return code == 0, ("Installed. Restart Roblox Studio, then Plugins tab > Rojo > Connect." if code == 0
                           else "rojo plugin install failed: " + out)
    if fix_id == "rojo_serve":
        if not shutil.which("rojo"):
            return False, "Install the tools first (Rojo + code checkers row)."
        ok = await asyncio.to_thread(start_rojo, ws)
        return ok, ("Syncing this game. In Studio press Plugins > Rojo > Connect." if ok
                    else "Started Rojo, it may need a few more seconds. Press Check again.")
    if fix_id == "blender":
        msgs = []
        if "blender" not in config.get("mcp_servers", {}):
            config.setdefault("mcp_servers", {})["blender"] = dict(BLENDER)
            _save_config(config)
            msgs.append("added Blender to config.json (restart the village)")
        if not shutil.which("uvx"):
            if WIN:
                new_console('powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex" && '
                            f"uvx mcp-for-blender=={BLENDER_VER} setup", ROOT)
            else:
                new_console(f"curl -LsSf https://astral.sh/uv/install.sh | sh && uvx mcp-for-blender=={BLENDER_VER} setup", ROOT)
            msgs.append("a window is installing uv and the Blender add-on")
        msgs.append("then in Blender: Edit > Preferences > Add-ons, tick MCP for Blender")
        return True, "Blender: " + "; ".join(msgs) + "."
    if fix_id == "figma":
        msgs = []
        config["figma_enabled"], config["figma_failed"] = True, False
        config.pop("figma_ok_at", None)
        _save_config(config, ("figma_enabled", "figma_failed", "figma_ok_at"))
        if shutil.which("claude"):
            code, out = await run_cmd(cli("claude", "mcp", "add", "--transport", "http", "--scope", "user", "figma", FIGMA_URL), ROOT, 60)
            if code != 0 and "already exists" not in out.lower():
                return False, "Couldn't add Figma to Claude Code: " + out
            new_console("claude", ROOT)
            msgs.append("A Claude Code window opened: type /mcp, pick figma, choose Authenticate, approve in your browser "
                        "(sign in to Figma), then type /exit")
        else:
            return False, "Install Claude Code first (first row), then press Connect Figma again."
        if shutil.which("codex"):
            await run_cmd(cli("codex", "mcp", "add", "figma", "--url", FIGMA_URL), ROOT, 60)
            new_console("codex mcp login figma", ROOT)
            msgs.append("a second window signs Codex in to Figma too (approve in the browser)")
        msgs.append("then press Test Figma")
        return True, "; ".join(msgs) + "."
    return False, "Nothing to fix there."
