"""A throwaway copy of the village with pretend helpers, for tests with several people. Never uses your plan, your game or your Team folder.

    python tools/team_server.py [port]        # owner: http://localhost:<port>, friends: http://friend.localhost:<port>
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FAKE = '''
import asyncio, json, sys, os
sys.path.insert(0, os.getcwd())
import app, uvicorn
async def run_agent(aid, text, source="user", task_id=None, depth=0):
    app.stats[aid]["task_id"] = task_id or ""
    await app.set_status(aid, "working", text.splitlines()[-1][:90])
    if task_id: app.board_set(task_id, "doing"); await app.push_board()
    await asyncio.sleep(float(os.environ.get("FAKE_SECONDS", "1.5")))
    out = "DONE: " + text.splitlines()[-1][:80]
    app.log(aid, {"role": "bot", "text": out}); await app.emit({"type": "text", "agent": aid, "text": out})
    app.stats[aid]["tasks"] += 1
    if task_id: app.board_set(task_id, "done", out[6:]); await app.push_board()
    await app.set_status(aid, "idle"); await app.emit({"type": "done", "agent": aid})
    return out
app.run_agent = run_agent
app.teamweb.team.put("public_url", os.environ["PUBLIC"])
uvicorn.run(app.app, host="127.0.0.1", port=int(os.environ["PORT"]), log_level="warning", timeout_graceful_shutdown=2)
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, port=0, seconds=1.5):
        self.port, self.seconds = port or free_port(), seconds
        self.dir = Path(tempfile.mkdtemp(prefix="village-test-"))
        files = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, text=True).splitlines()
        for f in files:
            if (ROOT / f).is_file() and not f.startswith("docs/"):
                (self.dir / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / f, self.dir / f)
        cfg = (self.dir / "config.example.json").read_text(encoding="utf-8").replace('"password": ""', '"verify_on_start": false,\n  "password": ""', 1)
        (self.dir / "config.json").write_text(cfg, encoding="utf-8")
        self.local, self.away = f"http://localhost:{self.port}", f"http://friend.localhost:{self.port}"
        self.start()

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "PUBLIC": self.away, "FAKE_SECONDS": str(self.seconds), "VILLAGE_TEAM_DIR": str(self.dir / "team")}
        self.log = open(self.dir / "server.log", "a")
        self.proc = subprocess.Popen([sys.executable, "-c", FAKE], cwd=self.dir, env=env, stdout=self.log, stderr=self.log)
        for _ in range(150):
            try:
                urllib.request.urlopen(self.local + "/team/ping", timeout=1)
                return
            except Exception:
                time.sleep(0.2)
        raise SystemExit("the test village didn't start:\n" + (self.dir / "server.log").read_text()[-2000:])

    def stop(self):
        self.proc.terminate()
        self.proc.wait(10)

    def close(self):
        if self.proc.poll() is None:
            self.stop()
        self.log.close()
        shutil.rmtree(self.dir, ignore_errors=True)


BROWSER_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]

if __name__ == "__main__":
    s = Server(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    print("owner:", s.local, " friends:", s.away, flush=True)
    try:
        s.proc.wait()
    finally:
        s.close()
