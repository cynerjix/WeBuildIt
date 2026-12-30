"""verify.studio_run: the right place to run in, for both Studio connections; the example's placeholder is never picked."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import verify

SERVER = '''import json, sys
props = json.loads(sys.argv[1])
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    r = {"tools": [{"name": "execute_luau", "inputSchema": {"properties": props, "required": ["code"]}}]} if m["method"] == "tools/list" else \\
        {"content": [{"type": "text", "text": json.dumps(m["params"].get("arguments"))}]} if m["method"] == "tools/call" else {}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
'''


class StudioToolTests(unittest.IsolatedAsyncioTestCase):
    async def ask(self, props, dm):
        f = Path(tempfile.mkdtemp()) / "s.py"
        f.write_text(SERVER)
        s = {"type": "string"}
        st, txt = await verify.studio_run({"command": sys.executable, "args": [str(f), json.dumps({"code": s, **{p: s for p in props}})]}, "x", 20, dm)
        return st, json.loads(txt) if st == "ok" else txt

    async def test_play_checks_run_in_the_players_client(self):
        self.assertEqual(await self.ask(["target"], "Client"), ("ok", {"code": "x", "target": "client-1"}))
        self.assertEqual(await self.ask(["target"], "Edit"), ("ok", {"code": "x", "target": "edit"}))
        self.assertEqual(await self.ask(["datamodel_type"], "Client"), ("ok", {"code": "x", "datamodel_type": "Client"}))
        self.assertEqual((await self.ask([], "Client"))[0], "skip")     # was: quietly ran in edit mode
        self.assertEqual((await self.ask([], "Edit"))[0], "ok")

    def test_placeholder_is_skipped(self):
        real = {"command": "npx"}
        with patch.dict(app.CONFIG, {"mcp_servers": {"Roblox_Studio": {"command": "PASTE THE COMMAND"}, "robloxstudio": real}}):
            self.assertIs(app.studio_server(), real)
        with patch.dict(app.CONFIG, {"mcp_servers": {"Roblox_Studio": {"command": "PASTE THE COMMAND"}}}):
            self.assertTrue(app.studio_server()["command"].startswith("PASTE"))


if __name__ == "__main__":
    unittest.main()
