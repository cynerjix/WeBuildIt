"""Turn downloaded docs and Obsidian vaults into the helpers' reference shelf (library/reference/*.jsonl.gz).

    python tools/build_reference_shelf.py --src /path/to/clones

Only run this to refresh the shelf; the app itself just reads the finished files. Needs PyYAML.
Nothing from the sources is ever run: this reads text only. A source goes in only if its license allows copying,
and a note is dropped if the skill scanner's text rules flag it or it has hidden characters.
"""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skillscan  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "library" / "reference"

# Only vaults that passed a quality read (28 Dec 2026): specific numbers, tested in real games, original work. Looked at and left
# out: zawarudoovaheaven/roblox-dev-vault (says it is not fact-checked), kaffeins-dev-vault (code marked untested),
# MintCodes (generic), Filhao2019 (repeats the docs + a copy of LihFolk), dosetapped (a copy of LihFolk).
# id, repo, title, license, folder with the notes, what to keep, what to skip (regex on the path)
VAULTS = [
    ("lihfolk", "lihfolk-cy/v2-vault", "LihFolk Vault V2", "CC BY 4.0", "LihFolk Vault V2",
     r"^(SYMPTOMS|Glossary)\.md$|^\d\d ", r"^(15|16|17|18|19|26|28|46|50|57) |/images/|^_"),
    ("gamedev", "zawarudoovaheaven/gamedev-vault", "Game-dev vault (zawarudoovaheaven)", "CC BY 4.0", "",
     r"^0[35] ", r"[Aa]gent|[Mm]emory|[Ww]orkflow -"),
    ("hydra", "HydraStomper/roblox-dev-vault-public", "Roblox Dev Vault by HydraStomper", "CC BY 4.0", "",
     r"^0[23] ", r"KAMELVAUL|[Aa]gents?/|[Cc]laude|[Hh]andoff|Skills/"),
    ("design", "filnik/game-design", "Game Design knowledge base by filnik", "MIT", "",
     r"^(topics/(game-design|psychology|ethics)|gallery/games|synthesis|playbook)/", r"README|resource-index|templates/|indie-production"),
    ("idle", "jmyoon1/awesome-incremental-games-analysis", "Incremental games analysis (2,052 games)", "CC BY 4.0", "",
     r"^analysis/(games|patterns|synthesis)/", r"README|_INDEX|platform-playbooks|multi-platform-ship|book-chapter|micronation|save-string-export|rewrite-graveyard|"
     r"games/(css-clicker|godot-project-zero|break-eternity|profectus|the-modding-tree|uclicker|merchant-js)\."),
    # added 28 Dec 2026 with tools/vault_score.py (score in brackets) and a read of samples
    ("vfxcraft", "KanzeroG/roblox-vfx-animation", "Roblox VFX and animation by KanzeroG", "MIT", "",          # 75
     r"^references/", r"tools|playback|asset-library|critic|hollow|README"),
    ("roclicks", "zriptic/roclicks-skills", "RoClicks skills (zriptic)", "MIT", "",                            # 75
     r"^(meshlab|roblox-game-pipeline/references|roblox-ui-maker|roblox-trailer/references|studify/references/style)", r"lanes|SKILL|REVIEW_LOOP|worked|README|luau-api"),
    ("rsix", "XyzinNyan/Xyzins-R6-Animation-skill", "R6 animation notes by Xyzin", "MIT", "", r"^references/", r"$^"),      # 75
    ("rodesigner", "RoDesignerAI/roblox-skills", "RoDesigner Roblox skills", "MIT", "plugins/roblox-skills/skills",         # 74
     r"", r"sources\.md|assets/|game-pipeline|project-intake|dev-workflow|market-research|10-rodesigner"),
    ("impact", "lazyboy1234/roblox-vfx", "Combat VFX timing by lazyboy1234", "MIT", "", r"^references/", r"packs|capture|proof|sources"),   # 74
    ("gamestack", "rondorkerin/gamestack", "gamestack design guides", "MIT", "plugins/gamestack/skills", r"GUIDE\.md$", r"^ai-|headless|engine-router|shaders-and-vfx|3d-graphics"),  # 66
    ("shipped", "rodrigo-guerraa/roblox-hub", "Lessons from shipped games (rodrigo-guerraa)", "MIT", "",       # 62, own part only
     r"^skills/roblox-lessons/references/", r"ai-workflow|studio-mcp"),
    ("intelfy", "Intelfy-Co/virality-skills", "What works in thumbnails (Intelfy)", "MIT", "", r"what-works", r"$^"),       # 61
    # Owner's rule (28 Dec 2026): nothing that can't be used in Roblox. So: no web/Steam/app-store business, other engines, own shaders.
    ("flowrpot", "Flowerpotqq/Flowrpot-Roblox-Skills", "Roblox model and motion skills by Flowrpot", "MIT", "",        # 65
     r"^skills/[^/]+/references/", r"brainstorm|video-references|lessons|LOCAL|README"),
    # 29 Dec 2026, approved by the owner from picture sheets
    ("vfxstandard", "TwitchFizzyyyz/roblox-vfx-skill", "Anime VFX for Roblox by TwitchFizzyyyz (our standard)", "MIT", "skills/roblox-vfx",   # 78
     r"^(SKILL|references/)", r"eyes|reference-library"),
    ("mobileui", "16kfrosty123-eng/roblox-mobile-ui-skills", "Phone UI size and overlap by 16kfrosty123", "MIT", "skills", r"SKILL\.md$", r"$^"),   # 77
    ("studmaps", "SkidderPROMAX/roblox-skills", "Stud models, maps and tycoons by SkidderPROMAX", "MIT", "skills", r"SKILL\.md$", r"business|test-jeu"),   # 76
    ("gamesmith", "ishsharm0/roblox-gamesmith", "Roblox Gamesmith guides", "MIT", "references", r"",                      # 76
     r"^(blender-|assets-pipeline|open-cloud|open-modules|studio-mcp|tooling|research|testing|architecture|visual-review|ui-image-assets|reference-game)"),
    ("importkit", "HonzaVCX/roblox-blender-import-kit", "Blender to Studio without surprises by HonzaVCX", "MIT", "", r"^(SKILL|references/symptoms)", r"$^"),   # 65
    # 29 Dec 2026, second round: animation. Tool commands we can't run are left out
    ("r6cinema", "Temicide/r6-cinematic", "R6 motion and scenes by Temicide", "MIT", "references", r"",                     # 70
     r"^(visual-results|human-benchmark|source-review|production|capture|trackers|benchmark|playback|scene-review|decisions)"),
    ("proanim", "asdgjklnbl/roblox-pro-skills", "Pro animation and creatures by asdgjklnbl", "MIT", "skills", r"references/", r"studio|video|drawing"),   # 63
    ("easyvfx", "VuxSussy/EasyVFX", "Sharp VFX notes by VuxSussy", "MIT", "docs", r"^(sharp-vfx|vfx-grammar|dark-fantasy-vfx|impact|refs/(lotus|dissection|twist|genshin))", r"$^"),   # 71
    ("freevfx", "dan-calin/roblox-ai-vfx", "Roblox VFX first aid by dan-calin", "MIT", "", r"^skills/.*(SKILL|properties)\.md$|^docs/how-to", r"$^"),   # 58
    ("wakunotes", "retrospec13/waku-vfx-roblox", "wakuVFX effect notes by Waku Worldwide", "MIT", "docs", r"^(SET|NEW)", r"$^"),   # 46, goes with the kit
    ("flameskills", "Sncwwy/Roblox-AI-Development-Skills", "Fire and wind skills by Sncwwy", "MIT", "docs", r"^skills", r"$^"),   # 50, goes with A25-A27
    ("luauref", "OnaticDev/Roblox-Luau-Reference", "Roblox Luau Reference by OnaticDev", "MIT", "", r"^README\.md$", r"$^"),
]
DOCS_SKIP = (r"^(education|includes|videos|ip-licensing|creator-programs|assistant|ai|onboarding|get-started|reference|cloud|"
             r"avatar-setup|learn)/|^(affiliates|ai-data-sharing|releases|discovery-faq|creator-rewards|creator-hub|"
             r"early-access-programs|what-is-roblox|platform|creation|generative-AI)\.md$")
