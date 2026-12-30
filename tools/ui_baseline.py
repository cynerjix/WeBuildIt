"""Screen speed benchmark in demo mode (needs: pip install playwright && playwright install chromium).

    python tools/ui_baseline.py --label before            # writes docs/benchmarks/ui_before.json

At 1280x800 and 390x844 it measures frames, draw calls, repaints and main-thread time for 30 idle seconds, then again
with every helper working, plus the page weight. --view picks the 2D canvas or the 3D village. The demo's own show (fake visitors, auto plan) is switched off in a
temp copy so "idle" really is idle. Headless Chrome draws with the CPU: only compare runs from the same machine.
"""
import argparse
import asyncio
import functools
import http.server
import json
import os
import platform
import shutil
import statistics
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOW = ["setInterval(botTick, 120);", "setTimeout(() => planner('make an obby tycoon', 1), 2200);"]

# counts frames, how long each frame's own code takes, and WebGL draw calls (shadows and glow passes included)
COUNTERS = """
window.__b = {t: [], js: [], draws: 0};
const raf = window.requestAnimationFrame.bind(window);
let last = 0;
window.requestAnimationFrame = f => raf(t => {
  const a = performance.now(); f(t); const d = performance.now() - a;
  if (t !== last) { __b.t.push(t); __b.js.push(d); last = t; } else __b.js[__b.js.length - 1] += d;
});
for (const C of [window.WebGL2RenderingContext, window.WebGLRenderingContext]) if (C)
  for (const n of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']) {
    const old = C.prototype[n]; if (old) C.prototype[n] = function (...a) { __b.draws++; return old.apply(this, a); };
  }
localStorage.setItem('village-me', JSON.stringify({name: 'Neo', color: '#3b82f6'}));
localStorage.setItem('village-tour-v1', 'done');
"""


def serve():
    site = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / "static", site / "static")
    shutil.copy(ROOT / "static/index.html", site / "index.html")
    demo = site / "static/demo.js"
    js = demo.read_text(encoding="utf-8")
    for line in SHOW:
        if line not in js:
            raise SystemExit(f"demo.js changed, can't switch the show off: {line}")
        js = js.replace(line, "")
    demo.write_text(js, encoding="utf-8")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}/index.html?demo"


async def measure(pg, cdp, secs):
    async def metrics():
        return {m["name"]: m["value"] for m in (await cdp.send("Performance.getMetrics"))["metrics"]}
    paints, done = [0, 0], asyncio.get_running_loop().create_future()

    def count(e):
        for x in e["value"]:
            paints[0] += x["name"] == "Paint"
            paints[1] += x["name"] == "UpdateLayoutTree"
    cdp.on("Tracing.dataCollected", count)
    cdp.once("Tracing.tracingComplete", lambda e: done.set_result(1))
    await cdp.send("Tracing.start", {"transferMode": "ReportEvents", "traceConfig": {"includedCategories": ["devtools.timeline"]}})
    await pg.evaluate("Object.assign(__b, {t: [], js: [], draws: 0})")
    a, t0 = await metrics(), time.perf_counter()
    await asyncio.sleep(secs)
    b, real = await metrics(), time.perf_counter() - t0
    got = await pg.evaluate("({t: __b.t, js: __b.js, draws: __b.draws, working: document.querySelectorAll('.tag.working, .node[data-st=working]').length})")
    await cdp.send("Tracing.end")
    await asyncio.wait_for(done, 60)
    cdp.remove_listener("Tracing.dataCollected", count)
    gaps = sorted(y - x for x, y in zip(got["t"], got["t"][1:]))
    n = len(got["js"])
    return {"seconds": round(real, 1), "frames": n, "fps": round(n / real, 1),
            "frame_ms_median": round(statistics.median(gaps), 1) if gaps else None,
            "frame_ms_p95": round(gaps[int(len(gaps) * .95)], 1) if gaps else None,
            "frame_js_ms_avg": round(sum(got["js"]) / n, 2) if n else 0,
            "draw_calls_per_frame": round(got["draws"] / n, 1) if n else 0,
            "main_thread_ms": round((b["TaskDuration"] - a["TaskDuration"]) * 1000),
            "script_ms": round((b["ScriptDuration"] - a["ScriptDuration"]) * 1000),
            "layout_style_ms": round((b["LayoutDuration"] + b["RecalcStyleDuration"] - a["LayoutDuration"] - a["RecalcStyleDuration"]) * 1000),
            "layouts": int(b["LayoutCount"] - a["LayoutCount"]), "repaints": paints[0], "style_updates": paints[1], "helpers_shown_working": got["working"]}


