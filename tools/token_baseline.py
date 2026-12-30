"""How big is a helper job before it does anything? Runs the app's REAL job code for every helper against a fake
Claude server on this machine and measures the exact request that would be sent. No sign-in, no plan usage.

    python tools/token_baseline.py --label before        # writes docs/benchmarks/tokens_before.json

Works in a temp copy with a clean environment, so your chats, library and Claude login are never touched.
Sizes are exact characters. Tokens are an ESTIMATE (characters / 4); real ones are in knowledge/runs/*.jsonl.
Studio's built-in server ("Roblox_Studio") only exists on a PC with Studio, so its tools are not counted here.
"""
import argparse
import asyncio
import gzip
import http.server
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

ROOT = Path(__file__).resolve().parent.parent
JOB = "[Task T1 from planner]\nMake the coin shop button bounce when it is pressed and write down what you changed."
USAGE = {"input_tokens": 100, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 3000, "output_tokens": 50}
seen = []


class FakeClaude(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, body, kind="application/json", code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(b"{}", code=404)

    do_HEAD = do_GET

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        if "/v1/messages" not in self.path or "count_tokens" in self.path:
            return self.reply(b'{"input_tokens": 1}')
        req = json.loads(raw)
        seen.append(req)
        msg = {"id": f"msg_{len(seen)}", "type": "message", "role": "assistant", "model": req["model"], "content": [],
               "stop_reason": None, "stop_sequence": None, "usage": {**USAGE, "output_tokens": 1}}
        ev = [("message_start", {"message": msg}),
              ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
              ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": "DONE: ok"}}),
              ("content_block_stop", {"index": 0}),
              ("message_delta", {"delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": USAGE}),
              ("message_stop", {})]
        if not req.get("stream"):
            return self.reply(json.dumps({**msg, "content": [{"type": "text", "text": "DONE: ok"}], "stop_reason": "end_turn",
                                          "usage": USAGE}).encode())
        self.reply("".join(f"event: {t}\ndata: {json.dumps({'type': t, **d})}\n\n" for t, d in ev).encode(), "text/event-stream")


HEADLINES = [("deferred tools are now available", "tool_name_list"), ("Available agent types", "agent_types"),
             ("# MCP Server Instructions", "mcp_instructions"), ("skills are available", "claude_code_skill_list"), ("# Environment", "other_notes"),
             ("Today's date is", "other_notes"), ("<total_tokens>", "other_notes")]
GAME_SKILLS = {d.name for d in (ROOT / "workspace/.claude/skills").iterdir()}


def text_of(content):
    return [content] if isinstance(content, str) else [b.get("text", "") for b in content if b.get("type") == "text"]


def split_request(req, app, aid):
    """characters per part of the first request"""
    size = lambda x: len(json.dumps(x, ensure_ascii=False))
    parts = {"role_prompt": 0, "other_system": 0, "builtin_tools": 0, "team_tools": 0, "studio_tools": 0, "blender_tools": 0,
             "other_mcp_tools": 0, "role_skill_list": 0, "unused_skill_list": 0, "claude_code_skill_list": 0, "tool_name_list": 0, "agent_types": 0,
             "mcp_instructions": 0, "other_notes": 0, "rules": 0,
             "library_pages": 0, "job_text": 0}
    for t in text_of(req.get("system", "")):
        role = app.AGENTS[aid]["prompt"]
        if role in t:
            parts["role_prompt"] += len(role)
            parts["other_system"] += len(t) - len(role)
        else:
            parts["other_system"] += len(t)
    names = []
    for t in req.get("tools", []):
        n = t.get("name", "")
        names.append(n)
        k = ("team_tools" if n.startswith("mcp__team_") else "studio_tools" if n.startswith("mcp__robloxstudio") else
             "blender_tools" if n.startswith("mcp__blender") else "other_mcp_tools" if n.startswith("mcp__") else "builtin_tools")
        parts[k] += size(t)
    for m in req["messages"]:
        for t in text_of(m["content"]):
            if JOB not in t:   # Claude Code's own notes: one long text with a headline per part
                kind = "other_notes"
                for line in t.splitlines(keepends=True):
                    kind = next((k for mark, k in HEADLINES if mark in line), kind)
                    skill = re.match(r"- ([\w-]+(?::[\w-]+)*)", line) if kind.endswith("skill_list") else None
                    if skill:
                        n = skill.group(1)
                        kind = ("role_skill_list" if n in app.AGENTS[aid]["skills"] else "unused_skill_list" if n in GAME_SKILLS
                                else "claude_code_skill_list")
                    parts[kind] += len(line)
            else:
                rules = re.search(re.escape(app.RULES_NOTE) + r".*?\n\n", t, re.S)
                pages = re.search(re.escape(app.KB_NOTE) + r".*?(?=\[Task T1)", t, re.S)
                parts["rules"] += len(rules.group()) if rules else 0
                parts["library_pages"] += len(pages.group()) if pages else 0
                parts["job_text"] += len(t) - (len(rules.group()) if rules else 0) - (len(pages.group()) if pages else 0)
    return parts, names


async def child(a):
    from unittest.mock import AsyncMock, patch
    sys.path.insert(0, os.getcwd())
    import app
    app.kb_seed_packs()
    records = []
    fakes = dict(wait_for_studio=AsyncMock(), quality_before=AsyncMock(return_value=None), completion_gates=AsyncMock(return_value=""),
                 save_job_point=lambda *x: None, start_recording=lambda *x: None, exclusive_for=lambda x: [])
    out = {}
    with patch.multiple(app, **fakes), patch.object(app.RUNS, "append", records.append):
        for aid in app.AGENTS:
            seen.clear()
            await app.run_agent(aid, JOB)
            main = [r for r in seen if r.get("tools")]
            if not main:
                raise SystemExit(f"{aid}: no request arrived. {records[-1:]}")
            parts, names = split_request(main[0], app, aid)
            if a.dump:
                Path(a.dump, f"{aid}.json").write_text(json.dumps(main[0], indent=1, ensure_ascii=False), encoding="utf-8")
            listed = "\n".join(t.split("skills are available", 1)[1] for m in main[0]["messages"] for t in text_of(m["content"])
                               if "skills are available" in t)
            shown = set(re.findall(r"^- ([\w-]+(?::[\w-]+)*)", listed, re.M))
            total = sum(parts.values())
            out[aid] = {"model": main[0]["model"], "chars": total, "tokens_estimate": round(total / 4), "parts": parts, "tools_sent": len(names),
                        "game_skills_shown": len(shown & GAME_SKILLS), "other_skills_shown": sorted(shown - GAME_SKILLS), "skills_role_lists": len(app.AGENTS[aid]["skills"]),
                        "logged": {k: records[-1].get(k) for k in ("status", "model", "turns", "cost", "tokens", "token_split")}}
            print(f"{aid:11} {total:7} chars, {len(names)} tools", file=sys.stderr, flush=True)
            if aid == "scripter":   # a second job in the same conversation: how the start grows, and is the cost logged right?
                n = len(seen)
                await app.run_agent(aid, JOB)
                again = [r for r in seen[n:] if r.get("tools")][0]
                out["_second_job_same_helper"] = {
                    "messages_chars_first": len(json.dumps(main[0]["messages"])), "messages_chars_second": len(json.dumps(again["messages"])),
                    "cost_first": out[aid]["logged"]["cost"], "cost_second": records[-1]["cost"], "split_second": records[-1]["token_split"]}
                await app.drop_client(aid)   # like restarting the app: the conversation is resumed
                await app.run_agent(aid, JOB)
                out["_second_job_same_helper"]["cost_after_resume"] = records[-1]["cost"]
            await app.drop_client(aid)
    Path(a.out).write_text(json.dumps(out), encoding="utf-8")


def clean_env(tmp, all_tools=False):
    """no Claude login, no tokens, its own home folder: nothing real can be used or changed"""
    keep = {k: v for k, v in os.environ.items() if not re.search("CLAUDE|ANTHROPIC|TOKEN|SECRET|API_KEY", k, re.I)}
    return {**keep, "HOME": str(tmp), "USERPROFILE": str(tmp), "CLAUDE_CONFIG_DIR": str(tmp / "claude"), "ANTHROPIC_API_KEY": "fake-key-for-a-fake-server",
           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
           "ENABLE_TOOL_SEARCH": "false" if all_tools else "true", "MCP_TIMEOUT": "120000", "PYTHONIOENCODING": "utf-8",
           "npm_config_cache": os.environ.get("npm_config_cache", str(Path.home() / ".npm")),
           "UV_CACHE_DIR": os.environ.get("UV_CACHE_DIR", str(Path.home() / ".cache/uv"))}


def parent(a):
    tmp = Path(tempfile.mkdtemp(prefix="village-tokens-"))
    copy = tmp / "app"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "knowledge", "checkpoints", "backups", "games", "games.json",
                                                              "config.json", "prefs.json", "state", "__pycache__", "roblox-ai", ".venv"))
    if a.git:   # a cloned install: Claude Code then also looks for skills in the folders above workspace/
        subprocess.run(["git", "init", "-q", str(copy)], check=True)
    cfg = json.loads((copy / "config.example.json").read_text(encoding="utf-8"))
    cfg["mcp_servers"].pop("Roblox_Studio")
    cfg["mcp_servers"]["robloxstudio"]["args"].remove("--auto-install-plugin")   # don't touch the real Studio plugins folder
    if a.model:
        cfg["job_models"]["claude"] = {"simple": a.model, "strong": a.model}
    (copy / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = clean_env(tmp, a.all_tools)
    res = tmp / "out.json"
    cmd = [sys.executable, str(copy / "tools/token_baseline.py"), "--child", "--out", str(res)]
    if a.dump:
        Path(a.dump).mkdir(parents=True, exist_ok=True)
        cmd += ["--dump", str(Path(a.dump).resolve())]
    try:
        subprocess.run(cmd, cwd=copy, env=env, check=True)
        helpers = json.loads(res.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    second = helpers.pop("_second_job_same_helper")
    n = len(helpers)
    avg = {k: round(sum(h["parts"][k] for h in helpers.values()) / n) for k in next(iter(helpers.values()))["parts"]}
    out = {"label": a.label, "date": time.strftime("%Y-%m-%d"), "job": JOB, "note": "characters are exact, tokens are estimated as characters / 4; "
           "Roblox Studio's built-in tools are not included", "average_chars": round(sum(h["chars"] for h in helpers.values()) / n),
           "average_tokens_estimate": round(sum(h["chars"] for h in helpers.values()) / n / 4),
           "average_parts": dict(sorted(avg.items(), key=lambda x: -x[1])), "second_job_same_helper": second, "helpers": helpers}
    (ROOT / "docs/benchmarks" / f"tokens_{a.label}.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "helpers"}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="now")
    ap.add_argument("--model", default="", help="force one model for every helper (default: the app's own routing)")
    ap.add_argument("--git", action="store_true", help="measure as a cloned install instead of a downloaded one")
    ap.add_argument("--all-tools", action="store_true", help="turn Claude's tool search off, so every tool's full text is sent")
    ap.add_argument("--dump", default="", help="folder to save the full requests in")
    ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--out", default="", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.child:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeClaude)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        os.environ["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{server.server_address[1]}"
        asyncio.run(child(args))
    else:
        parent(args)
