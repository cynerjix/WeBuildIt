"""Model library: your own assets + Roblox Creator Store search.

Creator Store search uses Roblox's public Toolbox API (apis.roblox.com/toolbox-service/v2/assets:search).
Results come back in `creatorStoreAssets`, each with `asset.id`, `asset.name` and `creator.name`.
Thumbnails come from thumbnails.roblox.com. Both run from the host PC; set "roblox_api_key" in config.json
if Roblox ever requires a key (it's sent as x-api-key).
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

SEARCH_URL = "https://apis.roblox.com/toolbox-service/v2/assets:search"
THUMB_URL = "https://thumbnails.roblox.com/v1/assets"
KINDS = {"models": "Model", "pictures": "Decal", "audio": "Audio"}
# the store has no style filter, so a style chip just adds words to the search
STYLE_WORDS = {"stud": "stud", "stylized": "stylized low poly", "realistic": "realistic"}
MODEL_FILES = {".fbx", ".obj", ".rbxm", ".rbxmx"}


class LibraryError(Exception):
    pass


def get_json(url, api_key="", timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "RobloxAgentVillage/1.0", "Accept": "application/json"})
    if api_key:
        req.add_header("x-api-key", api_key)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def parse_store(data, kind):
    items = []
    for it in (data or {}).get("creatorStoreAssets") or []:
        a = it.get("asset") or {}
        aid = a.get("id")
        if not aid:
            continue
        items.append({"source": "store", "id": str(aid), "name": a.get("name") or f"Asset {aid}",
                      "creator": (it.get("creator") or {}).get("name") or "",
                      "description": (a.get("description") or "")[:200], "kind": kind, "thumb": ""})
    return items


def add_thumbs(items, api_key="", fetch=get_json):
    ids = [i["id"] for i in items if i["kind"] != "audio"]
    if not ids:
        return items
    q = urllib.parse.urlencode({"assetIds": ",".join(ids), "size": "420x420", "format": "Png", "isCircular": "false"})
    try:
        data = fetch(THUMB_URL + "?" + q, api_key)
    except Exception:
        return items   # pictures are nice to have; results still work without them
    urls = {str(d.get("targetId")): d.get("imageUrl") for d in data.get("data", []) if d.get("state") == "Completed"}
    for i in items:
        i["thumb"] = urls.get(i["id"], "") or ""
    return items


def search_store(query, kind="models", style="", api_key="", fetch=get_json):
    kind = kind if kind in KINDS else "models"
    words = " ".join(w for w in [query.strip(), STYLE_WORDS.get(style, "")] if w)
    if not words:
        raise LibraryError("Type something to search for, like tree, sword or coin.")
    q = urllib.parse.urlencode({"query": words, "searchCategoryType": KINDS[kind], "maxPageSize": 30})
    try:
        data = fetch(SEARCH_URL + "?" + q, api_key)
    except Exception as e:
        raise LibraryError(f"The Creator Store didn't answer ({str(e)[:120]}). Check your internet, or add a "
                           "roblox_api_key in config.json. Your own assets still work.") from e
    return add_thumbs(parse_store(data, kind), api_key, fetch)


def load_saved(vault: Path):
    try:
        return json.loads((vault / "library.json").read_text())
    except Exception:
        return []


def save_item(vault: Path, item):
    saved = [s for s in load_saved(vault) if not (s.get("source") == item.get("source") and s.get("id") == item.get("id"))]
    keep = {k: str(item.get(k, ""))[:300] for k in ("source", "id", "name", "creator", "kind", "thumb", "description")}
    keep["saved"] = time.time()
    saved.insert(0, keep)
    (vault / "library.json").write_text(json.dumps(saved[:500], indent=1))
    return saved


def unsave_item(vault: Path, source, item_id):
    saved = [s for s in load_saved(vault) if not (s.get("source") == source and s.get("id") == item_id)]
    (vault / "library.json").write_text(json.dumps(saved, indent=1))
    return saved


def own_assets(workspace: Path, vault: Path, assets, previews=(), root: Path = None):
    """everything that's already yours: saved store finds, uploaded assets, Blender exports, approved builds,
    plus the starter pack and library/mine when root (the app folder) is given"""
    out = [dict(s, saved=True) for s in load_saved(vault)]
    if root is not None:
        out += mine_items(root) + starter_items(root)
    for a in assets or []:
        if a.get("assetId"):
            kind = {"image": "pictures", "decal": "pictures", "sound": "audio", "audio": "audio"}.get(str(a.get("kind", "")).lower(), "models")
            out.append({"source": "uploaded", "id": str(a["assetId"]), "name": a.get("name", "asset"), "kind": kind,
                        "creator": "you", "thumb": "", "description": a.get("why", "")[:200]})
    models = workspace / "models"
    if models.is_dir():
        for f in sorted(models.rglob("*")):
            if f.suffix.lower() in MODEL_FILES and f.is_file():
                icon = f.with_suffix(".png")
                out.append({"source": "file", "id": f.relative_to(workspace).as_posix(), "name": f.stem, "kind": "models",
                            "creator": "your helpers", "description": "Made in Blender. Import it with Studio's 3D Importer.",
                            "thumb": "/files/models/" + icon.relative_to(models).as_posix() if icon.exists() else ""})
    lib = workspace / "installers" / "library"
    if lib.is_dir():
        for f in sorted(lib.glob("*.lua")):
            out.append({"source": "installer", "id": f.stem, "name": f.stem.replace("-", " "), "kind": "models",
                        "creator": "approved build", "thumb": "", "description": "Approved build your helpers made."})
    return out


def starter_items(root: Path):
    """the starter pack that ships (and updates) with the app: library/starter.json"""
    try:
        data = json.loads((root / "library" / "starter.json").read_text())
    except Exception:
        return []
    out = []
    for it in data.get("items", []):
        src, iid = it.get("source"), str(it.get("id", ""))
        if src == "starter" and not (root / "library" / "installers" / (iid + ".lua")).is_file():
            continue   # skip entries whose script didn't come with this version
        if src == "store" and not iid.isdigit():
            continue
        out.append({"source": src, "id": iid, "name": it.get("name") or iid, "kind": it.get("kind", "models"),
                    "creator": "starter pack", "thumb": it.get("thumb", ""), "description": it.get("description", "")[:200]})
    return out


def mine_items(root: Path):
    """your own files in library/mine (updates never touch it)"""
    mine = root / "library" / "mine"
    out = []
    if mine.is_dir():
        for f in sorted(mine.iterdir()):
            if f.is_file() and (f.suffix.lower() in MODEL_FILES or f.suffix.lower() == ".lua"):
                out.append({"source": "mine", "id": f.name, "name": f.stem.replace("-", " "), "kind": "models",
                            "creator": "your library folder", "thumb": "",
                            "description": "Script that builds a model." if f.suffix == ".lua" else "Model file from library/mine."})
    return out


def helper_for(item):
    return {"audio": "sound", "pictures": "ui"}.get(item.get("kind"), "modeler")


def add_task_text(item, note=""):
    """the instruction a helper gets when the user presses Add to game"""
    where = f" Put it here: {note.strip()[:300]}." if note.strip() else " Put it where it fits the plan (ask the Planner if unsure)."
    name, src = item.get("name", "asset"), item.get("source")
    if src == "installer":
        return (f"Add the approved build '{name}' to the game: run installers/library/{item['id']}.lua in Studio "
                f"(Edit mode, MCP run code).{where} Playtest, screenshot, report.")
    if src == "file":
        return (f"The user wants {item['id']} in the game. Uploading needs their account, so call request_asset for it "
                f"(kind model, name {name}) with the file path, then wire it in once the id arrives.{where}")
    aid = item.get("id")
    if item.get("kind") == "audio":
        return (f"Add sound rbxassetid://{aid} ('{name}') to the game.{where} Create a Sound with that SoundId, set a sensible "
                f"volume, hook it to the right moment, playtest and report.")
    if item.get("kind") == "pictures":
        return (f"Use image rbxassetid://{aid} ('{name}') in the game.{where} Follow vault/design/style-guide.md, check it "
                f"on a phone-size screen, screenshot and report.")
    by = f" by {item['creator']}" if item.get("creator") else ""
    return (f"Insert Creator Store model {aid} ('{name}'{by}) into the game.{where}\n"
            f"1. In Edit mode use the Studio MCP insert tool, or run code: game:GetService('InsertService'):LoadAsset({aid}), "
            f"then parent its children to a folder in Workspace.\n"
            f"2. SAFETY: free models can hide scripts. Delete every Script, LocalScript and ModuleScript inside it, and list "
            f"what you removed in your report.\n"
            f"3. Anchor it, scale and color it to match vault/design/style-guide.md, keep it inside vault/design/perf-budget.md.\n"
            f"4. Screenshot it in place and report. If it clashes with the style guide, say so instead of forcing it.")
