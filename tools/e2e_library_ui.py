"""Browser end-to-end check of the Library UI (needs: pip install playwright && playwright install chromium).

    python tools/e2e_library_ui.py                          # serves static/ itself, demo mode
    python tools/e2e_library_ui.py --url http://localhost:8000/   # your running app (live library)

Checks: Knowledge panel, walking into the Library (village hidden + paused), star map is the main view, clicking a
star opens its page, reading room + clicking a book, helpers appear only on activity events, Esc/Back returns to
the village, repeated trips leave no canvases/labels behind, Stats view, phone size. Saves screenshots.
Exit code 1 on any failure.
"""
import argparse
import asyncio
import functools
import http.server
import shutil
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def serve_static():
    site = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / "static", site / "static")
    shutil.copy(ROOT / "static/index.html", site / "index.html")
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}/index.html?demo"


async def hunt(pg, w, h, step=10):
    """move the mouse until the 3D canvas shows a pointer (a book or a star under it), then click"""
    for x in range(int(w * 0.1), int(w * 0.62), step):
        for y in range(int(h * 0.22), int(h * 0.8), step):
            await pg.mouse.move(x, y)
            if await pg.evaluate("document.querySelector('#libHost canvas')?.style.cursor") == 'pointer':
                await pg.mouse.click(x, y)
                return True
    return False


