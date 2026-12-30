"""What does a day of work send? Six board tasks for one helper, with the same scripted steps every time, through the app's
REAL job code and a fake Claude on this machine. No sign-in, no plan usage.

    python tools/token_scenario.py --label before                       # this checkout
    python tools/token_scenario.py --label old --app /path/to/checkout  # another version of the app

Each task: read a game file, search the code, read the game log, take a screenshot, write a note, finish. After task 3 the user
sends a correction. Text is counted exactly. "reused" = the part identical to the start of an earlier request (what the
prompt cache can serve), "new" = the rest. Tokens are estimates (characters / 4; pictures: width x height / 750).
"""
import argparse
import asyncio
import base64
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import token_baseline as tb  # noqa: E402

TASKS = ["Make the coin shop button bounce when it is pressed", "Save the player's coins when they leave", "Add a double coins weekend switch",
         "Stop players from buying the same upgrade twice", "Show a message when a purchase fails", "Add a daily reward chest"]
FILES = ["src/server/playerdata/Ledger.luau", "src/shared/networking/Remotes.luau", "vault/project.md"]


def steps(n):
    return [("Read", {"file_path": str(Path("workspace").resolve() / FILES[n % len(FILES)])}),
            ("Grep", {"pattern": "function", "path": str(Path("workspace/src").resolve()), "output_mode": "content"}),
            ("mcp__robloxstudio__get_runtime_logs", {}), ("mcp__robloxstudio__capture_screenshot", {}),
            ("Write", {"file_path": str(Path("workspace/vault").resolve() / f"note-{n}.md"), "content": f"Task {n}: done. " + "Kept it simple. " * 20}), None]


class Scripted(tb.FakeClaude):
    """answers with the next step of the script instead of just saying DONE"""
    job, step = 0, 0

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if "/v1/messages" not in self.path or "count_tokens" in self.path:
            return self.reply(b'{"input_tokens": 1}')
        req = json.loads(raw)
        if not req.get("tools"):
            block = {"type": "text", "text": "ok"}
        else:
            tb.seen.append((Scripted.job, req))
            s = steps(Scripted.job)[Scripted.step] if Scripted.step < 6 else None
            Scripted.step += 1
            block = {"type": "tool_use", "id": f"toolu_{Scripted.job}_{Scripted.step}", "name": s[0], "input": s[1]} if s else {
                "type": "text", "text": f"DONE: finished job {Scripted.job}, wrote vault/note-{Scripted.job}.md and checked the log."}
        msg = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": req["model"], "content": [], "stop_reason": None,
               "stop_sequence": None, "usage": {**tb.USAGE, "output_tokens": 1}}
        tool = block["type"] == "tool_use"
        ev = [("message_start", {"message": msg}), ("content_block_start", {"index": 0, "content_block": {**block, "input": {}} if tool else {"type": "text", "text": ""}}),
              ("content_block_delta", {"index": 0, "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])} if tool else
                                       {"type": "text_delta", "text": block["text"]}}),
              ("content_block_stop", {"index": 0}), ("message_delta", {"delta": {"stop_reason": "tool_use" if tool else "end_turn", "stop_sequence": None}, "usage": tb.USAGE}),
              ("message_stop", {})]
        if not req.get("stream"):
            return self.reply(json.dumps({**msg, "content": [block], "stop_reason": "tool_use" if tool else "end_turn"}).encode())
        self.reply("".join(f"event: {t}\ndata: {json.dumps({'type': t, **d})}\n\n" for t, d in ev).encode(), "text/event-stream")


def flat(req):
    """the request as (text, tokens of its pictures); cache marks move around between requests, so they are left out"""
    from PIL import Image
    pics = []

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "image" and (x.get("source") or {}).get("data"):
                w, h = Image.open(io.BytesIO(base64.b64decode(x["source"]["data"]))).size
                k = min(1, 1568 / max(w, h))
                pics.append(round(w * k * h * k / 750))
                return {"image": f"{w}x{h}#{len(pics)}"}
            return {k: walk(v) for k, v in x.items() if k != "cache_control"}
        return [walk(v) for v in x] if isinstance(x, list) else x
    # "x-anthropic-billing-header" changes per build, not per job
    parts = [json.dumps(walk(p), ensure_ascii=False) for p in (*req.get("tools", []), *(b for b in req["system"] if "billing" not in b.get("text", "")), *req["messages"])]
    return parts, pics


