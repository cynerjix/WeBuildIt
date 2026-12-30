"""Auto-upload: puts a file from the game folder on the user's Roblox account through Studio's own MCP
(open_cloud_invoke uses the Studio login, so no API key). Off unless the user turns it on.

Roblox's Assets API takes: Model (.fbx .gltf .glb .rbxm .rbxmx), Decal (.png .jpg .jpeg .bmp .tga),
Audio (.mp3 .ogg .wav .flac), Video (.mp4 .mov), Animation (.rbxm .rbxmx only, NOT .fbx).
The user has to allow it once in Studio: Assistant settings > MCP Permissions > asset:read + asset:write,
and approve the game folder.
"""
import asyncio
import json
import re
import shutil
from pathlib import Path

import anim_rbxmx
from verify import TIMEOUT_CALL, TIMEOUT_START, rpc_read, send, studio_ids, text_of

TYPES = {
    "Model": {".fbx", ".gltf", ".glb", ".rbxm", ".rbxmx"},
    "Decal": {".png", ".jpg", ".jpeg", ".bmp", ".tga"},
    "Audio": {".mp3", ".ogg", ".wav", ".flac"},
    "Video": {".mp4", ".mov"},
    "Animation": {".rbxm", ".rbxmx"},
}
# request_asset kinds -> asset type
KIND_TYPE = {"model": "Model", "texture": "Decal", "icon": "Decal", "decal": "Decal", "flipbook": "Decal",
             "image": "Decal", "sound": "Audio", "music": "Audio", "audio": "Audio", "video": "Video",
             "animation": "Animation"}
SETUP_HINT = ("In Studio open the Assistant, then its settings > MCP Permissions: allow asset:read and asset:write, "
              "and approve your game folder. Then it works on its own.")


class UploadError(Exception):
    pass


def pick_type(kind, path: Path):
    """returns the Roblox asset type, or raises with a plain reason"""
    ext = path.suffix.lower()
    want = KIND_TYPE.get((kind or "").lower())
    if want and ext in TYPES[want]:
        return want
    if want == "Animation" and ext == ".fbx":
        raise UploadError("Roblox doesn't take animations as .fbx through uploads. Export its .anim.json from "
                          "Blender (blender-pipeline) so the app can convert it, or import it once in the Animation Editor.")
    for t, exts in TYPES.items():
        if t != "Animation" and ext in exts:
            return t
    raise UploadError(f"Roblox uploads don't take {ext or 'that'} files.")


def find_value(txt, key):
    m = re.search(r'"%s"\s*:\s*"?([A-Za-z0-9_\-/]+)' % key, txt)
    return m.group(1) if m else ""