MAX_NOTE = 60000


def clean_md(t):
    """plain markdown an AI can read cheaply: no frontmatter, pictures, wiki brackets, html or link targets"""
    t = t.replace("\r\n", "\n")
    t = re.sub(r"\A---\n.*?\n---\n", "", t, flags=re.S)
    parts = re.split(r"(```.*?```)", t, flags=re.S)          # leave code blocks alone
    for i in range(0, len(parts), 2):
        s = parts[i]
        s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
        s = "\n".join(x for x in s.split("\n") if x.count("[[") < 2 or len(re.sub(r"\[\[.*?\]\]|\W|Related", "", x)) > 25)   # only links
        s = re.sub(r"!\[\[[^\]]*\]\]|!\[[^\]]*\]\([^)]*\)", "", s)
        s = re.sub(r"\[\[([^\]|#]*)(?:#[^\]|]*)?\|([^\]]*)\]\]", r"\2", s)
        s = re.sub(r"\[\[([^\]]*)\]\]", r"\1", s)
        s = re.sub(r"\[([^\]]+)\]\((?!http)[^)]*\)", r"\1", s)
        s = re.sub(r"`(?:Class|Datatype|Enum|Library|Global)\.([^`|]+)\|([^`]+)`", r"`\2`", s)
        s = re.sub(r"`(?:Class|Datatype|Library|Global)\.([^`]+)`", r"`\1`", s)
        s = re.sub(r"</?[A-Za-z][^>]{0,600}>", "", s)
        s = re.sub(r"^> \[!\w+\]-?\+? ?", "> ", s, flags=re.M)
        s = s.replace("&nbsp;", " ")
        parts[i] = s
    t = "".join(parts)
    t = re.sub(r"[ \t]+\n", "\n", t)
    # link lists only repeat other notes' titles, so they win searches they shouldn't
    t = re.sub(r"\n#{1,4} (?:\d+\. )?(?:Related|See also|Where this shows up|Related \w+|Sources|Changelog)\b[^\n]*\n.*?(?=\n#{1,4} |\Z)", "\n", t, flags=re.S)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def front(t, key):
    m = re.match(r"\A---\n(.*?)\n---\n", t.replace("\r\n", "\n"), flags=re.S)
    m = m and re.search(rf"^{key}:\s*(.+)$", m.group(1), flags=re.M)
    return m.group(1).strip().strip("'\"") if m else ""


