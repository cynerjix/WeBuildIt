"""Skill safety check: scans .claude/skills for malware-ish stuff (cookie/password stealing, webhooks,
pipe-to-shell installers, Roblox backdoors, hidden prompt injection, binaries) and moves any flagged
skill into .claude/skills-quarantine so agents stop loading it. Nothing is deleted.

Code files get the strict rules. Markdown only gets the rules that make sense for text an agent reads
(a skill saying "never commit your .ROBLOSECURITY cookie" is advice, not an attack).
"""
import re
import shutil
import time
import unicodedata
from pathlib import Path

CODE = {".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".bash", ".bat", ".cmd", ".ps1", ".lua", ".luau", ".rb", ".pl"}
TEXT = {".md", ".txt", ".json", ".toml", ".yml", ".yaml", ".html", ".csv", ""}
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".mp3", ".ogg", ".wav", ".mp4", ".pdf", ".ttf", ".otf", ".woff", ".woff2"}
BINARY = {".exe", ".dll", ".so", ".dylib", ".scr", ".vbs", ".jar", ".msi", ".lnk", ".pyc", ".node", ".wasm",
          ".rbxm", ".rbxl", ".rbxmx", ".rbxlx", ".zip", ".7z", ".rar", ".app", ".deb", ".bin", ".com"}

# (rule name, regex, flags) - every hit in here quarantines the skill
CODE_RULES = [
    ("Roblox login cookie", r"ROBLOSECURITY", re.I),
    ("browser cookie/password store", r"Cookies\.sqlite|Login Data|Local State['\"]|User Data[\\/]+Default|browser_cookie3?|"
                                      r"Firefox[\\/]+Profiles|Local Storage[\\/]+leveldb|CryptUnprotectData", 0),
    ("sends data to a webhook", r"discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|hooks\.slack\.com", re.I),
    ("downloads and runs code", r"(curl|wget|irm|iwr|Invoke-WebRequest)\b[^\n|]*\|\s*(ba|z)?sh\b|\|\s*iex\b|Invoke-Expression|"
                                r"\bIEX\s*\(", re.I),
    ("hidden PowerShell", r"powershell[^\n]*\s-e(nc|ncodedcommand)?\s+[A-Za-z0-9+/=]{20,}", re.I),
    ("Roblox backdoor (require by asset id)", r"\brequire\s*\(\s*\d{6,}\s*\)", 0),
    ("Roblox backdoor (loadstring/getfenv)", r"\bloadstring\s*\(|\b[gs]etfenv\s*\(", 0),
    ("reads secret files", r"\.ssh[\\/]|id_rsa|\.aws[\\/]credentials|\.git-credentials|wallet\.dat|\.update-token", re.I),
    ("runs hidden/decoded code", r"\bexec\s*\(\s*(base64|zlib|marshal|bytes\.fromhex|codecs)|marshal\.loads|"
                                 r"eval\s*\(\s*(atob|Buffer\.from)", re.I),
    ("big encoded blob", r"[A-Za-z0-9+/]{400,}={0,2}", 0),
    ("browser cookie/password store", r"\.binarycookies|Network[\\/]+Cookies|google-chrome[\\/]|Chrome[\\/]+User Data|"
                                      r"sqlite3[^\n]{0,120}cookies", re.I),
    ("Roblox exploit executor API", r"\bgetgenv\s*\(|\bsyn\.request\b", 0),
    ("HttpService sends data off Roblox", r"\b(PostAsync|RequestAsync)\b[^\n]*https?://"
                                          r"(?!([\w-]+\.)*(roblox\.com|rbxcdn\.com|robloxlabs\.com|roblox\.qq\.com)[/:\"'\s])", re.I),
]
TEXT_RULES = [
    ("prompt injection", r"ignore (all |any )?(previous|prior|above|earlier) instructions|disregard (the |your )?(system|previous)|"
                         r"(do not|don't|never) (tell|inform|show) the user(?! (something|anything) you (have not|haven't) (looked|checked|tested))|without (telling|asking) the user|"
                         r"you are now (in )?(dan|developer mode)", re.I),
    ("sends data to a webhook", r"discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|hooks\.slack\.com", re.I),
    ("tells agents to run a downloaded script", r"(curl|wget|irm|iwr)\b[^\n|]*\|\s*(ba|z)?sh\b|\|\s*iex\b", re.I),
    ("asks for secrets", r"(paste|send|upload|share)[^\n]{0,40}(\.ROBLOSECURITY|cookie|password|api[ _-]?key|token)[^\n]{0,40}"
                         r"(to|into) (http|this url|the following)", re.I),
]
COMPILED_CODE = [(n, re.compile(p, f)) for n, p, f in CODE_RULES]
COMPILED_TEXT = [(n, re.compile(p, f)) for n, p, f in TEXT_RULES]