def count():
    """per request: how much text is new, how much repeats an earlier request of the same model from the start"""
    old, rows = {}, []
    for job, req in tb.seen:
        parts, pics = flat(req)
        best = max((next((i for i, (a, b) in enumerate(zip(parts, o)) if a != b), min(len(parts), len(o))) for o in old.get(req["model"], [])), default=0)
        old.setdefault(req["model"], []).append(parts)
        reused = sum(map(len, parts[:best]))
        old_pics = "".join(parts[:best]).count('{"image": "')
        rows.append({"job": job, "model": req["model"], "reused": reused / 4 + sum(pics[:old_pics]), "new": sum(map(len, parts[best:])) / 4 + sum(pics[old_pics:])})
    return rows


async def child(a):
    from unittest.mock import AsyncMock, patch
    sys.path.insert(0, os.getcwd())
    import app
    app.kb_seed_packs()
    records = []
    fakes = dict(wait_for_studio=AsyncMock(), quality_before=AsyncMock(return_value=None), completion_gates=AsyncMock(return_value=""),
                 save_job_point=lambda *x: None, start_recording=lambda *x: None, exclusive_for=lambda x: [])
    keep = app.RUNS.append
    with patch.multiple(app, **fakes), patch.object(app.RUNS, "append", lambda r: (records.append(dict(r)), keep(r))):
        job = 0
        for i, t in enumerate(TASKS):
            item = app.board_add(t, a.helper, "director")
            Scripted.job, Scripted.step = job, 0
            await app.run_agent(a.helper, f"[Task {item['id']} from Director]\n{t}", source="director", task_id=item["id"], depth=1)
            job += 1
            if i == 2:
                Scripted.job, Scripted.step = job, 4   # a correction: just the note, no new look at the game
                await app.run_agent(a.helper, "No, the switch should be off by default. Fix that.")
                job += 1
        await app.drop_client(a.helper)
    bad = [r.get("error") for r in records if r.get("status") != "ok"]
    if bad:
        raise SystemExit(f"a job failed: {bad}")
    if a.dump:
        Path(a.dump).write_text(json.dumps([r for _, r in tb.seen]), encoding="utf-8")
    Path(a.out).write_text(json.dumps({"rows": count(), "jobs": job}), encoding="utf-8")


def parent(a):
    src = Path(a.app).resolve() if a.app else ROOT
    tmp = Path(tempfile.mkdtemp(prefix="village-day-"))
    copy = tmp / "app"
    shutil.copytree(src, copy, ignore=shutil.ignore_patterns(".git", "knowledge", "checkpoints", "backups", "games", "games.json", "config.json",
                                                             "prefs.json", "state", "board.json", "__pycache__", "roblox-ai", ".venv"))
    for f in ("token_baseline.py", "token_scenario.py", "fake_studio.py"):
        shutil.copy(HERE / f, copy / "tools" / f)
    cfg = json.loads((copy / "config.example.json").read_text(encoding="utf-8"))
    cfg["mcp_servers"] = {"robloxstudio": {"type": "stdio", "command": sys.executable, "args": [str(copy / "tools/fake_studio.py")]}}
    cfg.update(json.loads(a.config or "{}"))
    (copy / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    res = tmp / "out.json"
    try:
        subprocess.run([sys.executable, "-W", "ignore", str(copy / "tools/token_scenario.py"), "--child", "--out", str(res), "--helper", a.helper,
                        "--dump", str(Path(a.dump).resolve()) if a.dump else ""], cwd=copy, env=tb.clean_env(tmp), check=True)
        d = json.loads(res.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rows, n = d["rows"], len(TASKS)
    tot = {k: round(sum(r[k] for r in rows)) for k in ("reused", "new")}
    per = {j: {k: round(sum(r[k] for r in rows if r["job"] == j)) for k in ("reused", "new")} | {"requests": sum(r["job"] == j for r in rows)} for j in range(d["jobs"])}
    # list prices relative to new input: a cache read costs 0.1x, writing to the cache 1.25x
    out = {"label": a.label, "date": time.strftime("%Y-%m-%d"), "helper": a.helper, "tasks": n, "requests": len(rows), "models": sorted({r["model"] for r in rows}),
           "tokens_estimate": {**tot, "total": tot["reused"] + tot["new"]}, "per_task": {k: round(v / n) for k, v in {**tot, "total": tot["reused"] + tot["new"]}.items()},
           "price_weighted_per_task": round((tot["reused"] * .1 + tot["new"] * 1.25) / n), "per_job": per}
    (ROOT / "docs/benchmarks" / f"day_{a.label}.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="now")
    ap.add_argument("--app", default="", help="folder of another version of the app to measure")
    ap.add_argument("--helper", default="scripter")
    ap.add_argument("--config", default="", help='JSON to change in config.json, e.g. {"fresh_tasks": false}')
    ap.add_argument("--dump", default="", help="file to save every request in")
    ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--out", default="", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.child:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Scripted)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        os.environ["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{server.server_address[1]}"
        asyncio.run(child(args))
    else:
        parent(args)
