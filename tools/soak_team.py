"""Four people clicking around for a while (pretend helpers): does anything grow, stall or break?   python tools/soak_team.py [minutes]"""
import asyncio
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e_team import BROWSER_ARGS, Server, invite, join, person, share  # noqa: E402


async def main(minutes):
    from playwright.async_api import async_playwright
    rnd = random.Random(7)
    async with async_playwright() as p:
        b, srv = await p.chromium.launch(args=BROWSER_ARGS + ["--js-flags=--expose-gc"]), Server(seconds=2)
        rss = lambda: int(next(x for x in Path(f"/proc/{srv.proc.pid}/status").read_text().splitlines() if x.startswith("VmRSS")).split()[1]) // 1024
        try:
            ps = [await person(b, "Neo")]
            await share(ps[0], srv)
            for n, r in (("Sam", "editor"), ("Maya", "editor"), ("Jules", "reviewer")):
                q = await person(b, n)
                await join(q, await invite(ps[0], n, r))
                ps.append(q)

            async def look(tag):
                rows = []
                for q in ps:
                    await q.pg.evaluate("window.gc && gc()")
                    rows.append(await q.pg.evaluate("[Math.round(performance.memory.usedJSHeapSize / 1e5) / 10, document.querySelectorAll('*').length, __world.info()?.geometries ?? 0]"))
                print(f"{tag:>8}  server {rss()} MB   pages [heap MB, elements, meshes] {rows}", flush=True)
            await look("start")
            end, n, next_look = time.time() + minutes * 60, 0, time.time() + 60
            while time.time() < end:
                q = rnd.choice(ps)
                what = rnd.choice(["ride", "ride", "view", "walk", "ask", "panel", "card", "leave"])
                js = {"ride": f"__world.isExploring() ? __world.ride({rnd.randint(1, 6)}) : (__world.kind() === '3d' && document.getElementById('exploreBtn').click())", "view": f"__world.isExploring() || __world.use('{rnd.choice(['2d', '3d'])}')",
                      "walk": f"__world.setJoy?.({rnd.random() * 2 - 1}, {rnd.random() * 2 - 1})", "panel": f"document.querySelector('.nb[data-panel={rnd.choice(['team', 'board', 'plan'])}]').click()", "card": "document.querySelector('.node, .chip-agent')?.click()",
                      "leave": "__world.isExploring() && document.getElementById('exitExplore').click()",
                      "ask": "fetch('/team/do', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({request: 'soak-' + Math.random().toString(36).slice(2) + Date.now(), action: 'ask', payload: {agent: 'modeler', text: 'soak'}})})"}[what]
                if what == "ask" and q is not ps[0]:
                    continue
                await q.pg.evaluate(f"(async () => {{ await ({js}); }})()")
                n += 1
                await asyncio.sleep(0.12)
                if time.time() > next_look:
                    next_look += 60
                    await look(f"{int((time.time() - end) / 60 + minutes)} min")
            for q in ps:
                await q.pg.evaluate("__world.setJoy?.(0, 0); __world.isExploring() && document.getElementById('exitExplore').click()")
            await asyncio.sleep(4)
            await look("end")
            errs = [e for q in ps for e in q.errs]
            print(n, "actions, page errors:", errs[:3] or "none", " server log:", (srv.dir / "server.log").read_text()[-300:] or "empty")
            sys.exit(bool(errs))
        finally:
            srv.close()


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 20))
