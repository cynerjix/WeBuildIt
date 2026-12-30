"""Watch a gameplay video for a game study, using claude-video's watch.py (vendor/watch, MIT).

Two engines (the user chose both):
- local: yt-dlp + ffmpeg on this PC → timestamped frames (scene changes) + captions. Frames become evidence you can
  open; the downloaded video is deleted afterwards.
- gemini: only when the user put "gemini_api_key" in config.json themselves. Google's Gemini watches the link and
  returns timestamped notes (no frames). The key goes to the subprocess environment only, never to logs or prompts.
Captions only: no speech transcription (WATCH_WHISPER_BACKEND=none).
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
WATCH = ROOT / "vendor" / "watch" / "watch.py"
VIDEO_HOSTS = re.compile(r"(youtube\.com|youtu\.be|tiktok\.com|twitch\.tv|vimeo\.com|medal\.tv|streamable\.com|x\.com|twitter\.com)", re.I)


class WatchError(Exception):
    pass


def tools():
    """what's installed for the local engine"""
    return {"ffmpeg": bool(shutil.which("ffmpeg")), "yt_dlp": bool(shutil.which("yt-dlp")),
            "deno": bool(shutil.which("deno") or shutil.which("node"))}


def secs(t):
    """'1:05' / '01:02:03' / '65' -> seconds"""
    parts = [float(p) for p in str(t).strip().split(":")]
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def parse_report(text):
    """watch.py's markdown report -> dict"""
    out = {"title": "", "uploader": "", "duration": None, "frames": [], "transcript": "", "gemini": "", "errors": [],
           "local_media": "", "work": ""}
    for key, rx in (("title", r"- \*\*Title:\*\* (.+)"), ("uploader", r"- \*\*Uploader:\*\* (.+)"),
                    ("local_media", r"- \*\*Local media:\*\* `(.+?)`"), ("work", r"_Work dir: `(.+?)`")):
        m = re.search(rx, text)
        if m:
            out[key] = m.group(1).strip()
    m = re.search(r"- \*\*Duration:\*\* [0-9:]+ \(([0-9.]+)s\)", text)
    if m:
        out["duration"] = float(m.group(1))
    for path, t in re.findall(r"^- `(.+?)` \(t=([0-9:]+)", text, re.M):
        out["frames"].append({"path": path, "t": secs(t)})
    m = re.search(r"## Transcript\n\n_Source:.*?_\n\n```\n(.*?)\n```", text, re.S)
    if m:
        out["transcript"] = m.group(1).strip()
    m = re.search(r"## Answer \(from Gemini\)\n\n(?:_.*?_\n\n)?(.*?)(?:\n## |\n---\n|\Z)", text, re.S)
    if m:
        out["gemini"] = m.group(1).strip()
    m = re.search(r"## Unavailable evidence\n\n?(.*?)(?:\n## |\n---\n|\Z)", text, re.S)
    if m:
        out["errors"] = [x[2:].strip() for x in m.group(1).splitlines() if x.startswith("- ")]
    return out


def run(source, out_dir, engine="local", question="", start=None, end=None, gemini_key="", timeout=900):
    """run watch.py once; returns the parsed report. Never uses cookies or installs anything."""
    if not re.match(r"^https?://", source or "", re.I) and not Path(source).is_file():
        raise WatchError("give a video link (https://…) or a video file")
    if engine == "local" and not tools()["ffmpeg"]:
        raise WatchError("ffmpeg isn't installed, so frames can't be taken (see Setup)")
    if engine == "local" and str(source).startswith("http") and not tools()["yt_dlp"]:
        raise WatchError("yt-dlp isn't installed, so the video can't be read (see Setup)")
    if engine == "gemini" and not gemini_key:
        raise WatchError("no Gemini key in config.json")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(WATCH), str(source), "--engine", engine, "--out-dir", str(out_dir)]
    if engine == "local":
        cmd += ["--detail", "balanced", "--no-whisper", "--resolution", "768"]
    if question:
        cmd += ["--question", question[:800]]
    if start:
        cmd += ["--start", str(start)]
    if end:
        cmd += ["--end", str(end)]
    env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY")}
    env.update(WATCH_WHISPER_BACKEND="none", WATCH_ENGINE=engine, PYTHONIOENCODING="utf-8")
    if engine == "gemini":
        env["GEMINI_API_KEY"] = gemini_key
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, encoding="utf-8", errors="replace",
                           cwd=str(out_dir))
    except subprocess.TimeoutExpired as e:
        raise WatchError("the video took too long (try a shorter part with start/end)") from e
    rep = parse_report(p.stdout)
    if not rep["frames"] and not rep["transcript"] and not rep["gemini"]:
        err = rep["errors"] or [x for x in (p.stderr or "").strip().splitlines() if x and not x.startswith("[watch]")][-1:]
        raise WatchError(("; ".join(err) or "no frames or captions came back")[:300])
    return rep


def timed_link(url, t):
    """a link that opens the video at that moment"""
    if not url or t is None:
        return url or ""
    s = int(t)
    if re.search(r"youtube\.com|youtu\.be", url):
        return url + ("&" if "?" in url else "?") + f"t={s}s"
    return url + f"#t={s}"


def gemini_notes(text):
    """Gemini's answer -> [(seconds or None, line)] so each note keeps its timestamp"""
    out = []
    for line in text.splitlines():
        line = line.strip(" -*\t")
        if not line:
            continue
        m = re.search(r"\b(\d{1,2}:\d{2}(?::\d{2})?)\b", line)
        out.append((secs(m.group(1)) if m else None, line[:400]))
    return out[:60]


def check_gemini(key, timeout=15):
    """does Google accept this key? (lists models; the key goes in a header, never in the URL or messages)"""
    import json
    import urllib.error
    import urllib.request
    if not key:
        return False, "No Gemini key in config.json."
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                 headers={"x-goog-api-key": key, "User-Agent": "RobloxAgentVillage/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ok = r.status == 200 and "models" in json.loads(r.read(200_000) or b"{}")
            return ok, "Connected: Google accepted your Gemini key." if ok else "Google answered, but not as expected."
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            return False, "Google didn't accept that key. Check it at aistudio.google.com/apikey and paste it again."
        if e.code == 429:
            return True, "Connected (Google says you're at the free limit right now; notes resume when it resets)."
        return False, f"Google returned an error ({e.code}). Try again in a minute."
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, "Couldn't reach Google from this PC (internet or firewall?)."
