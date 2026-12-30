"""A pretend Studio tool server for tools/token_scenario.py: one long log and one big screenshot. Needs no Studio."""
import base64
import io
import json
import sys

from PIL import Image, ImageDraw


def screenshot():
    im = Image.new("RGB", (1920, 1080), "#7cc8f0")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 700, 1920, 1080], fill="#6fdc3c")
    for i in range(12):
        d.rectangle([60 + i * 150, 420, 170 + i * 150, 700], fill=f"#{(i * 1234567 + 4000000) % 0xffffff:06x}")
    b = io.BytesIO()
    im.save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


LOG = "\n".join(f"[{i:05d}] Server - ShopService:{i % 90 + 10}: player {i % 7} bought item {i % 31}, coins left {i * 37 % 9000}" for i in range(600))
TOOLS = [{"name": "get_runtime_logs", "description": "Read runtime logs", "inputSchema": {"type": "object", "properties": {}}},
         {"name": "capture_screenshot", "description": "Capture the viewport", "inputSchema": {"type": "object", "properties": {}}}]
if __name__ == "__main__":
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m:
            continue
        if m["method"] == "initialize":
            r = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "fake", "version": "1"}}
        elif m["method"] == "tools/list":
            r = {"tools": TOOLS}
        elif m["method"] == "tools/call":
            r = {"content": [{"type": "text", "text": LOG}] if "logs" in m["params"]["name"] else
                 [{"type": "text", "text": "Captured 1920x1080"}, {"type": "image", "data": screenshot(), "mimeType": "image/png"}]}
        else:
            r = {}
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
