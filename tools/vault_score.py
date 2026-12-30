"""Is this vault good enough for the helpers? Scores a repo of notes 0-100 without an AI and without running anything in it.

    python tools/vault_score.py owner/repo [owner/repo ...]      download the text safely, then score
    python tools/vault_score.py --dir path/to/clone              score something already downloaded
    add --json for machine output, --keep DIR to keep the downloads there

What it measures (and why): the good vaults had exact numbers, said what was tested, linked sources, had code that compiles and
were not copies. The bad ones were long, generic and often said "untested" themselves.
The score only sorts the pile. Someone still reads five notes before anything goes into the app (see the vault-finder skill).
"""
import argparse
import gzip
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import skillscan  # noqa: E402
from build_reference_shelf import clean_md, shingles  # noqa: E402

OPEN = [("CC0", r"CC0 1\.0|CC0-1\.0|public domain dedication|This is free and unencumbered"), ("MIT", r"MIT License|Permission is hereby granted, free of charge"),
        ("Apache-2.0", r"Apache License"), ("BSD", r"Redistribution and use in source and binary forms"), ("ISC", r"ISC License")]
CLOSED = [("NonCommercial", r"NonCommercial|BY-NC"), ("NoDerivatives", r"NoDerivatives|BY-ND"), ("GPL", r"GNU (AFFERO |LESSER )?GENERAL PUBLIC"),
          ("ShareAlike", r"ShareAlike|BY-SA"), ("all rights reserved", r"all rights reserved")]
NUM = re.compile(r"(?<![\w.#])\d+(?:\.\d+)?\s?(?:ms|s|sec(?:onds?)?|min(?:utes?)?|studs?|px|%|x|fps|Hz|KB|MB|tris?|triangles|frames?|f|degrees|°)(?![a-z0-9])")
TESTED = re.compile(r"\b(we (?:measured|tested|found|shipped)|measured|tested (?:in|on|with|at)|in (?:our|my|the shipped) (?:game|project)|playtest(?:ed|ers)|before[:/ ].{0,40}after|"
                    r"\d+ (?:players|testers|runs|sessions)|frame \d+|line[s]? \d+)", re.I)
UNSURE = re.compile(r"\b(untested|unverified|not (?:been )?(?:tested|verified|fact-checked)|design_only|confidence: low|todo|tbd|placeholder|lorem)\b", re.I)
FLUFF = re.compile(r"\b(in today's|it's important to|plays a (?:crucial|vital)|delve|unlock the (?:power|potential)|game-?changer|seamless(?:ly)?|elevate your|"
                   r"robust and scalable|best practices? (?:include|are)|ensure (?:that )?(?:your|the) (?:game|code) is)\b", re.I)
PITFALL = re.compile(r"\b(common mistakes?|pitfalls?|gotchas?|avoid:|don't|instead of|symptom|why it|because)\b", re.I)
SOURCE = re.compile(r"https?://(?!github\.com/[\w-]+/?\s)[\w./-]{12,}|\(\w+ (?:et al\.,? )?\d{4}\)|DevForum|GDC")
SKIP_FILES = re.compile(r"(^|/)(\.github|\.obsidian|node_modules|templates?|_templates)/|(^|/)(CHANGELOG|CONTRIBUTING|CODE_OF_CONDUCT|SECURITY|LICENSE|CLAUDE|AGENTS|GEMINI)[^/]*$", re.I)


def license_of(files):
    """(name, may we ship it?). Closed terms win over open ones in the same file: mixed licenses need a person."""
    texts = [t for n, t in files if re.search(r"^(LICEN[CS]E|COPYING)[^/]*$", n, re.I)]
    if not texts:
        return "none", False
    t = "\n".join(texts)
    bad = [n for n, rx in CLOSED if re.search(rx, t, re.I)]
    good = [n for n, rx in OPEN if re.search(rx, t)]
    if re.search(r"Attribution 4\.0|CC[ -]BY[ -]4\.0", t) and not bad:
        good.append("CC BY 4.0")
    if bad:
        return "mixed: " + ", ".join(good + bad) if good or "Attribution" in t else ", ".join(bad), False
    return (", ".join(good), True) if good else ("unknown", False)


