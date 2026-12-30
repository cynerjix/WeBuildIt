"""Connection verifier: actually talks to every MCP server instead of just checking config.

python verify.py            -> prints a report (add --claude to also ping Claude, costs < 1 cent)
app.py calls run_all() for the 🔌 Test connections button.
"""
import asyncio
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent

# read-only tools we try, in order, to prove the other end (Studio / Blender) really answers
PROBES = ["list_roblox_studios", "get_studio_mode", "get_place_info", "get_services", "get_scene_info", "get_project_structure"]
BAD_WORDS = ["could not connect", "not connected", "connection refused", "no studio", "timed out",
             "plugin is not", "make sure", "failed to connect", "error connecting"]
TIMEOUT_START = 90   # npx / uvx can download on the first run
TIMEOUT_CALL = 20


async def rpc_read(proc, want_id, timeout):
    """read newline json until we get the response with our id (skip logs + notifications)"""
    async def loop():
        while True:
            line = await proc.stdout.readline()
            if not line:
                raise RuntimeError("server exited")
            try:
                msg = json.loads(line)
            except ValueError:
                continue  # some servers print junk to stdout
            if isinstance(msg, dict) and msg.get("id") == want_id:
                return msg
    return await asyncio.wait_for(loop(), timeout)


def send(proc, obj):
    proc.stdin.write((json.dumps(obj) + "\n").encode())


def text_of(result):
    out = []
    for c in (result or {}).get("content", []) or []:
        if c.get("type") == "text":
            out.append(c.get("text", ""))
        elif c.get("type") == "image":
            out.append("[image]")
    return " ".join(out).strip()


def studio_ids(txt):
    """list_roblox_studios answers {"studios": [{"id":..., "mode":"Edit"...}]} - return ids, Edit mode first"""
    try:
        studios = json.loads(txt).get("studios") or []
    except Exception:
        return []
    studios.sort(key=lambda s: 0 if str(s.get("mode", "Edit")).lower() == "edit" else 1)
    return [s["id"] for s in studios if s.get("id")]


def pick_probe(tools):
    names = {t["name"]: t for t in tools}
    for p in PROBES:
        if p in names:
            return p
    # fallback: any get_* tool with no required args
    for t in tools:
        req = (t.get("inputSchema") or {}).get("required") or []
        if t["name"].startswith("get_") and not req:
            return t["name"]
    return None


