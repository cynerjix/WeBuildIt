"""First game guide: ten small steps from "nothing installed" to "the Planner is planning my game".

Every step has a real check, so nobody has to know whether something worked. static/guide.js draws it, app.py calls it.
Checks cost no AI. The two that touch Studio only read, except the gold test block, which the user asks for and which is removed again.
"""
import json
import secrets
from pathlib import Path

import setupcheck
import uploader
from verify import studio_ids

STEPS = ["claude", "login", "studio", "tools", "link", "game", "place", "sync", "test", "plan"]
MARK = "VillageSetupCheck"       # src/shared/VillageSetupCheck.txt -> a StringValue in Studio while Rojo is really connected
LOOK = ('local rs = game:GetService("ReplicatedStorage") local sh = rs:FindFirstChild("Shared") local m = sh and sh:FindFirstChild("' + MARK + '") '
        'return game:GetService("HttpService"):JSONEncode({place = game.PlaceId, name = game.Name, shared = sh ~= nil, mark = m and m:IsA("StringValue") and m.Value or ""})')
BLOCK_ON = '''local old = workspace:FindFirstChild("VillageTestBlock") if old then old:Destroy() end
local p = Instance.new("Part") p.Name = "VillageTestBlock" p.Size = Vector3.new(8, 8, 8) p.Anchored = true p.Archivable = false
p.Color = Color3.fromRGB(245, 197, 24) p.Material = Enum.Material.SmoothPlastic
local cam = workspace.CurrentCamera
p.CFrame = CFrame.new((cam.CFrame * CFrame.new(0, 0, -30)).Position)
local g = Instance.new("BillboardGui") g.Size = UDim2.fromOffset(260, 70) g.StudsOffset = Vector3.new(0, 7, 0) g.AlwaysOnTop = true g.Parent = p
local t = Instance.new("TextLabel") t.Size = UDim2.fromScale(1, 1) t.BackgroundTransparency = 1 t.TextScaled = true t.Font = Enum.Font.FredokaOne
t.Text = "It works!" t.TextColor3 = Color3.new(1, 1, 1) t.TextStrokeTransparency = 0 t.Parent = g
p.Parent = workspace
return "block ready"'''
BLOCK_OFF = 'local old = workspace:FindFirstChild("VillageTestBlock") if old then old:Destroy() end return "block gone"'


def mark_file(ws):
    return Path(ws) / "src" / "shared" / f"{MARK}.txt"


def put_mark(ws):
    f = mark_file(ws)
    if not f.is_file():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(6), encoding="utf-8")
    return f.read_text(encoding="utf-8").strip()


def drop_mark(ws):
    mark_file(ws).unlink(missing_ok=True)


async def look(srv):
    """what the open Studio window says: {"open": n, "place": id, "name": ..., "shared": bool, "mark": ...} or {"error": why}"""
    if not srv:
        return {"error": "link"}
    try:
        async with uploader.Studio(srv) as st:
            ids = studio_ids(await st.call("list_roblox_studios", {}))
            if not ids:
                return {"open": 0}
            got = await st.call("execute_luau", {"studio_id": ids[0], "datamodel_type": "Edit", "code": LOOK})
            i, j = got.find("{"), got.rfind("}")
            return {"open": len(ids), **json.loads(got[i:j + 1])}
    except Exception as e:
        return {"error": str(e)[:120] or type(e).__name__}


async def block(srv, on):
    async with uploader.Studio(srv) as st:
        ids = studio_ids(await st.call("list_roblox_studios", {}))
        if not ids:
            return False
        got = await st.call("execute_luau", {"studio_id": ids[0], "datamodel_type": "Edit", "code": BLOCK_ON if on else BLOCK_OFF})
        return ("block ready" if on else "block gone") in got


def says(ok, msg):
    return {"ok": bool(ok), "msg": msg}


def pc_steps(config, tool):
    """the steps that only need a look at this PC. tool(name) -> path or None"""
    s = {}
    s["claude"] = says(tool("claude"), "Claude Code is installed." if tool("claude") else "Claude Code isn't on this computer yet.")
    signed = setupcheck.claude_signed_in()
    s["login"] = says(signed, "You're signed in." if signed else "Not signed in yet.")
    st = setupcheck.studio_installed()
    s["studio"] = says(st, "Roblox Studio is installed." if st else "Roblox Studio isn't on this computer yet.")
    need = [] if tool("rojo") else ["the tools"] if tool("rokit") else ["Rokit"]
    if tool("rojo") and not setupcheck.rojo_plugin_installed():
        need.append("the Studio plugin")
    s["tools"] = says(not need, "Everything is installed." if not need else "Still missing: " + " and ".join(need) + ".")
    s["tools"].update(rokit=bool(tool("rokit")), rojo=bool(tool("rojo")))
    ok = setupcheck.studio_linked(config)
    s["link"] = says(ok, "The app knows how to reach Studio." if ok else "The app can't reach Studio yet.")
    return s


def place_step(seen):
    if "error" in seen:
        return says(False, "Studio isn't answering. Is it open, with the switch from step 5 turned on?")
    if not seen["open"]:
        return says(False, "No place is open in Studio yet.")
    if seen["open"] > 1:
        return says(False, f"{seen['open']} places are open. Close the others, so the helpers can't build in the wrong one.")
    if not seen.get("place"):
        return says(False, "Your place is open, but not saved to Roblox yet: File > Save to Roblox.")
    return says(True, f"“{seen.get('name') or 'Your place'}” is open and saved.")


def sync_step(rojo, seen, mark):
    """rojo: off / other / ok. The mark proves that files from THIS game arrive in THIS Studio window"""
    if rojo == "off":
        return says(False, "The sync isn't running yet. Press the button.")
    if rojo == "other":
        return says(False, "The sync is running for another game. Press the button to switch it to this one.")
    if "error" in seen or not seen.get("open"):
        return says(False, "Studio isn't answering. Keep your place open.")
    if seen.get("mark") == mark:
        return says(True, "Connected: a test file just travelled from the app into Studio.")
    return says(False, "The sync is running. Now press Connect in Studio." if not seen.get("shared") else
                "Studio has older code. Press Connect in Studio (or Disconnect, then Connect).")
