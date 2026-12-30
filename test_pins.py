import json
from pathlib import Path

import setupcheck

ROOT = Path(__file__).parent


def test_example_config_is_pinned():
    cfg = json.loads((ROOT / "config.example.json").read_text())
    assert setupcheck.unpinned(cfg) == []
    args = cfg["mcp_servers"]["robloxstudio"]["args"]
    assert "@chrrxs/robloxstudio-mcp@" + setupcheck.STUDIO_MCP_VER in args
    assert cfg["mcp_servers"]["blender"]["args"] == setupcheck.BLENDER["args"]


def test_unpinned_catches_latest_and_bare():
    cfg = {"mcp_servers": {
        "a": {"command": "npx", "args": ["-y", "@chrrxs/robloxstudio-mcp@latest", "--auto-install-plugin"]},
        "b": {"command": "npx", "args": ["-y", "some-pkg"]},
        "c": {"command": "uvx", "args": ["mcp-for-blender"]},
        "d": {"command": "cmd", "args": ["/c", "npx", "-y", "other@latest"]},
        "ok1": {"command": "C:/x/npx.cmd", "args": ["-y", "@scope/thing@1.2.3"]},
        "ok2": {"command": "uvx", "args": ["mcp-for-blender==2.7.0"]},
        "ok3": {"command": "cmd.exe", "args": ["/c", "cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat"]},
    }}
    bad = setupcheck.unpinned(cfg)
    assert sorted(b.split(":")[0] for b in bad) == ["a", "b", "c", "d"]


def test_check_all_warns(tmp_path):
    cfg = {"mcp_servers": {"robloxstudio": {"command": "npx", "args": ["-y", "@chrrxs/robloxstudio-mcp@latest"]}}}
    rows = {r["id"]: r for r in setupcheck.check_all(cfg, tmp_path)}
    assert rows["pinned"]["status"] == "warn"
    assert "latest" in rows["pinned"]["detail"]