async def probe_server(name, srv):
    """returns (status, detail). status: ok | partial | fail"""
    cmd = srv.get("command", "")
    if not cmd or cmd.startswith("PASTE"):
        return "fail", "No command yet. Paste it from Studio (Assistant > ... > Manage MCP Servers) into config.json."
    exe = shutil.which(cmd) or cmd
    if not shutil.which(cmd) and not Path(cmd).exists():
        return "fail", f"Can't find '{cmd}' on this PC. Install it (npx = Node.js, uvx = uv) or use the full path."
    try:
        proc = await asyncio.create_subprocess_exec(
            exe, *srv.get("args", []), env=None if not srv.get("env") else {**__import__("os").environ, **srv["env"]},
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            limit=16 * 1024 * 1024)
    except Exception as e:
        return "fail", f"Couldn't start it: {e}"

    errlines = []
    async def drain():
        while True:
            l = await proc.stderr.readline()
            if not l:
                break
            errlines.append(l.decode(errors="replace").strip())
            del errlines[:-8]
    drainer = asyncio.create_task(drain())

    try:
        send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "agent-village-verify", "version": "1"}}})
        await proc.stdin.drain()
        init = await rpc_read(proc, 1, TIMEOUT_START)
        if "error" in init:
            return "fail", f"Server refused to start: {init['error'].get('message')}"
        server_name = (init.get("result", {}).get("serverInfo") or {}).get("name", name)
        send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        await proc.stdin.drain()
        tl = await rpc_read(proc, 2, TIMEOUT_CALL)
        tools = (tl.get("result") or {}).get("tools", [])
        if not tools:
            return "partial", f"{server_name} started but has no tools."
        probe = pick_probe(tools)
        if not probe:
            return "partial", f"{server_name} is running ({len(tools)} tools), no safe read-only tool to test the other end with."
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": probe, "arguments": {}}})
        await proc.stdin.drain()
        res = await rpc_read(proc, 3, TIMEOUT_CALL)
        if "error" in res:
            return "partial", f"Server runs ({len(tools)} tools) but {probe} failed: {res['error'].get('message', '')[:200]}"
        r = res.get("result", {})
        txt = text_of(r)
        if probe == "list_roblox_studios" and not studio_ids(txt):
            return "partial", f"Studio's MCP is set up ({len(tools)} tools) but no Studio window with a place open is connected."
        if r.get("isError") or any(w in txt.lower() for w in BAD_WORDS):
            return "partial", f"Server runs ({len(tools)} tools) but the app on the other end didn't answer: {txt[:200]}"
        return "ok", f"{len(tools)} tools, {probe} answered: {txt[:120] or 'ok'}"
    except asyncio.TimeoutError:
        return "fail", "Timed out. " + (errlines[-1][:200] if errlines else "Nothing came back.")
    except Exception as e:
        return "fail", f"{e}. " + (" | ".join(errlines[-2:])[:240] if errlines else "")
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        try:
            await asyncio.wait_for(proc.wait(), 3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        drainer.cancel()


RUN_TOOLS = ["run_code", "execute_luau", "run_luau", "execute_code", "run_lua", "run_script"]
CODE_ARGS = ["code", "source", "script", "luau", "lua", "command"]


def pick_run_tool(tools):
    """find the Studio MCP tool that runs Luau in Edit mode, and the name of its code argument"""
    names = {t["name"]: t for t in tools}
    tool = next((names[n] for n in RUN_TOOLS if n in names), None)
    if tool is None:
        tool = next((t for t in tools if any(w in t["name"].lower() for w in ("code", "luau", "lua"))
                     and "play" not in t["name"].lower()), None)
    if tool is None:
        return None, None
    props = (tool.get("inputSchema") or {}).get("properties") or {}
    arg = next((a for a in CODE_ARGS if a in props), None)
    if arg is None:
        req = (tool.get("inputSchema") or {}).get("required") or []
        arg = next((a for a in req if (props.get(a) or {}).get("type") == "string"), None)
    return tool["name"], arg


async def studio_run(srv, code, timeout=60, datamodel="Edit"):
    """start a Studio MCP server, run one Luau snippet in Studio, return (status, text). status: ok | fail | skip
    datamodel: Edit, or Client/Server during a playtest (only if the tool takes datamodel_type)"""
    cmd = srv.get("command", "")
    exe = shutil.which(cmd) or cmd
    if not cmd or cmd.startswith("PASTE") or (not shutil.which(cmd) and not Path(cmd).exists()):
        return "fail", "This Studio connection isn't set up (see Test connections)."
    proc = await asyncio.create_subprocess_exec(
        exe, *srv.get("args", []), env=None if not srv.get("env") else {**__import__("os").environ, **srv["env"]},
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        limit=16 * 1024 * 1024)
    try:
        send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "agent-village-check", "version": "1"}}})
        await proc.stdin.drain()
        await rpc_read(proc, 1, TIMEOUT_START)
        send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        await proc.stdin.drain()
        tools = ((await rpc_read(proc, 2, TIMEOUT_CALL)).get("result") or {}).get("tools", [])
        name, arg = pick_run_tool(tools)
        if not name or not arg:
            return "skip", "This Studio connection has no run-code tool, so the check can't write a test part."
        args = {arg: code}
        props = next(((t.get("inputSchema") or {}).get("properties") or {} for t in tools if t["name"] == name), {})
        if "studio_id" in props:
            send(proc, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_roblox_studios", "arguments": {}}})
            await proc.stdin.drain()
            ids = studio_ids(text_of((await rpc_read(proc, 4, TIMEOUT_CALL)).get("result") or {}))
            if not ids:
                return "fail", "No Studio window with a place open is connected. Open your place in Studio."
            args["studio_id"] = ids[0]
        if "datamodel_type" in props:
            args["datamodel_type"] = datamodel
        elif "target" in props:   # robloxstudio-mcp names the place to run in "target": edit, server, client-1, client-2...
            args["target"] = {"Client": "client-1", "Server": "server"}.get(datamodel, "edit")
        elif datamodel != "Edit":
            return "skip", f"{name} can only run in edit mode, not inside a playtest."
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": name, "arguments": args}})
        await proc.stdin.drain()
        res = await rpc_read(proc, 3, timeout)
        if "error" in res:
            return "fail", f"{name} failed: {res['error'].get('message', '')[:300]}"
        r = res.get("result") or {}
        txt = text_of(r)
        return ("fail" if r.get("isError") else "ok"), txt
    except asyncio.TimeoutError:
        return "fail", "Studio didn't answer in time. Is the place open with its MCP on?"
    except Exception as e:
        return "fail", str(e)[:300]
    finally:
        try:
            proc.stdin.close()
            await asyncio.wait_for(proc.wait(), 3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


async def run_cmd(*args, timeout=15, cwd=None):
    try:
        p = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, cwd=cwd)
        out, _ = await asyncio.wait_for(p.communicate(), timeout)
        return p.returncode, out.decode(errors="replace").strip()
    except Exception as e:
        return -1, str(e)


def rojo_serving():
    try:
        with urllib.request.urlopen("http://localhost:34872/api/rojo", timeout=2) as r:
            info = json.loads(r.read())
            return True, f"rojo serve is running (project '{info.get('projectName', '?')}'). Press Connect in the Studio Rojo plugin."
    except Exception:
        return False, "rojo serve isn't running. Run it in workspace/ so file changes sync into Studio."


async def check_claude(config):
    from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient, ResultMessage, TextBlock
    opts = ClaudeAgentOptions(system_prompt="Reply with exactly: OK", max_turns=1, allowed_tools=[],
                              model=config.get("model") or None)
    got = ""
    try:
        async with ClaudeSDKClient(options=opts) as c:
            await c.query("ping")
            async for m in c.receive_response():
                if isinstance(m, AssistantMessage):
                    got += "".join(b.text for b in m.content if isinstance(b, TextBlock))
                if isinstance(m, ResultMessage) and m.is_error:
                    return "fail", f"Claude answered with an error: {m.result or ''}"[:240]
        return ("ok", "Signed in, Claude answered.") if got else ("fail", "No answer from Claude.")
    except Exception as e:
        return "fail", f"Not signed in or no internet: {str(e)[:200]}. Run `claude` once and log in, or set ANTHROPIC_API_KEY."


async def run_all(config, on_result=None, busy=(), ping_claude=False):
    """on_result(item) is awaited for each finished check so the UI fills in live"""
    results = []

    async def report(id_, label, status, detail):
        item = {"id": id_, "label": label, "status": status, "detail": detail}
        results.append(item)
        if on_result:
            await on_result(item)

    async def one_server(name, srv):
        label = {"Roblox_Studio": "Roblox Studio (built-in MCP)", "robloxstudio": "Roblox Studio (robloxstudio-mcp)",
                 "blender": "Blender"}.get(name, name)
        if name in busy:
            await report("mcp:" + name, label, "ok", "In use by a helper right now, so it's connected (skipped the test).")
            return
        st, d = await probe_server(name, srv)
        if name == "blender" and st == "partial":
            d += " → Open Blender (Edit > Preferences > Add-ons: enable Interface: MCP for Blender). Its server starts when Blender opens."
        elif name != "blender" and st == "partial":
            d += " → Open your place in Studio and make sure its MCP / plugin is on."
        await report("mcp:" + name, label, st, d)

    servers = config.get("mcp_servers", {})
    jobs = [one_server(n, s) for n, s in servers.items()]
    if not servers:
        await report("mcp", "Roblox Studio", "fail", "No MCP servers in config.json, so helpers can only edit files.")

    async def tools():
        # rokit's rojo only works in a folder with rokit.toml, so ask from workspace/
        ws = Path(__file__).parent / "workspace"
        rojo = shutil.which("rojo")
        rc, out = await run_cmd(rojo, "--version", cwd=ws if ws.exists() else None) if rojo else (-1, "")
        if not rojo:
            await report("rojo", "Rojo", "fail", "Not installed. Run `rokit install` in workspace/.")
        elif rc != 0:
            await report("rojo", "Rojo", "fail", f"Found but it won't run: {out[-160:]} (try `rokit install` in workspace/)")
        else:
            ok, d = rojo_serving()
            await report("rojo", "Rojo", "ok" if ok else "partial", f"{out}. {d}")
        missing = [t for t in ("selene", "stylua") if not shutil.which(t)]
        await report("lint", "Selene + StyLua", "fail" if missing else "ok",
                     f"Missing: {', '.join(missing)} (rokit install)" if missing else "Both found.")

    async def codex():
        cmd = config.get("codex_command", "codex")
        if not shutil.which(cmd):
            await report("codex", "ChatGPT / Codex (optional)", "skip", "Not installed (optional).")
            return
        rc, out = await run_cmd(shutil.which(cmd), "login", "status")
        await report("codex", "ChatGPT / Codex (optional)", "ok" if rc == 0 else "fail",
                     out.splitlines()[-1][:160] if out else ("Signed in." if rc == 0 else "Run `codex login`."))

    jobs += [tools(), codex()]
    if ping_claude:
        async def cl():
            st, d = await check_claude(config)
            await report("claude", "Claude sign-in", st, d)
        jobs.append(cl())
    await asyncio.gather(*jobs)
    return results


if __name__ == "__main__":
    cfg = json.loads((ROOT / "config.json").read_text()) if (ROOT / "config.json").exists() else {}
    icons = {"ok": "✅", "partial": "🟡", "fail": "❌", "skip": "➖"}

    async def show(it):
        print(f"{icons[it['status']]} {it['label']}: {it['detail']}", flush=True)

    print("Testing connections (first run can take a minute while npx/uvx download)...\n")
    res = asyncio.run(run_all(cfg, show, ping_claude="--claude" in sys.argv))
    bad = [r for r in res if r["status"] in ("fail", "partial")]
    print("\nAll good!" if not bad else f"\n{len(bad)} thing(s) to fix above.")
