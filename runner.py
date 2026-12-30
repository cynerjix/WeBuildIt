#!/usr/bin/env python3
"""Lets helpers of a shared Agent Village project run on YOUR computer, with YOUR Claude plan.

    python runner.py "<the link from Team > My computer>"      first time
    python runner.py                                            next time

What it does: asks the host for jobs you allowed, runs `claude` in a throwaway folder with only the game's text files in it, sends the
changed files back as a proposal. What it can't do: run commands, open the web, or read or write anything outside that folder.
Your Claude sign-in stays on this computer; it is never sent anywhere. Only Python and Claude Code are needed.
"""
import base64
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

VERSION = 1
HOME = Path(os.environ.get("VILLAGE_RUNNER_HOME") or Path.home() / ".village-runner")
TOOLS = "Read,Glob,Grep,Edit,Write"      # no shell, no web, no sub-agents, no MCP servers
MAX_FILES, MAX_BYTES = 60, 512 * 1024
stopping = threading.Event()


class Refused(Exception):
    def __init__(self, text, code=0):
        super().__init__(text)
        self.code = code


def say(*a):
    print(time.strftime("%H:%M"), *a, flush=True)


def post(cfg, path, data, timeout=40):
    req = urllib.request.Request(cfg["host"] + path, json.dumps(data).encode(), {"Content-Type": "application/json", "User-Agent": "village-runner",
                                                                                **({"Authorization": "Bearer " + cfg["token"]} if cfg.get("token") else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            text = json.loads(e.read()).get("error", "")
        except Exception:
            text = ""
        if e.code >= 500 or e.code == 429:
            raise OSError(text or f"the host answered {e.code}")
        raise Refused(text or f"the host answered {e.code}", e.code)


def find_claude():
    c = os.environ.get("VILLAGE_CLAUDE") or shutil.which("claude")
    if c:
        return c
    try:
        import claude_agent_sdk
        return str(next(p for p in Path(claude_agent_sdk.__file__).parent.rglob("claude*") if p.name in ("claude", "claude.exe")))
    except Exception:
        return None


def pair(link):
    u = urlparse(link)
    if not u.fragment.startswith("run."):
        sys.exit("That isn't a link for a computer. Copy it from Team > My computer.")
    local = u.hostname == "localhost" or (u.hostname or "").endswith(".localhost") or u.hostname == "127.0.0.1"
    if u.scheme != "https" and not local:
        print("Warning: this address isn't encrypted (no https). Only go on if it is your own home network.")
    cfg = {"host": f"{u.scheme}://{u.netloc}"}
    try:
        info = post(cfg, "/team/run/look", {"secret": u.fragment[4:]})
    except Refused as e:
        sys.exit(str(e))
    except (OSError, ValueError) as e:
        sys.exit(f"Can't reach {u.netloc}: {e}. Is the host PC on, and did you copy the whole link?")
    print(f"\nProject:  {info['game']}   (host: {u.netloc}, invited by {info['owner']})\nYou:      {info['name']}\nHelpers:  {', '.join(info['roles'])}"
          f"\nLimit:    {info['day']} jobs a day, {info['slots']} at the same time, at most ${info['usd']:.2f} each"
          f"\nWho may ask: {'you and the other editors' if info['pool'] else 'only you'}"
          "\n\nJobs run on this computer and use YOUR Claude plan. They only see the game's text files, in a throwaway folder.")
    if os.environ.get("VILLAGE_RUNNER_YES") != "1" and input('Type "yes" to connect this computer: ').strip().lower() != "yes":
        sys.exit("Not connected.")
    got = post(cfg, "/team/run/pair", {"secret": u.fragment[4:], "device": platform.node()[:40] or "Computer", "os": platform.system(), "version": VERSION})
    # the limits you just said yes to are kept here and checked here, whatever the host sends later
    cfg.update(token=got["token"], game=info["game"], usd=float(info["usd"]), day=int(info["day"]), slots=int(info["slots"]))
    HOME.mkdir(parents=True, exist_ok=True)
    f = HOME / "runner.json"
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as out:
        json.dump(cfg, out)
    return cfg


def fits(cfg, job, started, running):
    """your own limits, checked on your own computer. Returns why not, or "" """
    now = time.time()
    started[:] = [t for t in started if now - t < 86400]
    if len(started) >= cfg.get("day", 10):
        return f"your limit of {cfg.get('day', 10)} jobs a day"
    if running >= cfg.get("slots", 1):
        return f"your limit of {cfg.get('slots', 1)} at the same time"
    if job.get("model") and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:\[\]-]{0,60}", str(job["model"])):
        return "an unknown model name"
    job["usd"] = min(float(job["usd"]), float(cfg.get("usd", 2)))
    job["seconds"] = min(int(job["seconds"]), 45 * 60)
    return ""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(box, rel):
    """a path from the host has to stay inside the job's folder"""
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or "\\" in rel or ":" in rel or not p.parts:
        raise Refused(f"The host sent a file outside the job folder: {rel}")
    return box / p


def collect(box, given):
    """what the job changed: [{path, base, data}]. data None = deleted"""
    out, seen = [], set()
    for p in sorted(box.rglob("*")):
        if p.is_symlink() or not p.is_file():
            continue
        rel = p.relative_to(box).as_posix()
        seen.add(rel)
        data = p.read_bytes()
        if sha(data) == given.get(rel):
            continue
        if len(data) > MAX_BYTES or len(out) >= MAX_FILES:
            raise RuntimeError(f"Too much changed ({rel}).")
        out.append({"path": rel, "base": given.get(rel), "data": base64.b64encode(data).decode()})
    out += [{"path": r, "base": h, "data": None} for r, h in given.items() if r not in seen]
    return out


def work(cfg, claude, job):
    name = f"{job['helper']}: {job['text'].splitlines()[0][:60]}"
    say("▶", name)
    box = Path(tempfile.mkdtemp(prefix="village-job-"))
    role = Path(str(box) + "-role.txt")
    me = {"lease": job["lease"], "fence": job["fence"]}
    proc, gone, done = None, threading.Event(), threading.Event()

    def beat():
        silent = time.time()
        while not done.wait(cfg.get("beat", 15)):
            try:
                if not post(cfg, "/team/run/beat", me, 15).get("ok"):
                    gone.set()
                silent = time.time()
            except Refused:
                gone.set()
            except Exception:
                if time.time() - silent > job["ttl"]:      # the host gave this job up by now: stop spending
                    gone.set()
            if (gone.is_set() or stopping.is_set()) and proc:
                gone.set()
                proc.kill()
                return
    result = {**me, "ok": False, "summary": "", "files": [], "cost": None}
    keep = False
    try:
        given = {}
        for f in job["files"]:
            p, data = safe(box, f["path"]), base64.b64decode(f["data"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            given[f["path"]] = sha(data)
        threading.Thread(target=beat, daemon=True).start()
        role.write_text(job["role"], encoding="utf-8")       # as a file: Windows cuts long text on a command line
        env = {k: v for k, v in os.environ.items() if not k.startswith("VILLAGE_")}
        proc = subprocess.Popen([claude, "-p", "--output-format", "json", "--no-session-persistence", "--tools", TOOLS, "--permission-mode", "acceptEdits", "--strict-mcp-config",
                                 "--setting-sources", "", "--disable-slash-commands", "--max-budget-usd", str(job["usd"]), *(["--model", job["model"]] if job.get("model") else []),
                                 "--append-system-prompt-file", str(role)], cwd=box, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = proc.communicate(job["prompt"].encode(), timeout=job["seconds"])
        if gone.is_set():
            say("■ stopped:", name)
            return
        try:
            d = json.loads(out.decode("utf-8", "replace").strip().splitlines()[-1])
        except Exception:
            raise RuntimeError("Claude didn't answer: " + (err or out).decode("utf-8", "replace").strip()[-200:])
        result.update(ok=not d.get("is_error"), summary=str(d.get("result") or d.get("subtype") or "")[-1500:], cost=d.get("total_cost_usd"))
        result["files"] = collect(box, given)
    except subprocess.TimeoutExpired:
        proc.kill()
        result["summary"] = f"Stopped after {job['seconds'] // 60} minutes."
    except Exception as e:
        result["summary"] = f"{type(e).__name__}: {str(e)[:300]}"
    finally:
        done.set()
        if not gone.is_set():
            for i in range(40):       # the work is paid for: keep trying to hand it in while the host may still take it
                try:
                    post(cfg, "/team/run/result", result, 60)
                    say("✓" if result["ok"] else "✗", name)
                    break
                except Refused as e:
                    keep = bool(result["files"])
                    say("✗ the host didn't take it:", e)
                    break
                except Exception:
                    if stopping.is_set() or i == 39:
                        keep = True
                        break
                    time.sleep(min(15, 2 + i))
        role.unlink(missing_ok=True)
        if keep:
            say("   Your files are still here:", box)
        else:
            shutil.rmtree(box, ignore_errors=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    claude = find_claude()
    if not claude:
        sys.exit("Install Claude Code first (https://claude.com/claude-code), run `claude` once and sign in. Then start this again.")
    if len(sys.argv) > 1:
        cfg = pair(sys.argv[1])
    else:
        try:
            cfg = json.loads((HOME / "runner.json").read_text())
        except Exception:
            sys.exit("Start it once with the link from Team > My computer.")
    say(f"Connected to {cfg.get('game', 'the project')}. Leave this window open. Ctrl+C stops it.")
    threads, wait, started = [], 1, []
    try:
        started = [float(t) for t in json.loads((HOME / "started.json").read_text())]
    except Exception:
        pass
    try:
        while True:
            threads = [t for t in threads if t.is_alive()]
            if len(threads) >= cfg.get("slots", 1):       # full: ask for more only when there is room (the sign of life keeps going meanwhile)
                time.sleep(0.3)
                continue
            try:
                d = post(cfg, "/team/run/next", {"busy": len(threads), "version": VERSION})
                wait = 1
                cfg["beat"] = d.get("beat", 15)
                no = fits(cfg, d["job"], started, len(threads)) if d.get("job") else ""
                if no:
                    say("Refused a job: it goes over", no)
                    post(cfg, "/team/run/result", {"lease": d["job"]["lease"], "fence": d["job"]["fence"], "ok": False, "summary": f"This computer refused the job: it goes over {no}.", "files": []})
                    time.sleep(20)
                elif d.get("job"):
                    started.append(time.time())
                    (HOME / "started.json").write_text(json.dumps(started))
                    t = threading.Thread(target=work, args=(cfg, claude, d["job"]), daemon=True)
                    t.start()
                    threads.append(t)
                elif d.get("say"):
                    say(d["say"])
                    time.sleep(10)
            except Refused as e:
                say(e)
                if e.code == 401:
                    (HOME / "runner.json").unlink(missing_ok=True)
                    stopping.set()
                    break
                time.sleep(15)
            except Exception as e:
                say(f"No connection to the host ({type(e).__name__}). Trying again…")
                time.sleep(wait)
                wait = min(30, wait * 2)
    except KeyboardInterrupt:
        stopping.set()
        say("Stopping…")
        try:
            post(cfg, "/team/run/bye", {}, 10)
        except Exception:
            pass
    for t in threads:
        t.join(8)


if __name__ == "__main__":
    main()
