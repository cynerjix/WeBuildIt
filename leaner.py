"""Fewer tokens per helper job: short task briefs for fresh conversations, long tool results cut (full copy on disk),
smaller screenshots, and a model choice by role and task instead of by one word. Plain code, no AI calls."""
import base64
import io
import re
import time

TEXT_LIMIT = 9000          # characters of one Studio/Blender tool result a helper sees
KEEP_HEAD, KEEP_TAIL = 5200, 2600
SHOT_EDGE = 1024           # longest side of a screenshot, in pixels
SHOT_EDGE_SHARP = 1400     # for helpers that judge small details
SHARP_EYES = {"critic", "ui", "playtester", "bugtester", "artist"}
KEEP_FILES = 80            # newest full copies kept on disk
PROBLEM = re.compile(r"\b(error|exception|failed|failure|traceback|stack begin|attempt to|warning|infinite yield)\b", re.I)

# never cut these: a helper that reads half a script could write half a script back
WHOLE = re.compile(r"source|script(?!_profiler)|code|luau|docs|skills|figma", re.I)

STRONG_ROLES = ["planner", "critic", "scripter", "security"]   # config "strong_roles" replaces this list


def model_tier(aid, retry=False, quick=False, strong_roles=None):
    """strong = planning, judging and game logic, or a job that already failed once. Everything else starts simple."""
    if quick:
        return "simple"
    return "strong" if retry or aid in (STRONG_ROLES if strong_roles is None else strong_roles) else "simple"


def short_text(text, name, limit=TEXT_LIMIT):
    """start + every problem line from the middle (up to 40) + end. The note says where the full text is"""
    if len(text) <= limit:
        return text
    head, tail = text[:KEEP_HEAD], text[-KEEP_TAIL:]
    middle = text[KEEP_HEAD:-KEEP_TAIL]
    bad, used = [], 0
    for line in middle.splitlines():
        if PROBLEM.search(line):
            line = line[:240]
            if len(bad) == 40 or used + len(line) > 3000:
                bad.append("(more problem lines in the full copy)")
                break
            bad.append(line)
            used += len(line)
    note = f"\n\n[... {len(middle):,} characters cut to save tokens. Full copy: {name} (Grep it, or Read it in parts)"
    note += (". Lines with problems from the cut part:\n" + "\n".join(bad) + "\n...]\n\n") if bad else ". No error or warning lines in the cut part ...]\n\n"
    return head + note + tail


def small_picture(data, edge):
    """base64 picture -> (base64, mime) at most `edge` pixels on its longest side, or None when it's fine as it is"""
    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(data)))
    if max(im.size) <= edge:
        return None
    im.thumbnail((edge, edge), Image.LANCZOS)
    out = io.BytesIO()
    im.convert("RGB").save(out, "JPEG", quality=88)
    return base64.b64encode(out.getvalue()).decode(), "image/jpeg"


def _picture(part):
    src = part.get("source") if isinstance(part.get("source"), dict) else None
    return (src.get("data") if src else part.get("data")) if part.get("type") == "image" else None


def trim_result(parts, folder, shown, aid, tool=""):
    """MCP result parts -> smaller parts, or None if nothing had to change. Full versions go to `folder`;
    `shown` is that folder's path the way the helper would open it."""
    if isinstance(parts, str):
        parts, was_text = [{"type": "text", "text": parts}], True
    else:
        was_text = False
    if not isinstance(parts, list):
        return None
    out, changed = [], False
    stamp = f"{aid}-{int(time.time() * 1000)}"
    for i, p in enumerate(parts):
        if isinstance(p, dict) and p.get("type") == "text" and len(p.get("text") or "") > TEXT_LIMIT and not WHOLE.search(tool):
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{stamp}-{i}.txt").write_text(p["text"], encoding="utf-8")
            p, changed = {**p, "text": short_text(p["text"], f"{shown}/{stamp}-{i}.txt")}, True
        elif isinstance(p, dict) and _picture(p):
            data = _picture(p)
            small = small_picture(data, SHOT_EDGE_SHARP if aid in SHARP_EYES else SHOT_EDGE)
            if small:
                folder.mkdir(parents=True, exist_ok=True)
                raw = base64.b64decode(data)
                name = f"{stamp}-{i}." + ("png" if raw[1:4] == b"PNG" else "jpg")
                (folder / name).write_bytes(raw)
                if isinstance(p.get("source"), dict):
                    p = {**p, "source": {**p["source"], "data": small[0], "media_type": small[1]}}
                else:
                    p = {**p, "data": small[0], "mimeType": small[1]}
                out.append(p)
                p, changed = {"type": "text", "text": f"[Picture made smaller. Full size: {shown}/{name}]"}, True
        out.append(p)
    if not changed:
        return None
    for old in sorted(folder.glob("*"), key=lambda f: f.stat().st_mtime)[:-KEEP_FILES]:
        old.unlink(missing_ok=True)
    return out[0]["text"] if was_text else out


def brief(jobs, notes, todo, limit=1500):
    """what a helper needs to know at the start of a fresh conversation. jobs = its newest finished jobs (newest first)"""
    lines = []
    for j in jobs[:3]:
        lines.append(f"- {j.get('status', '')}: {_one_line(j.get('task'), 130)} -> {_one_line(j.get('result'), 190)}"
                     + (f" (files: {', '.join(j['files'][:6])})" if j.get("files") else ""))
    if notes:
        lines.append("Your last notes: " + " / ".join(_one_line(n, 160) for n in notes[-3:]))
    if todo:
        lines.append("Still on your list after this: " + "; ".join(_one_line(t, 90) for t in todo[:4]))
    if not lines:
        return ""
    return ("[New task, new conversation. What you did before, so you don't redo or break it:\n" + "\n".join(lines))[:limit] + "\n]\n"


def _one_line(s, n):
    s = re.sub(r"\s+", " ", re.sub(r"^\s*(\[[^\]]*\]\s*|DONE:\s*)+", "", str(s or ""))).strip()
    return s if len(s) <= n else s[:n - 1] + "…"
