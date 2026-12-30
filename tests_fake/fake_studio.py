# pretend Roblox Studio MCP for tests: list_roblox_studios, execute_luau, open_cloud_invoke
import json
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else "ok"
polls = 0
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    r = None
    if m["method"] == "initialize":
        r = {"serverInfo": {"name": "RobloxStudio"}}
    elif m["method"] == "tools/list":
        r = {"tools": [{"name": n, "inputSchema": {"properties": {}}} for n in ("list_roblox_studios", "execute_luau", "open_cloud_invoke")]}
    else:
        n, a = m["params"]["name"], m["params"]["arguments"]
        if n == "list_roblox_studios":
            t = json.dumps({"studios": [] if mode == "noplace" else [{"id": "s1", "mode": "Edit"}]})
        elif n == "execute_luau":
            if "FindFirstChild" in a.get("code", ""):
                t = "false,false" if mode == "nocode" else "true,true"
            else:
                t = "89313743"
        elif mode == "noscope":
            r = {"isError": True, "content": [{"type": "text", "text": "Could not acquire an Open Cloud access token: Scope 'asset:write' has not been granted."}]}
        elif a["method"] == "POST":
            req = json.loads(a["body"])["request"]
            assert req["creationContext"]["creator"]["userId"] == "89313743" and a["files"][0]["name"] == "fileContent"
            t = "Status 200\n" + json.dumps({"path": "operations/op123", "operationId": "op123", "done": False})
        else:
            polls += 1
            t = "Status 200\n" + json.dumps({"path": "operations/op123", "done": polls >= 2,
                                             **({"response": {"assetId": "987654321"}} if polls >= 2 else {})})
        r = r or {"content": [{"type": "text", "text": t}]}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