def luau_ok(blocks):
    """share of code blocks that compile, or None when there's no compiler here or too little code"""
    exe = shutil.which("luau-compile")
    blocks = [b for b in blocks if len(b) > 80 and "..." not in b and "…" not in b][:60]
    if not exe or len(blocks) < 5:
        return None
    ok = 0
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "a.luau"
        for b in blocks:
            f.write_text(b, encoding="utf-8")
            try:
                ok += subprocess.run([exe, "--null", str(f)], capture_output=True, timeout=10).returncode == 0
            except subprocess.TimeoutExpired:
                pass
    return ok / len(blocks)


def shelf_shingles(skip_repo=""):
    out = []
    folder = ROOT / "library" / "reference"
    if not (folder / "index.json").exists():
        return out
    for s in json.loads((folder / "index.json").read_text(encoding="utf-8"))["sources"]:
        if skip_repo and skip_repo.lower() in s["repo"].lower():
            continue
        with gzip.open(folder / s["file"], "rt", encoding="utf-8") as f:
            out += [shingles(json.loads(line)["text"]) for line in f]
    return out


def squash(x, good):
    """0..1, reaching about 0.8 at `good`"""
    return 1 - 0.2 ** (max(0.0, x) / good)


def score(files, known=None):
    """files = [(path, text)] of a repo. -> dict with the score, the parts and the reasons"""
    lic, may = license_of(files)
    danger = []
    for n, t in files:
        ext = Path(n).suffix.lower()
        rules = skillscan.COMPILED_CODE if ext in skillscan.CODE else skillscan.COMPILED_TEXT if ext in skillscan.TEXT else []
        danger += [f"{n}: {r}" for r, rx in rules if rx.search(t)]
        if ext == ".md" and skillscan.hidden_chars(t):
            danger.append(f"{n}: hidden characters")
    notes, code = [], []
    for n, t in files:
        if not n.lower().endswith((".md", ".mdx")) or SKIP_FILES.search(n) or n.lower() == "readme.md" and len(files) > 40:
            continue
        code += re.findall(r"```(?:lua|luau)\n(.*?)```", t, re.S)
        c = clean_md(t)
        if len(c) >= 500 and len(re.findall(r"[A-Za-z]", c)) > len(c) * 0.45:
            notes.append((n, c))
    out = {"license": lic, "may_ship": may, "danger": danger[:12], "notes": len(notes), "words": sum(len(c.split()) for _, c in notes)}
    if len(notes) < 3 and out["words"] < 4000:
        return {**out, "score": 0, "verdict": "skip", "why": ["too few readable English notes"], "parts": {}}
    kw = max(1.0, out["words"] / 1000)
    share = lambda rx: sum(bool(rx.search(c)) for _, c in notes) / len(notes)     # noqa: E731
    # copies: against what the shelf already has, and against itself
    known = known if known is not None else shelf_shingles()
    owner = {}
    for i, sh in enumerate(known):
        for x in sh:
            owner.setdefault(x, i)
    mine, dup, inner = {}, 0, 0
    for _, c in notes:
        sh = shingles(c)
        if not sh:
            continue
        hits = {}
        for x in sh:
            if x in owner:
                hits[owner[x]] = hits.get(owner[x], 0) + 1
        dup += bool(hits) and max(hits.values()) > 0.4 * len(sh)
        inner += sum(x in mine for x in sh) > 0.5 * len(sh)
        mine.update(dict.fromkeys(sh))
    dup, inner = dup / len(notes), inner / len(notes)
    compiles = luau_ok(code)
    nums = sum(len(NUM.findall(c)) for _, c in notes) / kw
    parts = {
        "exact numbers": squash(nums, 9) * 26,
        "evidence": (squash(share(TESTED), 0.45) * 0.6 + squash(share(SOURCE), 0.5) * 0.4) * 24,
        "explains why": squash(share(PITFALL), 0.55) * 14,
        "depth": squash(statistics.median(len(c) for _, c in notes), 4500) * 16,
        "code compiles": (compiles if compiles is not None else 0.6) * 10,
        "size": squash(len(notes), 40) * 10,
    }
    minus = {"says untested": min(25, share(UNSURE) * 40), "copies": dup * 45, "repeats itself": inner * 25,
             "filler words": min(12, sum(len(FLUFF.findall(c)) for _, c in notes) / kw * 8)}
    total = max(0, round(sum(parts.values()) - sum(minus.values())))
    why = [f"{nums:.1f} exact values per 1,000 words", f"{share(TESTED):.0%} of notes show testing, {share(SOURCE):.0%} link a source",
           f"typical note {int(statistics.median(len(c) for _, c in notes))} characters"]
    if compiles is not None:
        why.append(f"{compiles:.0%} of code samples compile")
    why += [f"{k}: -{v:.0f}" for k, v in minus.items() if v >= 2]
    verdict = "skip" if total < 50 else "maybe" if total < 58 else "read it"
    if verdict != "skip" and not may:
        verdict += ", license!"
    return {**out, "score": total, "verdict": verdict, "why": why, "parts": {k: round(v, 1) for k, v in {**parts, **{k: -v for k, v in minus.items()}}.items()}}