async def to_binary(xml_path: Path):
    """Roblox only takes animations as binary .rbxm ("Creating Animation from a model/x-rbxmx file is not supported
    yet"), so let Rojo turn the .rbxmx into .rbxm. Rokit's rojo needs a folder with rokit.toml as its cwd."""
    rojo = shutil.which("rojo")
    if not rojo:
        raise UploadError("Rojo isn't installed, and it's needed to package animations. Run `rokit install` in workspace/.")
    cwd = next((d for d in [xml_path.parent, *xml_path.parents] if (d / "rokit.toml").is_file()), xml_path.parent)
    proj = xml_path.with_name(xml_path.stem + ".anim.project.json")
    proj.write_text(json.dumps({"name": xml_path.stem, "tree": {"$path": xml_path.name}}))
    out = xml_path.with_suffix(".rbxm")
    p = await asyncio.create_subprocess_exec(rojo, "build", str(proj), "-o", str(out), cwd=str(cwd),
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    text, _ = await asyncio.wait_for(p.communicate(), 60)
    proj.unlink(missing_ok=True)
    if p.returncode or not out.is_file():
        raise UploadError("Rojo couldn't package the animation: " + text.decode(errors="replace")[-200:])
    return out


class Studio:
    """tiny MCP client for one Studio MCP server process"""

    def __init__(self, srv):
        self.srv, self.proc, self.n, self.tools = srv, None, 10, {}

    async def __aenter__(self):
        cmd = self.srv.get("command", "")
        exe = shutil.which(cmd) or cmd
        if not cmd:
            raise UploadError("Studio's MCP isn't set up in config.json.")
        self.proc = await asyncio.create_subprocess_exec(
            exe, *self.srv.get("args", []), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, limit=16 * 1024 * 1024)
        send(self.proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "agent-village-upload", "version": "1"}}})
        await self.proc.stdin.drain()
        await rpc_read(self.proc, 1, TIMEOUT_START)
        send(self.proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        send(self.proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        await self.proc.stdin.drain()
        tl = ((await rpc_read(self.proc, 2, TIMEOUT_CALL)).get("result") or {}).get("tools", [])
        self.tools = {t["name"]: t for t in tl}
        return self

    async def __aexit__(self, *a):
        try:
            self.proc.stdin.close()
            await asyncio.wait_for(self.proc.wait(), 3)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass

    async def call(self, name, args, timeout=TIMEOUT_CALL):
        self.n += 1
        send(self.proc, {"jsonrpc": "2.0", "id": self.n, "method": "tools/call", "params": {"name": name, "arguments": args}})
        await self.proc.stdin.drain()
        res = await rpc_read(self.proc, self.n, timeout)
        if "error" in res:
            raise UploadError(res["error"].get("message", "")[:300])
        r = res.get("result") or {}
        txt = text_of(r)
        if r.get("isError"):
            low = txt.lower()
            if "directory" in low or ("approved" in low and "scope" not in low):
                raise UploadError("Studio hasn't approved the game folder for uploads yet. In Studio: Assistant settings > "
                                  "MCP Permissions > add this folder: " + str(Path(args.get("files", [{}])[0].get("path", "")).parent)
                                  + f" (Roblox said: {txt[:160]})")
            if "scope" in low or "permission" in low:
                raise UploadError("Studio isn't allowed to upload yet. " + SETUP_HINT + f" (Roblox said: {txt[:160]})")
            raise UploadError(txt[:300])
        return txt


async def upload(srv, path, kind, name, description="", poll_every=3, max_wait=180):
    """upload one file. returns the new asset id as a string"""
    path = Path(path).resolve()
    if not path.is_file():
        raise UploadError(f"File not found: {path.name}")
    if path.stat().st_size > 20 * 1024 * 1024:
        raise UploadError("Roblox uploads max out at 20 MB per file.")
    if (kind or "").lower() == "animation" and path.suffix.lower() == ".fbx":
        # Roblox won't take .fbx animations through uploads: turn Blender's keyframes into a KeyframeSequence first
        try:
            made = anim_rbxmx.convert_file(path)
        except Exception as e:
            raise UploadError(f"Couldn't convert the animation: {str(e)[:150]}") from e
        if not made:
            raise UploadError(f"{path.stem}.anim.json is missing. The helper should run blender-pipeline's "
                              "export_anim_json.py in Blender, then press Upload again. Or import it once in Studio's "
                              "Animation Editor.")
        path = await to_binary(made)
    atype = pick_type(kind, path)
    async with Studio(srv) as st:
        if "open_cloud_invoke" not in st.tools:
            raise UploadError("This Studio MCP can't upload (no open_cloud_invoke). Update Roblox Studio.")
        ids = studio_ids(await st.call("list_roblox_studios", {}))
        if not ids:
            raise UploadError("Open your place in Studio first.")
        sid = ids[0]
        user_id = (await st.call("execute_luau", {"studio_id": sid, "datamodel_type": "Edit",
                                                  "code": 'return game:GetService("StudioService"):GetUserId()'})).strip()
        user_id = re.sub(r"\D", "", user_id)
        if not user_id or user_id == "0":
            raise UploadError("Studio isn't signed in to a Roblox account.")
        req = {"request": {"assetType": atype, "displayName": name[:50], "description": (description or name)[:1000],
                           "creationContext": {"creator": {"userId": user_id}}}}
        txt = await st.call("open_cloud_invoke", {
            "studio_id": sid, "method": "POST", "endpoint": "/assets/v1/assets", "body": json.dumps(req),
            "files": [{"name": "fileContent", "path": str(path)}], "scopes": ["asset:read", "asset:write"]}, timeout=120)
        aid = find_value(txt, "assetId")
        op = find_value(txt, "operationId") or find_value(txt, "path").split("/")[-1]
        waited = 0
        while not aid:
            if not op:
                raise UploadError("Roblox didn't accept the upload: " + txt[:200])
            await asyncio.sleep(poll_every)
            waited += poll_every
            txt = await st.call("open_cloud_invoke", {"studio_id": sid, "method": "GET",
                                                      "endpoint": f"/assets/v1/operations/{op}", "scopes": ["asset:read"]})
            aid = find_value(txt, "assetId")
            if '"error"' in txt and not aid:
                raise UploadError("Roblox rejected it (moderation or a bad file): " + txt[:200])
            if waited >= max_wait:
                raise UploadError("Roblox is still processing it. Try again in a minute.")
        return aid


RULES_CHECK = ('local rs = game:GetService("ReplicatedStorage") local sss = game:GetService("ServerScriptService") '
               'return tostring(rs:FindFirstChild("Shared") ~= nil) .. "," .. tostring(sss:FindFirstChild("Server") ~= nil)')


async def studio_ready(srv):
    """(ok, reason): a place is open in Studio and Rojo has put the game's code in it"""
    try:
        async with Studio(srv) as st:
            ids = studio_ids(await st.call("list_roblox_studios", {}))
            if not ids:
                return False, "Open your game's place in Roblox Studio."
            if "execute_luau" not in st.tools:
                return True, ""
            got = await st.call("execute_luau", {"studio_id": ids[0], "datamodel_type": "Edit", "code": RULES_CHECK})
            if "false" in got.lower():
                return False, "Your code isn't in Studio yet: in Studio press Plugins > Rojo > Connect."
            return True, ""
    except Exception as e:   # can't even reach Studio's MCP
        return False, f"Roblox Studio isn't answering ({str(e)[:80]}). Open Studio with your place."