def flagged(text):
    if skillscan.hidden_chars(text):
        return "hidden characters"
    for name, rx in skillscan.COMPILED_TEXT:
        if rx.search(text):
            return name
    return ""


UNSURE = re.compile(r"\b(untested|unverified|not (?:been )?(?:tested|verified|fact-checked))\b", re.I)


def weak(title, text, kind):
    """why a note isn't worth a helper's tokens, or "" """
    if kind == "api":
        return "empty API page" if len(text) < 160 else ""
    if len(text) < 700:
        return "too thin"
    if re.search(r"\bstart here\b|\bindex$|^index\b|open questions|jump straight to", title, re.I):
        return "only an index"
    n = len(text.split())
    if len(re.findall(r"https?://", text)) > max(12, n * 0.03):
        return "only links"
    if len(UNSURE.findall(text)) > max(5, n * 0.006):
        return "mostly unverified"
    if len(re.findall(r"\b(this vault|the vault|frontmatter|note template|SKILL_DIR|subagent)\b", text, re.I)) > max(4, n * 0.004):
        return "about their own setup"
    return ""


def doc(src, path, title, text, url, kind):
    did = f"{src}-{hashlib.sha1(path.encode()).hexdigest()[:8]}"
    return {"id": did, "title": title[:160], "path": path, "url": url, "kind": kind, "text": text[:MAX_NOTE]}


def shingles(t):
    """a fingerprint of the text: a quarter of its 6-word runs, picked by content, so a copy still matches after small edits"""
    w = re.findall(r"[a-z0-9]+", t.lower())
    runs = (" ".join(w[i:i + 6]) for i in range(len(w) - 5))
    return {c for c in map(zlib.crc32, (r.encode() for r in runs)) if c % 4 == 0} if len(w) > 30 else set()