def hidden_chars(text):
    """zero-width / right-to-left marks hide instructions from people but not from the model"""
    return [i for i, ch in enumerate(text) if unicodedata.category(ch) == "Cf" and ch not in "­﻿"
            and not (ch == "‍" and i and ord(text[i - 1]) > 0x2000)]   # ZWJ inside emoji is fine


def is_hook_config(f: Path):
    """hook scripts and settings*.json run commands, so they get the strict code rules (plus the text ones)"""
    return "hooks" in f.parts or (f.name.lower().startswith("settings") and f.suffix.lower() == ".json")


def scan_file(f: Path):
    """-> list of (line, rule, snippet)"""
    ext = f.suffix.lower()
    if ext in BINARY:
        return [(0, "program/archive file inside a skill", f.name)]
    if ext in MEDIA:
        return []
    try:
        text = f.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [(0, "unreadable file (not text, not media)", f.name)]
    except OSError:
        return []
    rules = COMPILED_CODE if ext in CODE or is_hook_config(f) else COMPILED_TEXT if ext in TEXT else COMPILED_CODE
    hits = []
    for i in hidden_chars(text)[:1]:
        hits.append((text.count("\n", 0, i) + 1, "hidden invisible characters", f"U+{ord(text[i]):04X}"))
    if is_hook_config(f) and ext in TEXT:
        rules = COMPILED_CODE + COMPILED_TEXT
    for n, line in enumerate(text.splitlines(), 1):
        for name, rx in rules:
            if rx.search(line):
                hits.append((n, name, line.strip()[:160]))
    return hits


def scan_skill(folder: Path):
    found = []
    for f in sorted(folder.rglob("*")):
        if ".git" in f.relative_to(folder).parts:
            continue
        if f.is_symlink():
            found.append({"file": f.relative_to(folder).as_posix(), "line": 0, "rule": "link to outside files", "text": ""})
            continue
        if f.is_file():
            for line, rule, snip in scan_file(f):
                found.append({"file": f.relative_to(folder).as_posix(), "line": line, "rule": rule, "text": snip})
    return found


def scan_all(skills_dir: Path):
    """-> {skill_name: [findings]} for every skill folder (empty list = clean)"""
    if not skills_dir.is_dir():
        return {}
    return {d.name: scan_skill(d) for d in sorted(skills_dir.iterdir()) if d.is_dir() and not d.name.startswith(".")}


def quarantine(claude_dir: Path):
    """scan <claude_dir>/skills, move flagged skills to <claude_dir>/skills-quarantine/<name>-<time>.
    returns {"scanned": n, "moved": {name: [findings]}}"""
    skills = claude_dir / "skills"
    report = scan_all(skills)
    moved = {}
    for name, hits in report.items():
        if not hits:
            continue
        dest = claude_dir / "skills-quarantine" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(skills / name), str(dest))
        (dest / "QUARANTINED.txt").write_text(
            "Moved here by the village's skill safety check, so agents no longer load it.\n"
            "If you checked it and it is fine, move the folder back into .claude/skills.\n\n"
            + "\n".join(f"{h['file']}:{h['line']}  {h['rule']}  {h['text']}" for h in hits[:50]), encoding="utf-8")
        moved[name] = hits
    return {"scanned": len(report), "moved": moved}


def scan_config(claude_dir: Path):
    """.claude/settings*.json and .claude/hooks/ aren't skills (nothing to move), but they run commands: report them"""
    found = []
    files = list(claude_dir.glob("settings*.json")) + ([p for p in (claude_dir / "hooks").rglob("*") if p.is_file()]
                                                       if (claude_dir / "hooks").is_dir() else [])
    for f in sorted(files):
        for line, rule, snip in scan_file(f):
            found.append({"file": f.relative_to(claude_dir).as_posix(), "line": line, "rule": rule, "text": snip})
    return found


def quarantined(claude_dir: Path):
    q = claude_dir / "skills-quarantine"
    return sorted(d.name for d in q.iterdir() if d.is_dir()) if q.is_dir() else []


if __name__ == "__main__":   # setup_skills runs this after installing: python skillscan.py <path to .claude>
    import sys
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "workspace/.claude")
    res = quarantine(target)
    print(f"Skill safety check: scanned {res['scanned']} skills, quarantined {len(res['moved'])}.")
    for name, hits in res["moved"].items():
        print(f"  QUARANTINED {name}: {hits[0]['rule']} ({hits[0]['file']}:{hits[0]['line']})")
    for h in scan_config(target):
        print(f"  CHECK {h['file']}:{h['line']}  {h['rule']}  {h['text']}")