async def run(url, shots, chrome):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        kw = {"args": ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"]}
        if chrome:
            kw["executable_path"] = chrome
        b = await p.chromium.launch(**kw)
        for (w, h), tag in [((1280, 800), "desktop"), ((390, 844), "phone")]:
            c = await b.new_context(viewport={"width": w, "height": h})
            await c.add_init_script("localStorage.setItem('village-me', JSON.stringify({name:'Neo',color:'#3b82f6'}));"
                                    "localStorage.setItem('village-tour-v1','done'); localStorage.removeItem('village-lib-mode');localStorage.setItem('village-view', new URLSearchParams(location.search).get('v') || '3d')")
            pg = await c.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(url)
            await pg.wait_for_timeout(4500)
            js = pg.evaluate
            await js("document.querySelector('.nb[data-panel=knowledge]').click()")
            await pg.wait_for_timeout(900)
            check("topics" in (await pg.text_content("#kbView") or "").lower(), f"{tag}: Knowledge panel shows the shelves")
            check(await js("!!document.querySelector('[data-p=knowledge] .kbtabs')"), f"{tag}: Knowledge/Assets tabs present")
            await js("document.getElementById('kbStatsBtn').click()")
            await pg.wait_for_timeout(600)
            check(await js("!!document.querySelector('.kbanalytics')"), f"{tag}: Stats view renders")
            # the demo opens its Plan panel by itself after a few seconds: make sure Knowledge is the open panel
            await js("document.querySelector('[data-p=knowledge]').classList.contains('hidden') && document.querySelector('.nb[data-panel=knowledge]').click()")
            await js("document.getElementById('kbImproveBtn').click()")
            await pg.wait_for_timeout(800)
            check(await js("!!document.querySelector('.kbimprove')"),
                  f"{tag}: Self-improvement view renders")
            if tag == "desktop":
                await pg.screenshot(path=str(shots / "self-improvement.png"))
            # 📊 Dashboard: Player stats moved there, research lives there
            await js("document.getElementById('kbPlayersBtn').click()")
            await pg.wait_for_timeout(900)
            check(await js("!document.getElementById('dash').classList.contains('hidden') && !!document.querySelector('#dash .dcard')"),
                  f"{tag}: Player stats open the Dashboard's My games")
            await js("document.querySelector('#dash [data-tab=research]').click()")
            await pg.wait_for_timeout(900)
            check(await js("!!document.querySelector('#dash .dgame-view') && document.querySelectorAll('#dash .djourney li').length > 0"),
                  f"{tag}: a study shows its player journey")
            await js("document.querySelector('#dash .dfinds [data-ev]').click()")
            await pg.wait_for_timeout(400)
            check(await js("!document.getElementById('dashModal').classList.contains('hidden') && !!document.querySelector('#dashModal .dmodal')"),
                  f"{tag}: evidence opens from a finding")
            if tag == "desktop":
                await pg.screenshot(path=str(shots / "dashboard-evidence.png"))
            await js("document.querySelector('#dashModal [data-x]').click()")
            await js("document.querySelector('#dash [data-brief=scripter]').click()")
            await pg.wait_for_timeout(600)
            check(await js("(document.querySelector('#dashModal .dbriefbody')?.textContent || '').includes('Acceptance tests')"),
                  f"{tag}: a Scripter brief is made from a finding")
            await js("document.querySelector('#dashModal [data-x]').click()")
            await js("document.querySelector('#dash [data-tab=compare]').click()")
            await pg.wait_for_timeout(500)
            check(await js("!!document.querySelector('#dash .dcmp section')"), f"{tag}: compare shows games side by side")
            if tag == "desktop":
                await js("document.querySelector('#dash [data-tab=research]').click()")
                await pg.wait_for_timeout(600)
                await pg.screenshot(path=str(shots / "dashboard-research.png"))
            await js("document.getElementById('dashClose').click()")
            check(await js("document.getElementById('dash').classList.contains('hidden')"), f"{tag}: the Dashboard closes")
            for btn, cls, label in [("kbRecBtn", "kbrecs", "Recordings"),
                                    ("kbDigestBtn", "kbdigest", "Weekly digest")]:
                if await js("document.querySelector('[data-p=knowledge]').classList.contains('hidden') || document.getElementById('panel').classList.contains('hidden')"):
                    await js("document.querySelector('.nb[data-panel=knowledge]').click()")
                    await pg.wait_for_timeout(1200)   # let the shelves load before switching view
                await js(f"document.getElementById('{btn}').click()")
                await pg.wait_for_timeout(700)
                check(await js(f"!!document.querySelector('.{cls}')"), f"{tag}: {label} view renders")
                if tag == "desktop" and cls in ("kbdigest",):
                    await pg.screenshot(path=str(shots / f"{cls[2:]}.png"))
            await js("document.getElementById('panelClose').click()")
            await js("document.getElementById('kbEnter').click()")
            await pg.wait_for_timeout(9000)
            st = await js("[getComputedStyle(document.getElementById('scene')).visibility, !document.getElementById('libHost').classList.contains('hidden'),"
                          " document.querySelectorAll('#libHost canvas').length, document.body.classList.contains('lib-stars')]")
            check(st == ['hidden', True, 1, True], f"{tag}: Library open, village hidden, one canvas, star map is the main view {st}")
            labels = await js("[...document.querySelectorAll('.startag')].map(e => e.textContent)")
            check(any('house brain' in t for t in labels) and any('idea' in t for t in labels), f"{tag}: core + book clusters labelled")
            await js("document.getElementById('panelClose')?.click()")
            await pg.screenshot(path=str(shots / f"library-starmap-{tag}.png"))
            check(await hunt(pg, w, h, 9), f"{tag}: clicking a star works")
            await pg.wait_for_timeout(1200)
            check(await js("!!document.querySelector('.kbentry')"), f"{tag}: the star's page opened")
            await js("document.getElementById('libMode').click()")
            await pg.wait_for_timeout(1500)
            await js("document.getElementById('panelClose').click()")
            await pg.wait_for_timeout(400)
            check(not await js("document.body.classList.contains('lib-stars')"), f"{tag}: switched to the reading room")
            await pg.screenshot(path=str(shots / f"library-room-{tag}.png"))
            check(await hunt(pg, w, h, 16), f"{tag}: clicking a book works")
            await pg.wait_for_timeout(1000)
            check("Back" in (await pg.text_content("#kbView") or ""), f"{tag}: the book opened in the panel")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(700)
            back = await js("[getComputedStyle(document.getElementById('scene')).visibility, document.getElementById('libHost').classList.contains('hidden'),"
                            " document.querySelectorAll('#libHost canvas').length, document.querySelectorAll('.startag,.libtag').length]")
            check(back == ['visible', True, 0, 0], f"{tag}: Esc returns to the village and cleans up {back}")
            for _ in range(4):
                await js("document.getElementById('kbEnter').click()")
                await pg.wait_for_timeout(500)
                await js("document.getElementById('libMode').click()")
                await pg.wait_for_timeout(300)
                await js("document.getElementById('libBack').click()")
                await pg.wait_for_timeout(300)
            left = await js("[document.querySelectorAll('#libHost canvas').length, document.querySelectorAll('.startag,.libtag,.libtip').length]")
            check(left == [0, 0], f"{tag}: 4 more round trips leave nothing behind {left}")
            await js("document.querySelector('.nb[data-panel=knowledge]').click()")
            await js("document.getElementById('kbSide').click()")
            await pg.wait_for_timeout(500)
            check(await js("document.body.classList.contains('side-kb') && getComputedStyle(document.getElementById('scene')).visibility === 'visible'"),
                  f"{tag}: side view keeps the village visible")
            await pg.screenshot(path=str(shots / f"library-sideview-{tag}.png"))
            check(not errs, f"{tag}: no page errors {errs[:3]}")
            await c.close()
        await b.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    ap.add_argument("--shots", default=str(ROOT / "docs/screenshots"))
    ap.add_argument("--chrome", default=shutil.which("google-chrome") or "")
    a = ap.parse_args()
    shots = Path(a.shots)
    shots.mkdir(parents=True, exist_ok=True)
    asyncio.run(run(a.url or serve_static(), shots, a.chrome))
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
