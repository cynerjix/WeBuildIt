"""A pretend Claude server for tests: plays a script of tool calls through the REAL claude program. Costs nothing.

script(request) -> list of (tool name, input); after the last one it says DONE."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USAGE = {"input_tokens": 1200, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 90}


def text_of(req):
    out = []
    for m in req["messages"]:
        c = m["content"]
        out += [c] if isinstance(c, str) else [b.get("text", "") for b in c if b.get("type") == "text"]
    return "\n".join(out)


class Fake:
    def __init__(self, script, wait=0):
        self.script, self.wait, self.results, self.requests = script, wait, [], []
        outer = self

        class H(BaseHTTPRequestHandler):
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

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if "/v1/messages" not in self.path or "count_tokens" in self.path:
                    return self.reply(b'{"input_tokens": 1}')
                req = json.loads(raw)
                block = {"type": "text", "text": "ok"}
                if req.get("tools"):
                    outer.requests.append(req)
                    time.sleep(outer.wait)
                    done = [b for m in req["messages"] if m["role"] == "user" and isinstance(m["content"], list) for b in m["content"] if b.get("type") == "tool_result"]
                    steps = outer.script(req)
                    if done:
                        outer.results.append((steps[len(done) - 1], done[-1]))
                    block = {"type": "text", "text": "DONE: finished."} if len(done) >= len(steps) else \
                        {"type": "tool_use", "id": f"toolu_{time.time_ns()}", "name": steps[len(done)][0], "input": steps[len(done)][1]}
                tool = block["type"] == "tool_use"
                msg = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": req["model"], "content": [], "stop_reason": None, "stop_sequence": None, "usage": {**USAGE, "output_tokens": 1}}
                end = {"stop_reason": "tool_use" if tool else "end_turn", "stop_sequence": None}
                if not req.get("stream"):
                    return self.reply(json.dumps({**msg, "content": [block], **end, "usage": USAGE}).encode())
                ev = [("message_start", {"message": msg}), ("content_block_start", {"index": 0, "content_block": {**block, "input": {}} if tool else {"type": "text", "text": ""}}),
                      ("content_block_delta", {"index": 0, "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])} if tool else {"type": "text_delta", "text": block["text"]}}),
                      ("content_block_stop", {"index": 0}), ("message_delta", {"delta": end, "usage": USAGE}), ("message_stop", {})]
                self.reply("".join(f"event: {t}\ndata: {json.dumps({'type': t, **d})}\n\n" for t, d in ev).encode(), "text/event-stream")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
