"""Run log: each job saves new input, cache write, cache read and output tokens separately, plus the model."""
import unittest
from unittest.mock import AsyncMock, patch

import app


class TokenLogTests(unittest.IsolatedAsyncioTestCase):
    def finish(self, aid, rec):
        saved = []
        with patch.object(app.RUNS, "append", saved.append), patch.object(app.RATINGS, "keep_result", lambda *a: None), \
                patch.object(app, "log", lambda *a, **k: None):
            app.finish_run(rec, aid, False, "DONE: ok", "user")
        return saved[0]

    def test_split_adds_up_to_the_total(self):
        self.addCleanup(app.run_track.pop, "ui", None)
        app.run_track["ui"] = {"calls": {}, "errors": [], "tokens": 0}
        app.track_tokens("ui", 10, 200, 3000, 40)
        app.track_tokens("ui", 1, None, 5, 2)   # a missing number counts as 0
        rec = self.finish("ui", {"id": "J1", "agent": "ui", "started": 1})
        self.assertEqual(rec["token_split"], {"input": 11, "cache_write": 200, "cache_read": 3005, "output": 42})
        self.assertEqual(rec["tokens"], 3258)

    def test_follow_up_jobs_only_count_their_own_cost(self):
        with patch.dict(app.cost_seen, {}, clear=True), patch.dict(app.sessions, {}, clear=True):
            self.assertEqual(app.job_cost("ui", 0.10, "s1"), 0.10)
            app.sessions["ui"] = "s1"
            self.assertAlmostEqual(app.job_cost("ui", 0.25, "s1"), 0.15)   # same conversation: only the new part
            self.assertEqual(app.job_cost("ui", 0.05, "s2"), 0.05)         # new conversation
            app.sessions["ui"] = "s2"
            self.assertEqual(app.job_cost("ui", 0.02, "s2"), 0.02)         # total went down: Claude started counting again
            self.assertIsNone(app.job_cost("ui", None, "s2"))

    async def test_codex_cached_tokens_are_not_counted_twice(self):
        class Out:
            lines = [b'{"type":"turn.completed","usage":{"input_tokens":1000,"cached_input_tokens":900,"output_tokens":50}}\n']

            def __aiter__(self):
                return self

            async def __anext__(self):
                if not self.lines:
                    raise StopAsyncIteration
                return self.lines.pop(0)

        class Err(Out):
            lines = []

        class Proc:
            stdout, stderr, returncode = Out(), Err(), 0

            async def wait(self):
                return 0
        self.addCleanup(app.run_track.pop, "scripter", None)
        app.run_track["scripter"] = {"calls": {}, "errors": [], "tokens": 0}
        with patch.multiple(app, codex_bin=lambda: "codex", kb_snapshot=lambda *a: None, codex_args=lambda *a: ["codex"],
                            handle_codex_commands=AsyncMock(), push_usage=AsyncMock(), add_usage=lambda *a: None), \
                patch.object(app.asyncio, "create_subprocess_exec", AsyncMock(return_value=Proc())):
            await app.run_codex("scripter", "hi", 0)
        t = app.run_track["scripter"]
        self.assertEqual(t["token_split"], {"input": 100, "cache_write": 0, "cache_read": 900, "output": 50})
        self.assertEqual(t["tokens"], 1050)


if __name__ == "__main__":
    unittest.main()
