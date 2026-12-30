"""Chat over the real websocket. A local name in ws_main once hid the global `waiting`, and every chat message killed the connection."""
import ast
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

import app


class ChatSocketTests(unittest.TestCase):
    def test_chat_reaches_the_helper_and_the_connection_stays_open(self):
        run = AsyncMock(return_value="ok")
        with patch.object(app, "run_agent", run), patch.dict(app.CONFIG, {"verify_on_start": False}), TestClient(app.app) as c, \
                c.websocket_connect("/ws") as ws:
            for i in range(2):
                ws.send_json({"type": "chat", "agent": "planner", "text": f"make an obby {i}", "message_id": f"m{i}"})
                got = next(m for m in (ws.receive_json() for _ in range(200)) if m["type"] in ("chat_accepted", "chat_rejected") and m["message_id"] == f"m{i}")
                self.assertEqual(got["type"], "chat_accepted")
        self.assertEqual(run.call_count, 2)

    def test_a_bad_message_gets_a_note_not_a_dead_connection(self):
        with patch.dict(app.CONFIG, {"verify_on_start": False}), TestClient(app.app) as c, c.websocket_connect("/ws") as ws:
            ws.send_json({"type": "chat", "agent": "planner"})   # no text
            note = next(m for m in (ws.receive_json() for _ in range(200)) if m["type"] == "note" and "didn't work" in m["text"])
            self.assertIn("KeyError", note["text"])
            ws.send_text("not json at all")
            next(m for m in (ws.receive_json() for _ in range(200)) if m["type"] == "note" and "didn't work" in m["text"])
            with patch.object(app, "run_agent", AsyncMock()):
                ws.send_json({"type": "chat", "agent": "planner", "text": "hi", "message_id": "x"})
                self.assertTrue(any(ws.receive_json()["type"] == "chat_accepted" for _ in range(200)))

    def test_socket_code_never_hides_an_app_wide_name(self):
        tree = ast.parse(Path(app.__file__).read_text(encoding="utf-8"))
        names = {t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign)) for t in ast.walk(n) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store) and len(t.id) > 1}
        fn = next(n for n in tree.body if getattr(n, "name", "") == "ws_main")
        told = {x for n in ast.walk(fn) if isinstance(n, ast.Global) for x in n.names}
        hidden = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} & names - told
        self.assertEqual(hidden, set())


if __name__ == "__main__":
    unittest.main()