def commit(folder):
    return subprocess.run(["git", "-C", str(folder), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def git_notes(folder):
    """(path, text) of every .md in a clone, without checking anything out"""
    names = subprocess.run(["git", "-C", str(folder), "-c", "core.quotePath=false", "ls-tree", "-r", "--name-only", "-z", "HEAD"],
                           capture_output=True).stdout.decode().split("\0")
    names = [n for n in names if n.lower().endswith(".md")]
    p = subprocess.run(["git", "-C", str(folder), "cat-file", "--batch"], input="".join(f"HEAD:{n}\n" for n in names).encode(),
                       capture_output=True).stdout
    i = 0
    for n in names:
        j = p.index(b"\n", i)
        head = p[i:j].decode().split()
        if head[-1] == "missing":
            i = j + 1
            continue
        size = int(head[2])
        yield n, p[j + 1:j + 1 + size].decode("utf-8", "replace")
        i = j + 1 + size + 1


def vault_docs(v, folder, drops, seen):
    sid, repo, _, _, base, keep, skip = v
    out = []
    for name, raw in git_notes(folder):
        rel = name[len(base) + 1:] if base and name.startswith(base + "/") else ("" if base else name)
        if not rel or not re.search(keep, rel) or re.search(skip, rel):
            continue
        why = flagged(raw)
        text = clean_md(raw)
        latin = len(re.findall(r"[A-Za-z]", text))
        if not why and (len(text) < 400 or latin < len(text) * 0.4):
            why = "too short or not English"
        if not why:
            sh = shingles(text)
            if sh and any(len(sh & o) > 0.6 * min(len(sh), len(o)) for o in seen):
                why = "copy of a note we already have"
            else:
                seen.append(sh)
        if why:
            drops[why] = drops.get(why, 0) + 1
            continue
        h = re.match(r"# +(.+)\n", text)
        stem = Path(rel).stem
        if h:
            title = h.group(1).strip()
        else:      # no heading: "3h-ground-slam" in the skill roblox-feel-audio-vfx -> "ground slam (roblox feel audio vfx)"
            title = re.sub(r"^\d+[a-z]?[-_ ]", "", Path(rel).parent.name if stem in ("SKILL", "GUIDE", "README") else stem)
            top = rel.split("/")[0]
            title = re.sub(r"[-_]", " ", title + (f" ({top})" if "/" in rel and stem not in ("SKILL", "GUIDE", "README") else ""))
        title, body = re.sub(r"[*`#]", "", title), text[h.end():].strip() if h else text
        parts = [("", body)]
        if len(body) > MAX_NOTE:      # one giant page: a note per chapter
            chunks = re.split(r"\n## +([^\n]+)\n", "\n" + body)
            parts = [(chunks[i], chunks[i + 1]) for i in range(1, len(chunks) - 1, 2) if len(chunks[i + 1]) > 400]
        for name, t in parts:
            name = re.sub(r"[*`#]", "", name).strip()
            why = weak(name or title, t, "note")
            if why:
                drops[why] = drops.get(why, 0) + 1
                continue
            out.append(doc(sid, rel + ("#" + name if name else ""), f"{title}: {name}" if name else title, t.strip(),
                           f"https://github.com/{repo}", "note"))
    return out


# ---------- official docs ----------
def one_line(s, n=300):
    s = clean_md(s or "")
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def api_doc(y, kind, rel, samples):
    name = y["name"]
    L = [one_line(y.get("summary"), 500)]
    if y.get("inherits"):
        L.append("Inherits: " + ", ".join(y["inherits"]))
    if y.get("tags"):
        L.append("Tags: " + ", ".join(y["tags"]))
    if y.get("deprecation_message"):
        L.append("DEPRECATED: " + one_line(y["deprecation_message"]))
    d = clean_md(y.get("description") or "")
    if d and one_line(d, 9999) != L[0]:
        L += ["", "## About", d[:5000]]
    for key, head in (("constructors", "Constructors"), ("properties", "Properties"), ("methods", "Methods"), ("functions", "Functions"),
                      ("events", "Events"), ("callbacks", "Callbacks"), ("constants", "Constants"), ("math_operations", "Math"),
                      ("items", "Items")):
        rows = []
        for m in y.get(key) or []:
            sig = str(m.get("name") or m.get("operation") or "")
            if "parameters" in m:
                sig += "(" + ", ".join(f"{p['name']}: {p.get('type') or 'any'}" + (f" = {p['default']}" if p.get("default") not in (None, "") else "")
                                       for p in m["parameters"] or []) + ")"
            ret = ", ".join(str(r.get("type")) for r in m.get("returns") or [] if r.get("type"))
            typ = ret or m.get("type") or ""
            if key == "items":
                typ = str(m.get("value", ""))
            tags = [t for t in m.get("tags") or [] if t in ("Yields", "Deprecated", "ReadOnly", "NotReplicated", "PluginSecurity", "Hidden")]
            sec = m.get("security")
            sec = sec if isinstance(sec, str) else (sec or {}).get("write") if isinstance(sec, dict) else ""
            if sec and sec != "None":
                tags.append(str(sec))
            if m.get("deprecation_message"):
                tags.append("Deprecated: " + one_line(m["deprecation_message"], 120))
            rows.append(f"- `{sig}`" + (f" → {typ}" if typ else "") + (f" [{', '.join(tags)}]" if tags else "") + f": {one_line(m.get('summary'), 220)}")
        if rows:
            L += ["", f"## {head}"] + rows
    ex = [samples[s] for s in (y.get("code_samples") or []) if s in samples][:1]
    if ex:
        L += ["", "## Example", "```lua", ex[0][:2500], "```"]
    return doc("api", rel, name if kind != "enum" else f"Enum.{name}", "\n".join(L),
               f"https://create.roblox.com/docs/reference/engine/{rel.split('.')[0]}", "api")


def official(folder, drops):
    import yaml
    load = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    base, out = folder / "content" / "en-us", []
    samples = {}
    for f in (base / "reference" / "engine").parent.rglob("*.lua"):
        samples[f.stem] = f.read_text(encoding="utf-8", errors="replace").strip()
    for f in (folder / "content").rglob("code-samples/**/*.lu*"):
        samples[f.stem] = f.read_text(encoding="utf-8", errors="replace").strip()
    for sub, kind in (("classes", "class"), ("datatypes", "datatype"), ("libraries", "library"), ("globals", "global"), ("enums", "enum")):
        for f in sorted((base / "reference" / "engine" / sub).glob("*.yaml")):
            y = yaml.load(f.read_text(encoding="utf-8"), Loader=load)
            d = api_doc(y, kind, f"{sub}/{f.name}", samples)
            why = weak(d["title"], d["text"], "api")
            if why:
                drops[why] = drops.get(why, 0) + 1
            else:
                out.append(d)
    for f in sorted(base.rglob("*.md")):
        rel = f.relative_to(base).as_posix()
        if re.search(DOCS_SKIP, rel):
            continue
        raw = f.read_text(encoding="utf-8", errors="replace")
        text = clean_md(raw)
        why = flagged(raw) or weak(front(raw, "title"), text, "guide")
        if why:
            drops[why] = drops.get(why, 0) + 1
            continue
        out.append(doc("docs", rel, front(raw, "title") or f.stem, (front(raw, "description") + "\n\n" + text).strip(),
                       f"https://create.roblox.com/docs/{rel[:-3]}", "guide"))
    return out


def write(name, docs, folder=OUT):
    folder.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n" for d in docs).encode("utf-8")
    p = folder / f"{name}.jsonl.gz"
    with open(p, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", filename="", mtime=0) as g:   # same input = same file
        g.write(data)
    return p.stat().st_size, len(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    src = Path(ap.parse_args().src)
    index, drops, seen = [], {}, []
    d = {}
    docs = official(src / "creator-docs", d)
    size = write("roblox-docs", docs)
    index.append({"file": "roblox-docs.jsonl.gz", "title": "Roblox Creator Docs and API", "repo": "https://github.com/Roblox/creator-docs",
                  "license": "CC BY 4.0 (text), MIT (code)", "commit": commit(src / "creator-docs"), "official": True, "count": len(docs)})
    print("official", len(docs), size, d)
    for v in VAULTS:
        folder = src / "vaults" / v[1].replace("/", "_")
        d = {}
        docs = vault_docs(v, folder, d, seen)
        size = write(v[0], docs)
        index.append({"file": f"{v[0]}.jsonl.gz", "title": v[2], "repo": f"https://github.com/{v[1]}", "license": v[3],
                      "commit": commit(folder), "official": False, "count": len(docs)})
        print(v[0], len(docs), size, d)
    (OUT / "index.json").write_text(json.dumps({"about": "Reference shelf: official docs and vault notes, text only, shortened and "
                                                "cleaned up by tools/build_reference_shelf.py.", "sources": index}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