async def run(args):
    from playwright.async_api import async_playwright
    url = serve()
    shots = Path(args.shots) if args.shots else None
    out = {"label": args.label, "view": args.view, "date": time.strftime("%Y-%m-%d"), "machine": f"{platform.system()} {os.cpu_count()} cores, no GPU (SwiftShader)",
           "idle_seconds": args.secs, "sizes": {}}
    async with async_playwright() as p:
        kw = {"args": ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]}
        if args.chrome:
            kw["executable_path"] = args.chrome
        for w, h in ((1280, 800), (390, 844)):
            b = await p.chromium.launch(**kw)   # a fresh browser each time, so nothing is cached
            out["browser"] = b.version
            pg = await (await b.new_context(viewport={"width": w, "height": h})).new_page()
            await pg.add_init_script(COUNTERS + f"localStorage.setItem('village-view', '{args.view}');")
            errs, sizes = [], {}
            pg.on("pageerror", lambda e: errs.append(str(e)))
            cdp = await pg.context.new_cdp_session(pg)
            await cdp.send("Performance.enable")
            await cdp.send("Network.enable")
            urls = {}
            cdp.on("Network.responseReceived", lambda e: urls.update({e["requestId"]: e["response"]["url"]}))
            cdp.on("Network.loadingFinished", lambda e: sizes.update({e["requestId"]: e["encodedDataLength"]}))
            await pg.goto(url)
            await pg.wait_for_timeout(args.warmup * 1000)
            seen = -1
            for _ in range(60):   # wait until it has settled: nothing drawn for 2 seconds, or (old islands) 150 frames of a loop that never stops
                n = await pg.evaluate("__b.t.length")
                if n == seen or n > 150:
                    break
                seen = n
                await pg.wait_for_timeout(2000)
            weight = {}
            for r, n in sizes.items():
                name = urls.get(r, "?").split("?")[0].split("/", 3)[-1]
                weight[name] = weight.get(name, 0) + n
            top = sorted(weight.items(), key=lambda x: -x[1])
            r = {"page_kb": round(sum(weight.values()) / 1024), "requests": len(sizes),
                 "three_js_kb": round(sum(n for k, n in weight.items() if "three.module" in k or "addons/" in k) / 1024),
                 "biggest_files_kb": {k: round(n / 1024) for k, n in top[:6]}}
            r["idle"] = await measure(pg, cdp, args.secs)
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
                await pg.screenshot(path=str(shots / f"{args.label}-{w}x{h}.png"), timeout=120000)
            r["helpers_working"] = await pg.evaluate(
                "() => { const ids = [...document.querySelectorAll('[id^=dock-]')].map(e => e.id.slice(5));"
                "ids.forEach(i => window.__world.setWorking(i, true, 'benchmark')); return ids.length; }")
            await pg.wait_for_timeout(2000)
            r["all_working"] = await measure(pg, cdp, args.secs)
            if args.view == "3d" and await pg.evaluate("!!__world.info?.()"):      # the office: on the busiest floor, standing and walking
                await pg.evaluate("localStorage.setItem('village-floor', '4'); document.getElementById('panelClose').click(); document.getElementById('exploreBtn').click()")
                await pg.wait_for_timeout(2500)
                r["on_a_floor_all_working"] = await measure(pg, cdp, min(args.secs, 10))
                walk = asyncio.create_task(measure(pg, cdp, min(args.secs, 10)))
                for i in range(5):
                    await pg.keyboard.down("KeyS" if i % 2 == 0 else "KeyW")
                    await asyncio.sleep(1.8)
                    await pg.keyboard.up("KeyS" if i % 2 == 0 else "KeyW")
                r["walking_all_working"] = await walk
                r["office"] = await pg.evaluate("(({calls, triangles, geometries, ratio}) => ({calls, triangles, geometries, ratio}))(__world.info())")
            r["page_errors"] = errs
            out["sizes"][f"{w}x{h}"] = r
            await b.close()
    f = ROOT / "docs/benchmarks" / f"ui_{args.label}.json"
    f.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="now")
    ap.add_argument("--view", choices=["2d", "3d"], default="2d")
    ap.add_argument("--secs", type=int, default=30)
    ap.add_argument("--warmup", type=int, default=25)
    ap.add_argument("--chrome", default="", help="path to Chrome if Playwright's own isn't installed")
    ap.add_argument("--shots", default="", help="folder for screenshots")
    asyncio.run(run(ap.parse_args()))