def read_repo(folder):
    """text files straight from git, nothing checked out, nothing run"""
    git = ["git", "-C", str(folder), "-c", "core.quotePath=false", "-c", "gc.auto=0"]
    rows = subprocess.run(git + ["ls-tree", "-r", "-z", "HEAD"], capture_output=True, check=True).stdout.decode("utf-8", "replace").split("\0")
    want = []
    for r in rows:
        if "\t" in r:
            meta, name = r.split("\t", 1)
            if meta.split()[1] == "blob" and (Path(name).suffix.lower() in skillscan.TEXT | skillscan.CODE | {".mdx"} or re.match(r"LICEN|COPYING", name, re.I)):
                want.append((name, meta.split()[2]))
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}      # files over the size limit were never downloaded: leave them out
    have = subprocess.run(git + ["cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"], input="".join(s + "\n" for _, s in want).encode(),
                          capture_output=True, env=env).stdout.decode().split("\n")
    want = [(n, s) for (n, s), line in zip(want, have) if line.startswith(s + " blob")]
    data = subprocess.run(git + ["cat-file", "--batch"], input="".join(s + "\n" for _, s in want).encode(), capture_output=True, env=env).stdout
    out, i = [], 0
    for name, _ in want:
        j = data.index(b"\n", i)
        size = int(data[i:j].split()[2])
        out.append((name, data[j + 1:j + 1 + size].decode("utf-8", "replace")))
        i = j + 1 + size + 1
    return out


def fetch(repo, dest):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise SystemExit(f"Not a GitHub repo name: {repo}")
    folder = Path(dest) / repo.replace("/", "_")
    if not folder.exists():
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "clone", "-q", "--depth", "1", "--filter=blob:limit=400k", "--no-checkout",
                        f"https://github.com/{repo}", str(folder)], check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=240)
    return folder


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repos", nargs="*")
    ap.add_argument("--dir", action="append", default=[])
    ap.add_argument("--keep", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    tmp = a.keep or tempfile.mkdtemp(prefix="vaults-")
    Path(tmp).mkdir(parents=True, exist_ok=True)
    res = []
    for r in a.repos + a.dir:
        try:
            folder = Path(r) if r in a.dir else fetch(r, tmp)
            name = folder.name if r in a.dir else r
            res.append({"repo": name, **score(read_repo(folder), shelf_shingles(name.replace("_", "/", 1)))})
        except Exception as e:
            res.append({"repo": r, "score": -1, "verdict": "failed", "why": [str(e)[:160]], "license": "?", "danger": [], "notes": 0})
    res.sort(key=lambda x: -x["score"])
    if a.json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
    for x in [] if a.json else res:
        print(f"{x['score']:>3}  {x['verdict']:<20} {x['repo']}  ({x['license']}, {x['notes']} notes)\n       " + "; ".join(x["why"]))
        for d in x["danger"][:3]:
            print("       ⚠️ " + d)
    if not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
