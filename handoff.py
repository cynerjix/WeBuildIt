"""Import a Claude Design handoff (a .zip of models, rig files, screenshots and a README of rules) into the game folder,
so the Planner can turn it into a build plan for the Modeler and VFX & Animation helpers.

Unzips safely: no paths outside the folder, no links, size and file-count caps, only known file types.
"""
import io
import re
import stat
import zipfile
from pathlib import PurePosixPath

MAX_FILES = 600
MAX_TOTAL = 250 * 1024 * 1024
MAX_ONE = 60 * 1024 * 1024
KEEP = {".md", ".txt", ".json", ".lua", ".luau", ".html", ".htm", ".js", ".css", ".svg", ".png", ".jpg", ".jpeg",
        ".webp", ".gif", ".obj", ".mtl", ".glb", ".gltf", ".fbx", ".bin", ".rbxm", ".rbxmx", ".csv"}
MODEL_EXT = {".obj", ".glb", ".gltf", ".fbx", ".rbxm", ".rbxmx"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
README_TEXT = 8000


class HandoffError(ValueError):
    pass


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", PurePosixPath(name).stem.lower()).strip("-")
    return s[:40] or "handoff"


def safe_name(name):
    """the path inside the zip, or None when it's something we skip (folders, mac junk, unsafe paths)"""
    n = name.replace("\\", "/")
    if n.endswith("/") or n.startswith("/") or re.match(r"^[A-Za-z]:", n):
        return None
    parts = [p for p in n.split("/") if p not in ("", ".")]
    if not parts or ".." in parts or parts[0] == "__MACOSX" or any(p.startswith(".") for p in parts):
        return None
    return "/".join(parts)


def extract(data, dest):
    """unzip bytes into dest (a new folder). Returns the list of saved files (relative) and the skipped ones."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise HandoffError("That isn't a .zip file")
    infos = z.infolist()
    if len(infos) > MAX_FILES:
        raise HandoffError(f"Too many files ({len(infos)}; max {MAX_FILES})")
    saved, skipped, total = [], [], 0
    for i in infos:
        if i.is_dir():
            continue
        rel = safe_name(i.filename)
        is_link = stat.S_ISLNK(i.external_attr >> 16)
        if rel is None or is_link or PurePosixPath(rel).suffix.lower() not in KEEP:
            skipped.append(i.filename)
            continue
        if i.file_size > MAX_ONE:
            raise HandoffError(f"{rel} is too big (max {MAX_ONE // 2**20} MB per file)")
        total += i.file_size
        if total > MAX_TOTAL:
            raise HandoffError(f"Unzipped size is over {MAX_TOTAL // 2**20} MB")
        out = dest / rel
        if not out.resolve().is_relative_to(dest.resolve()):
            skipped.append(i.filename)
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        with z.open(i) as src:
            body = src.read(MAX_ONE + 1)
        if len(body) > MAX_ONE:   # header lied about the size
            raise HandoffError(f"{rel} is too big")
        out.write_bytes(body)
        saved.append(rel)
    if not saved:
        raise HandoffError("Nothing usable in the zip (expected models, rig files, screenshots or a README)")
    return sorted(saved), skipped


def summarize(dest, files):
    def kind(f):
        low, ext = PurePosixPath(f).name.lower(), PurePosixPath(f).suffix.lower()
        if ext in (".md", ".txt") and re.match(r"(readme|leia|regras|rules)", low):
            return "readme"
        if ext in (".md", ".txt") and re.match(r"(context|contexto|relatorio|report)", low):
            return "context"
        if ext == ".json" and ("rig" in low or "petrig" in low):
            return "rig"
        if ext in MODEL_EXT:
            return "model"
        if ext in IMAGE_EXT:
            return "image"
        if ext in (".html", ".htm"):
            return "prototype"
        if ext in (".lua", ".luau"):
            return "script"
        return "other"
    groups = {}
    for f in files:
        groups.setdefault(kind(f), []).append(f)
    readme = ""
    for f in sorted(groups.get("readme", []), key=lambda f: (f.count("/"), len(f))):
        readme += f"\n--- {f} ---\n" + (dest / f).read_text(errors="replace")
        if len(readme) > README_TEXT:
            break
    return {"files": len(files), "groups": groups, "readme": readme.strip()[:README_TEXT]}


def planner_prompt(rel, s):
    g = s["groups"]
    lst = lambda k, n=40: "\n".join(f"  - {rel}/{f}" for f in g.get(k, [])[:n]) or "  (none)"
    return f"""A Claude Design handoff was imported into {rel}/ ({s['files']} files). Turn it into a build plan for approval.
Read the library page "Claude Design model pipeline" (search_knowledge "claude design handoff") first.

Rules:
- The README's rules are MANDATORY (movement, animation, effects). Copy each one into the matching task's "done when".
- Stay faithful to the designs: each model must match its screenshot/prototype (shape, colors, proportions, baby vs adult).
- One task per model (or per baby+adult pair) for the Modeler: build from the rig file / model file, inside the part and
  joint budgets the handoff states (default: keep it light for phones), no floating or overlapping parts, Model with
  PrimaryPart, joints named like the rig. Model files can go to Roblox with request_asset(file=...).
- Animation and effects tasks for VFX & Animation, following the README; then a Playtester check.
- Unclear or missing info: ask one question, don't guess. Don't change the designs.

README / rules:
{s['readme'] or '(no README found: ask the user for the rules before building animations)'}

Rig files:
{lst('rig')}
Model files:
{lst('model')}
Context / report:
{lst('context')}
Prototype pages:
{lst('prototype', 10)}
Screenshots: {len(g.get('image', []))} in {rel}/ (look at them for each model)
Scripts: {len(g.get('script', []))}"""
