"""Browser check of the 2D view (needs: pip install playwright && playwright install chromium).

    python tools/e2e_2d_ui.py [--shots folder]

Demo mode at 1280x800 and 390x844: every menu item, chat, plan approval, Autopilot, overview, zoom and drag, keyboard only,
no three.js until 3D is opened, 3D and back, and nothing redrawn while idle. Exit code 1 on any failure.
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ui_baseline import COUNTERS, measure, serve  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


async def run(shots):
    from playwright.async_api import async_playwright
    url = serve()
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        for (w, h), tag in (((1280, 800), "desktop"), ((390, 844), "phone")):
            pg = await (await b.new_context(viewport={"width": w, "height": h}, has_touch=tag == "phone")).new_page()
            errs, urls = [], []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("request", lambda r: urls.append(r.url))
            await pg.add_init_script(COUNTERS)
            await pg.goto(url)
            await pg.wait_for_timeout(8000)   # the welcome message has faded out
            js, phone = pg.evaluate, tag == "phone"
            seen = lambda s: js(f"!!document.querySelector({s!r})?.getClientRects().length")
            three = lambda: [u for u in urls if "three.module" in u or "/addons/" in u or "world.js" in u or "starmap" in u or "libraryscene" in u]

            async def menu(item):
                if phone and not await seen(f".sb[data-go={item}]"):
                    await pg.click(".sb.fold")
                await pg.click(f".sb[data-go={item}]")
                await pg.wait_for_timeout(250)

            check(await js("__world.kind()") == "2d" and await js("document.querySelectorAll('.node').length") == 17, f"{tag}: starts in 2D with 17 helper cards")
            cdp = await pg.context.new_cdp_session(pg)
            await cdp.send("Performance.enable")
            m = await measure(pg, cdp, 30)
            check(m["repaints"] == 0 and m["frames"] == 0, f"{tag}: nothing redrawn in 30 idle seconds ({m['repaints']} repaints, {m['frames']} frames, {m['main_thread_ms']} ms)")
            if shots:
                await pg.screenshot(path=str(shots / f"2d-{tag}.png"))
            for item, panel in (("plan", "plan"), ("board", "board"), ("create", "create"), ("assets", "assets"), ("knowledge", "knowledge"),
                                ("library", "library"), ("feed", "feed"), ("setup", "setup")):
                await menu(item)
                on = await js(f"!document.querySelector('#panel').classList.contains('hidden') && !document.querySelector('[data-p={panel}]').classList.contains('hidden')")
                check(on and await js(f"document.querySelector('.sb[data-go={item}]').classList.contains('on')"), f"{tag}: menu opens {item}")
                r = await js("(() => { const a = document.querySelector('#panel').getBoundingClientRect(), b = document.querySelector('#side').getBoundingClientRect(); return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom; })()")
                check(not r, f"{tag}: {item} panel doesn't sit on the menu")
                await pg.click("#panelClose")
            await menu("night")
            check(await seen("#nightModal"), f"{tag}: Night shift opens")
            await js("document.querySelector('#nightModal').classList.add('hidden')")
            await menu("research")
            check(await seen("#dash") and await seen("#side"), f"{tag}: Game research opens, menu stays")
            await menu("overview")
            check(await seen("#overview .ovgrid") and not await seen("#dash"), f"{tag}: overview replaces it")
            await menu("autopilot")
            await pg.wait_for_timeout(500)
            check(await js("document.querySelector('.sb[data-go=autopilot]').getAttribute('aria-pressed') === String(document.querySelector('#autoPilot').classList.contains('on'))"), f"{tag}: Autopilot state is mirrored")
            await menu("home")
            check(not await seen("#overview"), f"{tag}: Helpers goes back to the canvas")

            # chat with the Planner, approve the plan, watch cards and wires
            await pg.click(".node[data-id=planner]")
            await pg.fill("#cInput", "make an obby tycoon")
            await pg.click("#cForm button[type=submit]")
            await pg.wait_for_function("document.querySelector('#planBadge') && !document.querySelector('#planBadge').classList.contains('hidden')", timeout=25000)
            check(await js("!document.querySelector('.sb[data-go=plan] .sbn').classList.contains('hidden')"), f"{tag}: the plan badge shows in the menu")
            if await seen("#cClose"):
                await pg.click("#cClose")
            if not await seen("[data-p=plan]"):
                await menu("plan")
            ok = pg.locator("#planBox button", has_text="Approve").first
            await ok.click()
            if await seen("#panelClose"):
                await pg.click("#panelClose")
            await js("window.__lit = 0; new MutationObserver(l => l.forEach(x => { if (x.target.classList?.contains('on')) __lit++; })).observe(document.querySelector('.wires'), {subtree: true, attributes: true, attributeFilter: ['class']})")
            await pg.wait_for_function("document.querySelectorAll('.node[data-st=working]').length > 0", timeout=20000)
            check(True, f"{tag}: approved plan starts work, cards show it")
            if shots:
                await pg.wait_for_timeout(1500)
                await pg.screenshot(path=str(shots / f"2d-{tag}-working.png"))
            await pg.wait_for_function("__lit > 0", timeout=30000)
            await pg.wait_for_function("[...document.querySelectorAll('.nres')].filter(e => e.textContent).length > 1", timeout=40000)
            check(True, f"{tag}: a wire lit up and cards show results")
            await menu("overview")
            await pg.wait_for_timeout(2500)
            check(await seen(".ovheat td:not(.l0)"), f"{tag}: the heat grid fills with today's jobs")
            check(await js("document.querySelector('#overview').scrollWidth <= document.querySelector('#overview').clientWidth"), f"{tag}: overview has no sideways scroll")
            if shots:
                await pg.screenshot(path=str(shots / f"overview-{tag}.png"))
            await menu("home")

            # move and zoom, then keyboard only
            a = await js("document.querySelector('.fplane').style.transform")
            await pg.mouse.move(w * .5, h * .78 if phone else h * .95)
            await pg.mouse.down(); await pg.mouse.move(w * .5 + 40, h * .5, steps=4); await pg.mouse.up()
            check(a != await js("document.querySelector('.fplane').style.transform") and not await seen("#card"), f"{tag}: dragging moves the canvas and opens nothing")
            await pg.click(".fzoom [data-z=fit]")
            await js("document.querySelector('.node[data-id=security]').focus()")
            await pg.keyboard.press("Shift+Tab"); await pg.keyboard.press("Tab")
            check(await js("""(() => { const r = document.activeElement.getBoundingClientRect(); return document.activeElement.dataset.id === 'security' && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight; })()"""),
                  f"{tag}: Tab reaches the last helper and scrolls it into view")
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(300)
            check(await seen("#card") and "Security" in await pg.text_content("#cName"), f"{tag}: Enter opens its chat")
            await pg.keyboard.press("Escape")
            check(not await seen("#card"), f"{tag}: Esc closes it")
            await js("document.querySelector('.sb[data-go=board]').focus()"); await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(200)
            check(await seen("[data-p=board]"), f"{tag}: the menu works from the keyboard")
            await pg.keyboard.press("Escape")

            await js("""(() => { const b = document.createElement('button'); b.className = 'undojob'; b.dataset.undo = 'x'; b.id = 'tryUndo'; b.textContent = 'Undo'; document.body.append(b); b.click(); })()""")
            check(await seen("#yesModal") and await js("document.activeElement.id") == "yesNo", f"{tag}: Undo asks first, with Cancel focused")
            await pg.keyboard.press("Escape")
            check(not await seen("#yesModal") and not await js("document.querySelector('#tryUndo').disabled"), f"{tag}: Esc cancels the undo")
            await js("document.querySelector('#tryUndo').click()"); await pg.click("#yesYes")
            check(await js("document.querySelector('#tryUndo').textContent") == "Undoing…", f"{tag}: saying yes starts it")
            await js("document.querySelector('#tryUndo').remove()")

            await menu("help")
            await pg.wait_for_timeout(300)
            spots = 0
            for _ in range(11):
                spots += await js("document.querySelector('#tourSpot').getBoundingClientRect().width > 12")
                await pg.click("#tourNext"); await pg.wait_for_timeout(120)
            check(spots >= (6 if phone else 9), f"{tag}: the tour points at real things ({spots} of 10)")
            await pg.click("#tourNext")
            check(await seen("#card") and not await seen("#tour"), f"{tag}: the tour ends at the Planner")
            await pg.click("#cClose")
            check(not three(), f"{tag}: no three.js file was loaded in 2D")

            await menu("view3d")
            await pg.wait_for_function("__world.kind() === '3d'", timeout=60000)
            await pg.wait_for_timeout(2500)
            check(bool(three()) and await seen("#scene") and await seen("#dock"), f"{tag}: 3D opens on demand")
            await js("document.querySelector('#exploreBtn').click()"); await pg.wait_for_timeout(800)
            check(await js("__world.isExploring()"), f"{tag}: walking around works after the switch")
            await js("document.querySelector('#view2dBtn').click()"); await pg.wait_for_timeout(1200)
            check(await js("__world.kind()") == "2d" and not await seen("#exploreUI") and not await seen("#scene"), f"{tag}: back to 2D")
            await js("__b.t.length = 0; __b.draws = 0"); await pg.wait_for_timeout(1500)
            check(await js("__b.draws") == 0, f"{tag}: the 3D village stopped drawing")
            check(await js("localStorage.getItem('village-view')") == "2d", f"{tag}: the choice is remembered")
            check(not errs, f"{tag}: no page errors {errs[:2]}")
        await b.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    folder = Path(a.shots) if a.shots else None
    if folder:
        folder.mkdir(parents=True, exist_ok=True)
    asyncio.run(run(folder))
    print(f"{len(fails)} failed" if fails else "all good")
    sys.exit(bool(fails))
