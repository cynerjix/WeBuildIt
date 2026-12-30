"""Several people in separate browsers against one real server (needs playwright + chromium). Pretend helpers: costs nothing.

    python tools/e2e_team.py [--shots folder]
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from team_server import BROWSER_ARGS, ROOT, Server  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails.append(what)


class Cable:
    """a relay between one person and the server that can be unplugged"""
    def __init__(self, port):
        self.to, self.live, self.on = port, set(), True

    async def start(self):
        self.srv = await asyncio.start_server(self.join_, "127.0.0.1", 0)
        self.port = self.srv.sockets[0].getsockname()[1]
        return self

    async def join_(self, r, w):
        if not self.on:
            return w.close()
        try:
            r2, w2 = await asyncio.open_connection("127.0.0.1", self.to)
        except OSError:
            return w.close()
        self.live |= {w, w2}

        async def pipe(a, b):
            try:
                while data := await a.read(65536):
                    b.write(data)
                    await b.drain()
            except Exception:
                pass
            b.close()
        await asyncio.gather(pipe(r, w2), pipe(r2, w))
        self.live -= {w, w2}

    def unplug(self):
        self.on = False
        for w in list(self.live):
            w.transport.abort()

    def plug(self):
        self.on = True


class Person:
    def __init__(self, name, ctx, page, errs):
        self.name, self.ctx, self.pg, self.errs = name, ctx, page, errs

    async def panel(self, name="team"):
        if not await self.pg.evaluate(f"!document.querySelector('#panel').classList.contains('hidden') && !document.querySelector('[data-p={name}]').classList.contains('hidden')"):
            await self.pg.evaluate(f"document.querySelector('.nb[data-panel={name}]').click()")
        await self.pg.wait_for_timeout(250)

    async def says(self, text, sel="#teamBox", timeout=6000):
        try:
            await self.pg.wait_for_function("([s, t]) => document.querySelector(s)?.innerText.includes(t)", arg=[sel, text], timeout=timeout)
            return True
        except Exception:
            return False


async def person(b, name, view="2d", size=(1280, 800)):
    ctx = await b.new_context(viewport={"width": size[0], "height": size[1]})
    await ctx.add_init_script("if (window === top) {localStorage.setItem('village-me', JSON.stringify({name:%r,color:'#3b82f6'}));localStorage.setItem('village-tour-v1','done');"
                              "if (!localStorage.getItem('village-view')) localStorage.setItem('village-view', %r)}" % (name, view))
    pg, errs = await ctx.new_page(), []
    pg.on("pageerror", lambda e: (errs.append(str(e)), print("   page error", name, e)))
    pg.on("console", lambda m: print("   console", name, m.text[:300]) if m.type in ("warning", "error") and "GPU" not in m.text and "WebSocket" not in m.text and "ERR_" not in m.text else None)
    return Person(name, ctx, pg, errs)


async def share(o, srv):
    await o.pg.goto(srv.local)
    await o.pg.wait_for_selector(".nb[data-panel=team]", state="attached")
    await o.pg.wait_for_timeout(1200)
    await o.panel()
    await o.pg.click("#teamBox [data-s=start] button")
    await o.pg.wait_for_load_state()
    await o.pg.wait_for_timeout(1500)
    await o.panel()


async def invite(o, name, role):
    await o.panel()
    await o.pg.fill("[data-f=invite] [name=label]", name)
    await o.pg.select_option("[data-f=invite] [name=role]", role)
    await o.pg.click("[data-f=invite] button[type=submit]")
    await o.pg.wait_for_selector("#tmLink input")
    link = await o.pg.input_value("#tmLink input")
    await o.pg.click("#tmLink [data-hide]")
    return link


async def join(p, link):
    await p.pg.goto(link)
    await p.pg.wait_for_selector("#go")
    await p.pg.fill("#n", p.name)
    await p.pg.click("#go")
    await p.pg.wait_for_selector(".nb[data-panel=team]", state="attached")
    await p.pg.wait_for_timeout(1500)
    await p.panel()


async def step1(b, srv, shots):
    o = await person(b, "Neo")
    await share(o, srv)
    check(await o.says("only one here"), "alone: says so and offers an invite")
    link = await invite(o, "Sam", "editor")
    check("#" in link and link.startswith(srv.away + "/join#"), "the invite link carries its secret after the #")
    s = await person(b, "Sam", size=(390, 844))
    await s.pg.goto(link)
    await s.pg.wait_for_selector("#go")
    check("#" not in s.pg.url, "the secret is gone from the address bar")
    if shots:
        await s.pg.screenshot(path=str(shots / "join-phone.png"))
    await s.pg.fill("#n", "Sam")
    await s.pg.click("#go")
    await s.pg.wait_for_selector("#teamBox .tmlist")
    check(await s.says("Sam (you)") and await o.says("2 people"), "Sam is in, and Neo sees it without reloading")
    check(not await s.pg.evaluate("[...document.querySelectorAll('.sb')].some(b => /knowledge|setup|night/.test(b.dataset.go) && b.getClientRects().length)"), "Sam's menu has no host-only pages")
    await s.pg.select_option("#teamBox [name=agent]", "modeler")
    await s.pg.fill("#teamBox [name=text]", "Make a checkpoint flag")
    await o.pg.fill("[data-f=invite] [name=label]", "half typed")
    await s.pg.click("#teamBox [data-s=ask] button")
    check(await o.says("Make a checkpoint flag"), "Neo sees Sam's request")
    check(await o.pg.input_value("[data-f=invite] [name=label]") == "half typed", "what Neo was typing is still there")
    if shots:
        await o.pg.screenshot(path=str(shots / "team-owner.png"))
        await s.pg.screenshot(path=str(shots / "team-phone.png"))
    await o.pg.click("[data-ok]")
    check(await s.says("Working"), "Sam sees it start")
    await s.pg.wait_for_timeout(2200)
    check(await s.says("1 finished"), "Sam sees it finish")
    # a second computer for Neo
    await o.pg.click("[data-addpc]")
    await o.pg.wait_for_selector("#tmPc input")
    pair = await o.pg.input_value("#tmPc input")
    lap = await person(b, "Neo", size=(1280, 800))
    await lap.pg.goto(pair)
    await lap.pg.wait_for_selector("#go")
    await lap.pg.click("#go")
    code = await lap.pg.inner_text(".code")
    check(await o.says(code), "Neo's first computer shows the same number")
    await o.pg.click("[data-pair='1']")
    await lap.pg.wait_for_selector("#teamBox", state="attached")
    await lap.pg.wait_for_timeout(1500)
    check(await o.says("2 people · 3 computers"), "two people on three computers")
    await lap.panel()
    check(await lap.pg.evaluate("document.querySelector('[data-f=invite]') !== null"), "the second computer has the owner's controls")
    # dead link, bad link
    d = await person(b, "Eve")
    await d.pg.goto(link)
    await d.pg.wait_for_function("document.querySelector('h1').innerText.includes('work')")
    check("already used" in await d.pg.inner_text("#box"), "a used link explains itself")
    await d.pg.goto(srv.away)
    await d.pg.wait_for_timeout(500)
    check("/join" in d.pg.url, "a stranger lands on the join page")
    # role change, then solo
    await o.panel()
    await o.pg.select_option("#teamBox [data-role]", "viewer")
    await s.pg.wait_for_function("!document.querySelector('#teamBox [data-s=ask] form')")
    check(True, "changing Sam to Viewer takes the request form away right now")
    await o.pg.click("[data-solo]")
    check("Sam loses access now" in await o.pg.inner_text("#yesModal"), "ending sharing says who loses access")
    await o.pg.click("#yesYes")
    await s.pg.wait_for_timeout(2500)
    check("shared" in await s.pg.inner_text("body"), "Sam's page is closed")
    await o.pg.wait_for_timeout(1500)
    await o.panel()
    check(await o.says("Build together"), "Neo is solo again, app still works")
    for p in (o, s, lap):
        check(not p.errs, f"no page errors for {p.name} {p.errs[:2]}")
        await p.ctx.close()


async def step2(b, srv, shots):
    (srv.dir / "workspace/vault/previews").mkdir(parents=True, exist_ok=True)
    (srv.dir / "workspace/installers").mkdir(parents=True, exist_ok=True)
    page = srv.dir / "workspace/vault/previews/shop-screen.html"
    page.write_text('<meta name="author" content="ui"><body style="font:20px sans-serif;background:#dff"><h1>Shop</h1><button onclick="this.textContent=1">Buy</button><script>document.title=1</script>')
    (srv.dir / "workspace/installers/shop-screen.lua").write_text("print('shop')")
    o = await person(b, "Neo")
    await share(o, srv)
    cable = await Cable(srv.port).start()
    links = [await invite(o, "Sam", "editor"), await invite(o, "Jules", "reviewer")]
    s, j = await person(b, "Sam", size=(390, 844)), await person(b, "Jules")
    await join(s, links[0].replace(f":{srv.port}", f":{cable.port}"))
    await join(j, links[1])
    # looking at a helper
    await j.pg.evaluate("document.querySelector('.node[data-id=modeler]').click()")
    check(await o.says("looking at Modeler"), "Team says what Jules is looking at")
    check(await o.pg.evaluate("!!document.querySelector('.node[data-id=modeler] .nhere')"), "and the Modeler's card shows Jules")
    # reviews
    await j.pg.evaluate("document.querySelector('#cardClose, #card .x')?.click()")
    await j.panel()
    await j.pg.fill("[data-note='shop-screen']", "Make the button bigger")
    await j.pg.click("[data-say='shop-screen']")
    check(await o.says("Make the button bigger"), "Neo reads Jules's comment")
    await j.pg.click("[data-vote='good']")
    check(await o.says("👍 Jules"), "Neo sees Jules's vote")
    check(not await j.pg.query_selector("[data-decide], [data-install]"), "a Reviewer has no approve or install button")
    # unplug Sam for 30 seconds while the others work
    await s.panel()
    await s.pg.fill("#teamBox [name=text]", "draft while offline")
    cable.unplug()
    check(await s.says("Reconnecting", "#teamBox", 8000) or await s.says("Offline"), "Sam's page says the connection is gone")
    check(await s.pg.evaluate("getComputedStyle(document.querySelector('#syncBar')).display !== 'none'"), "and shows a bar with Try now")
    await s.pg.click("#teamBox [data-s=ask] button")
    check(await s.says("You're offline", "#toasts"), "sending while offline is refused, not lost")
    page.write_text(page.read_text() + "<p>v2")
    await o.pg.evaluate("document.querySelector('.node[data-id=planner]').click()")
    await o.pg.fill("#cInput", "plan the harbor")
    await o.pg.press("#cInput", "Enter")
    await o.panel()
    check(await o.says("1 person", timeout=100) or await o.says("2 people"), "the others see Sam leave")
    if shots:
        await s.pg.screenshot(path=str(shots / "offline-phone.png"))
    await s.pg.wait_for_timeout(26000)
    check(await s.says("Offline"), "after a while it says Offline")
    cable.plug()
    check(await s.says("Synced", timeout=25000), "Sam is back by himself")
    check(await s.pg.input_value("#teamBox [name=text]") == "draft while offline", "Sam's draft is still there")
    check(await s.says("Version 2"), "Sam has the newest review version")
    msgs = await s.pg.evaluate("(async () => { document.querySelector('.node[data-id=planner]').click(); document.querySelector('[data-tab=messages]').click(); await new Promise(r => setTimeout(r, 500)); return document.querySelector('#card').innerText })()")
    check(msgs.count("plan the harbor") >= 1, "Sam got the message sent while he was gone")
    check(not await s.pg.evaluate("document.body.classList.contains('demo-mode')"), "and never fell back to the demo")
    # newer version while typing
    await j.pg.fill("[data-note='shop-screen']", "half a thought")
    page.write_text(page.read_text() + "<p>v3")
    await s.panel()
    await s.pg.click("#teamBox [data-s=ask] button")      # any change makes everyone look again
    check(await j.says("Your text was written for version 2"), "typing on an old version gets a warning")
    check(await j.pg.input_value("[data-note='shop-screen']") == "half a thought", "and the text is kept")
    await o.pg.click("[data-decide='1']")
    check(await o.says("Neo approved this version"), "Neo approves")
    await o.pg.click("[data-install]")
    await o.pg.click("#yesYes")
    check(await o.says("Installed by Neo", timeout=9000) and await j.says("Installed by Neo"), "installing is its own step, and everyone sees it")
    await o.pg.click("[data-key='lookshop-screen'] summary")
    await o.pg.wait_for_timeout(800)
    if shots:
        await o.pg.evaluate("document.querySelector('[data-s=reviewsHead]').scrollIntoView()")
        await o.pg.screenshot(path=str(shots / "reviews.png"))
    # host stops and starts again
    srv.stop()
    check(await o.says("Reconnecting") or await o.says("Offline"), "host app stopped: everyone sees it")
    srv.start()
    check(await o.says("Synced", timeout=30000) and await j.says("Synced", timeout=30000), "host app started again: both pages recover without a reload")
    check(await j.pg.input_value("[data-note='shop-screen']") == "half a thought", "Jules's text survived the restart")
    check(await o.says("Installed by Neo"), "the install is not repeated")
    for p in (o, s, j):
        check(not p.errs, f"no page errors for {p.name} {p.errs[:2]}")
        await p.ctx.close()


class Computer:
    """a friend's computer: the real runner.py and the real claude program, talking to a pretend Claude server"""
    def __init__(self, name, link, script, wait=0):
        import shutil
        from fake_claude import Fake
        self.home = Path(tempfile.mkdtemp(prefix=f"home-{name}-"))
        shutil.copy2(ROOT / "runner.py", self.home / "runner.py")      # only this one file, like after the download
        self.ai = Fake(script, wait)
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}, "ANTHROPIC_BASE_URL": self.ai.url, "ANTHROPIC_API_KEY": "sk-pretend", "HOME": str(self.home),
                    "VILLAGE_RUNNER_YES": "1", "VILLAGE_RUNNER_HOME": str(self.home / "r"), "VILLAGE_CLAUDE": claude_program(), "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1", "PYTHONUNBUFFERED": "1"}
        self.start(link)

    def start(self, link=None):
        self.out = open(self.home / "out.txt", "a")
        self.p = subprocess.Popen([sys.executable, "-I", "runner.py", *([link] if link else [])], cwd=self.home, env=self.env, stdout=self.out, stderr=self.out)

    def text(self):
        return (self.home / "out.txt").read_text()

    def kill(self):          # power cut: no goodbye
        self.p.kill()
        self.p.wait()


def claude_program():
    import claude_agent_sdk
    return str(next(p for p in Path(claude_agent_sdk.__file__).parent.rglob("claude*") if p.name in ("claude", "claude.exe")))


def writes(path, text, also=()):
    """a pretend helper: tries something it may not do, then writes its file"""
    def script(req):
        cwd = re.search(r"working directory: (\S+)", json.dumps(req).replace("\\n", "\n"), re.I)
        box = cwd.group(1) if cwd else "."
        return [("Read", {"file_path": "/etc/hostname"}), *also, ("Write", {"file_path": f"{box}/{path}", "content": text})]
    return script


async def connect(p, role="scripter", pool=False):
    await p.panel()
    await p.pg.evaluate("document.querySelector('[data-key=addrun]').open = true")
    if not await p.pg.is_checked(f"[data-f=runner] [value={role}]"):
        await p.pg.check(f"[data-f=runner] [value={role}]")
    if pool:
        await p.pg.check("[data-f=runner] [name=pool]")
    await p.pg.click("[data-f=runner] button[type=submit]")
    await p.pg.wait_for_selector("#tmRun textarea")
    return (await p.pg.input_value("#tmRun textarea")).split('"')[1].replace("friend.localhost", "127.0.0.1")


async def ask(p, role, text, where=None):
    await p.panel()
    await p.pg.select_option("[data-s=ask] [name=agent]", role)
    if where:
        await p.pg.select_option("[data-s=ask] [name=where]", label=where)
    await p.pg.fill("[data-s=ask] [name=text]", text)
    await p.pg.click("[data-s=ask] button[type=submit]")


async def step3(b, srv, shots):
    game = srv.dir / "workspace"
    banner = game / "src/client/RewardBanner.luau"
    banner.parent.mkdir(parents=True, exist_ok=True)
    banner.write_text("\n".join(["local Banner = {}", "Banner.Color = 'gold'"] + [f"-- line {i}" for i in range(8)] + ["Banner.Time = 3", "return Banner", ""]))
    old = banner.read_text()
    o = await person(b, "Neo")
    await share(o, srv)
    sam, maya = await person(b, "Sam", view="3d"), await person(b, "Maya", size=(390, 844))
    await join(sam, await invite(o, "Sam", "editor"))
    await join(maya, await invite(o, "Maya", "editor"))
    pcs = []
    try:
        ps = Computer("sam", await connect(sam, "ui"), writes("src/client/RewardBanner.luau", old.replace("'gold'", "'teal'"), also=[("Write", {"file_path": "/tmp/village-escape.txt", "content": "x"})]), wait=0.6)
        pm = Computer("maya", await connect(maya, "vfx"), writes("src/client/RewardBanner.luau", old.replace("Time = 3", "Time = 5")), wait=0.6)
        pcs += [ps, pm]
        check(await o.says("2 running helpers", timeout=15000), "two friends' computers are connected")
        await ask(sam, "ui", "Make the banner teal", "My computer, on my plan")
        await ask(maya, "vfx", "Show the banner longer", "My computer, on my plan")
        check(await o.says("Working"), "both jobs start on their own computers")
        check(await o.says("Make the banner teal", "#teamBox [data-s=reviews]", 45000) and await o.says("Show the banner longer", "#teamBox [data-s=reviews]", 45000), "both come back as proposals")
        check(banner.read_text() == old, "the game itself is still untouched")
        check(not Path("/tmp/village-escape.txt").exists() and any(r.get("is_error") for _, r in ps.ai.results), "the helper on Sam's PC could not leave its folder")
        check(any("You are the UI Builder" in json.dumps(q.get("system", "")) for q in ps.ai.requests), "the helper got its role")
        check("sk-pretend" not in (srv.dir / "server.log").read_text() and not any(b"sk-pretend" in f.read_bytes() for f in (srv.dir / "team").rglob("*") if f.is_file()), "Sam's Claude key never reached the host")
        card = lambda t: f"#teamBox .tmcard[data-card]:has-text('{t}')"
        await o.pg.click(card("Make the banner teal") + " [data-key^=dif] summary")
        await o.pg.wait_for_selector(card("Make the banner teal") + " .tmdiff .add")
        await o.pg.click(card("Make the banner teal") + " [data-add]")
        check(await o.says("In the game"), "Neo adds Sam's change")
        check("teal" in banner.read_text(), "the file has it now")
        check(await maya.says("Conflict") and await maya.says("both versions are kept"), "Maya sees that hers now conflicts")
        check(not await o.pg.query_selector(card("Show the banner longer") + " [data-add]"), "the conflicting one can't be added")
        await maya.pg.click(card("Show the banner longer") + " [data-key^=dif] summary")
        await maya.pg.wait_for_selector(card("Show the banner longer") + " .tmdiff pre")
        if shots:
            await maya.pg.evaluate("document.querySelector('[data-s=reviewsHead]').scrollIntoView()")
            await maya.pg.screenshot(path=str(shots / "conflict-phone.png"))
            await o.pg.evaluate("document.querySelector('[data-s=reviewsHead]').scrollIntoView()")
            await o.pg.screenshot(path=str(shots / "proposal.png"))
        await maya.pg.click("[data-merge]")
        await o.pg.wait_for_selector(card("Show the banner longer") + " [data-add]", timeout=8000)
        await o.pg.click(card("Show the banner longer") + " [data-add]")
        await o.pg.wait_for_timeout(1200)
        check("teal" in banner.read_text() and "Time = 5" in banner.read_text(), "after combining, the game has both changes")
        check(await maya.says("Game version 3"), "everyone is on game version 3")
        # Sam closes the browser, the computer keeps working
        ps.ai.wait = 1.5
        await ask(sam, "ui", "Second job")
        await o.says("Second job", "[data-s=asks]")
        await sam.pg.close()
        check(await o.says("Second job", "#teamBox [data-s=reviews]", 40000), "Sam's browser is closed, the job still finishes")
        # Maya's computer loses power during a job
        pm.ai.wait = 6
        await ask(maya, "vfx", "Slow job")
        await maya.pg.wait_for_function("document.querySelector('[data-s=asks]').innerText.includes('Working')", timeout=15000)
        await maya.pg.wait_for_timeout(1500)
        pm.kill()
        check(await maya.says("went offline during this", timeout=100000), "power cut: the job shows as interrupted, with the reason")
        pm.ai.wait = 0.3
        pm.start()
        await maya.pg.click("[data-again]")
        check(await o.says("Slow job", "#teamBox [data-s=reviews]", 45000), "after a restart Maya runs it again herself")
        await o.pg.click("[data-remove]:near(:text('Maya'))")
        await o.pg.click("#yesYes")
        for _ in range(60):
            if pm.p.poll() is not None:
                break
            await asyncio.sleep(0.5)
        check(pm.p.poll() is not None and "isn't connected" in pm.text(), "removing Maya disconnects her computer too")
        for x in (o, maya):
            check(not x.errs, f"no page errors for {x.name} {x.errs[:2]}")
    except Exception:
        for c in pcs:
            print("---", c.home.name, "\n", c.text()[-900:])
        raise
    finally:
        for c in pcs:
            if c.p.poll() is None:
                c.kill()
            c.ai.close()
    for x in (o, sam, maya):
        await x.ctx.close()


REACH = """() => {   // can you walk from the elevator to everything on this floor? (steps of 0.4)
  const w = __world, i = w.info(), key = (x, z) => x + ',' + z, S = 0.4, start = [Math.round(6 / S), Math.round(-7.8 / S)], seen = new Set([key(...start)]), todo = [start];
  while (todo.length) { const [a, b] = todo.pop(); for (const [c, d] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const n = [a + c, b + d], k = key(...n); if (!seen.has(k) && w.canWalk(n[0] * S, n[1] * S)) { seen.add(k); todo.push(n); } } }
  const at = [...seen].map(k => k.split(',').map(v => v * S));
  return i.spots.filter(s => !at.some(([x, z]) => { const near = i.spots.map(t => [Math.hypot(x - t.x, z - t.z), t.id]).sort((p, q) => p[0] - q[0])[0]; return near[1] === s.id && near[0] < 2.4; })).map(s => s.id); }"""


async def step4(b, srv, shots):
    o = await person(b, "Neo", view="3d")
    await share(o, srv)
    s, m = await person(b, "Sam", view="3d"), await person(b, "Maya", size=(390, 844))
    await join(s, await invite(o, "Sam", "editor"))
    await join(m, await invite(o, "Maya", "editor"))
    js = o.pg.evaluate
    await js("document.getElementById('panelClose').click()")
    check((await js("document.querySelectorAll('.fltag').length")) == 6, "the building shows six floors")
    if shots:
        await o.pg.screenshot(path=str(shots / "office-tower.png"))
    await o.pg.click("#exploreBtn")
    await o.pg.wait_for_timeout(700)
    desks, stuck = set(), []
    for n in (1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1):
        ok = await js(f"__world.ride({n})")
        i = await js("__world.info()")
        if not ok or i["me"]["floor"] != n:
            fails.append(f"ride to {n}")
        desks |= {x["id"] for x in i["spots"] if not x["id"].startswith("@")}
        stuck += [f"{n}:{x}" for x in await js(REACH)]
    check(len(desks) == 17 and not stuck, f"every floor up and down, all 17 desks can be reached on foot {stuck}")
    before = await js("__world.info()")
    for k in range(20):
        await js(f"__world.ride({k % 5 + 2})")
    await js("__world.ride(1)")
    after = await js("__world.info()")
    check(after["geometries"] == before["geometries"] and after["textures"] == before["textures"] and after["tags"] == before["tags"], f"20 elevator rides leave nothing behind ({before['geometries']} -> {after['geometries']} meshes, {before['tags']} -> {after['tags']} labels)")
    await o.pg.wait_for_timeout(1500)
    d0 = (await js("__world.info()"))["drawn"]
    await o.pg.wait_for_timeout(5000)
    check((await js("__world.info()"))["drawn"] == d0, "standing still draws nothing for 5 seconds")
    # walking, keys, typing
    a = (await js("__world.info()"))["me"]
    await o.pg.keyboard.down("KeyS")
    await o.pg.wait_for_timeout(700)
    calls = (await js("__world.info()"))["calls"]
    await o.pg.keyboard.up("KeyS")
    z = (await js("__world.info()"))["me"]
    check(abs(z["z"] - a["z"]) + abs(z["x"] - a["x"]) > 1 and calls < 150, f"walking works, {calls} draw calls per picture")
    await o.pg.click("#dirBtn")
    p0 = (await js("__world.info()"))["me"]
    await o.pg.keyboard.type("wasd scripter")
    check((await js("__world.info()"))["me"] == p0, "typing in the search doesn't walk")
    await o.pg.fill("#dirFind", "scripter")
    await o.pg.keyboard.press("Tab")
    await o.pg.keyboard.press("Tab")
    await o.pg.keyboard.press("Enter")
    await o.pg.keyboard.press("Enter")
    await o.pg.wait_for_timeout(2500)
    near = await js("__world.nearest()")
    check(near == "scripter" and (await js("__world.floor()")) == 2, f"keyboard only: Find, Scripter, Go to desk ({near})")
    if shots:
        await o.pg.screenshot(path=str(shots / "office-desk.png"))
    await o.pg.keyboard.press("KeyE")
    check(await js("!document.getElementById('card').classList.contains('hidden')"), "E opens the Scripter's card")
    await js("document.querySelector('#card .x').click()")
    await js("__world.landing()")
    await o.pg.wait_for_timeout(500)
    await o.pg.keyboard.press("KeyE")
    check(await js("!document.getElementById('dirModal').classList.contains('hidden')"), "E at the elevator opens the floor list")
    await o.pg.keyboard.press("Escape")
    check(await js("document.getElementById('dirModal').classList.contains('hidden') && __world.floor() === 2"), "Escape cancels, you stay where you are")
    # a floor that can't be built
    await js("(() => { const real = document.createElement.bind(document); let n = 0; document.createElement = t => { if (t === 'div' && n++ === 0) throw Error('no memory'); return real(t); }; })()")
    ok = await js("__world.ride(5)")
    check(ok is False and await js("__world.floor() === 2 && __world.canWalk(6, -7)"), "a floor that fails to load leaves you on the old one")
    check(await js("__world.ride(5)") and await js("__world.floor()") == 5, "and the next try works")
    # people
    await s.pg.evaluate("document.getElementById('panelClose').click()")
    await s.pg.click("#exploreBtn")
    await s.pg.wait_for_timeout(600)
    await s.pg.evaluate("__world.ride(3)")
    await o.pg.wait_for_timeout(1200)
    check((await js("__world.info()"))["people"] == 0, "Sam on floor 3 isn't drawn on Neo's floor 5")
    await o.panel()
    check(await o.says("Floor 3"), "Team shows Sam's floor")
    eye = await s.pg.evaluate("JSON.stringify(__world.info().me)")
    await o.pg.click("[data-visit]")
    await o.pg.wait_for_timeout(2500)
    check(await js("__world.floor()") == 3 and (await js("__world.info()"))["people"] == 1, "Visit takes Neo there, and he sees Sam")
    check(await s.pg.evaluate("JSON.stringify(__world.info().me)") == eye, "Sam wasn't moved")
    a, z = (await js("__world.info()"))["me"], json.loads(eye)
    check(abs(a["x"] - z["x"]) + abs(a["z"] - z["z"]) > 1, "and they don't stand inside each other")
    if shots:
        await o.pg.screenshot(path=str(shots / "office-together.png"))
    await o.panel()
    await o.pg.click(f"[data-meet='{await js('(async () => (await (await fetch(`/team/state`)).json()).members.find(m => m.name === `Maya`).id)()')}']")
    await m.pg.wait_for_selector("#yesModal:not(.hidden)")
    check("Neo asks you to come" in await m.pg.inner_text("#yesModal") and await m.pg.evaluate("__world.kind()") == "2d", "Maya gets an invitation, her screen doesn't change")
    await m.pg.click("#yesYes")
    await m.pg.wait_for_function("window.__world.floor() === 3", timeout=20000)
    await o.pg.wait_for_function("__world.info().people === 2", timeout=8000)
    check(True, "she says yes: now three people are on floor 3")
    if shots:
        await m.pg.wait_for_timeout(800)
        await m.pg.screenshot(path=str(shots / "office-phone.png"))
    await s.pg.evaluate("document.getElementById('view2dBtn').click()")
    await o.pg.wait_for_function("__world.info().people === 1", timeout=8000)
    check(await js("__world.floor()") == 3, "Sam switches to 2D: only his figure goes")
    # helper at work + boards
    await js("document.getElementById('panelClose').click()")
    await js("__world.ride(6)")
    await js("(() => { const p = __world.info().spots.find(s => s.id === '@plan'); __world.warp(p.x, p.z); })()")
    await o.pg.wait_for_timeout(500)
    await o.pg.keyboard.press("KeyE")
    check("Plan" in await js("document.getElementById('panelTitle').textContent"), "the roadmap wall opens the plan")
    await js("document.getElementById('panelClose').click()")
    await js("__world.ride(1)")
    await js("(() => { const p = __world.info().spots.find(s => s.id === '@library'); __world.warp(p.x, p.z); })()")
    await o.pg.wait_for_timeout(500)
    await o.pg.keyboard.press("KeyE")
    await o.pg.wait_for_timeout(800)
    check("Knowledge" in await js("document.getElementById('panelTitle').textContent"), "the bookcases open the Knowledge Library")
    calm = Person("Calm", o.ctx, await o.ctx.new_page(), [])
    await calm.pg.emulate_media(reduced_motion="reduce")
    await calm.pg.goto(srv.local + "/?demo")
    await calm.pg.wait_for_timeout(2500)
    await calm.pg.click("#exploreBtn")
    t = await calm.pg.evaluate("(async () => { const t = performance.now(); await __world.ride(4); return performance.now() - t; })()")
    check(t < 250, f"reduced motion: the elevator is instant ({t:.0f} ms)")
    await calm.pg.wait_for_timeout(1500)
    await calm.pg.close()
    for p in (o, s, m):
        check(not p.errs, f"no page errors for {p.name} {p.errs[:2]}")
        await p.ctx.close()


async def step5(b, srv, shots):
    """four people, four computers that run helpers, every mix of 2D and 3D, a slow line, and how fast changes travel"""
    (srv.dir / "workspace/src/client/ui").mkdir(parents=True, exist_ok=True)
    o = await person(b, "Neo")
    await share(o, srv)
    cable = await Cable(srv.port).start()
    ps = [o] + [await person(b, n) for n in ("Sam", "Maya", "Jules")]
    for i, p in enumerate(ps[1:]):
        link = await invite(o, p.name, "editor")
        await join(p, link.replace(f":{srv.port}", f":{cable.port}") if p.name == "Maya" else link)
    check(await o.says("4 people · 4 computers"), "four people on four computers")
    await o.pg.fill("[data-f=invite] [name=label]", "Fifth")
    await o.pg.click("[data-f=invite] button[type=submit]")
    check(await o.says("set up for 4 people", "#toasts"), "a fifth person gets a clear answer, nobody is removed")
    # every mix of views
    for three in range(5):
        for i, p in enumerate(ps):
            want = "3d" if i < three else "2d"
            if await p.pg.evaluate("__world.kind()") != want:
                await p.pg.evaluate(f"__world.use('{want}')")
        await o.pg.wait_for_timeout(500)
        text = f"mix {three}"
        await ask(ps[1], "planner", text, "The host's helpers, on the owner's plan")
        ok = [await p.says(text, "[data-s=asks]") for p in ps]
        kinds = [await p.pg.evaluate("__world.kind()") for p in ps]
        check(all(ok) and kinds.count("3d") == three, f"{three} in 3D and {4 - three} in 2D: all four see the same request")
        await o.pg.click("[data-no]")
        await o.pg.wait_for_timeout(400)
    # four builders at once, then two places
    roles = ["scripter", "ui", "vfx", "sound"]
    lanes = {"scripter": "src/server/A.luau", "ui": "src/client/ui/B.luau", "vfx": "src/client/C.luau", "sound": "src/client/D.luau"}
    pcs = []
    try:
        for p, r in zip(ps, roles):
            pcs.append(Computer(p.name.lower(), await connect(p, r), writes(lanes[r], f"return '{r}'"), wait=1.2))
        check(await o.says("4 running helpers", timeout=20000), "all four computers run helpers")
        for p, r in zip(ps, roles):
            await ask(p, r, f"job {r}", "My computer, on my plan")
        busy = 0
        for _ in range(60):
            busy = max(busy, await o.pg.evaluate("fetch('/team/state').then(r => r.json()).then(s => s.asks.filter(a => a.state === 'working').length)"))
            if busy == 4:
                break
            await asyncio.sleep(0.25)
        check(busy == 4, f"four jobs run at the same time ({busy})")
        # two of them in the 3D office while that happens
        for p in ps[:2]:
            await p.pg.evaluate("document.getElementById('panelClose').click()")
            await p.pg.evaluate("__world.use('3d').then(() => document.getElementById('exploreBtn').click())")
        for r in roles:
            check(await ps[2].says(f"job {r}", "#teamBox [data-s=reviews]", 60000), f"{r}: the proposal is there")
        st = await o.pg.evaluate("fetch('/team/state').then(r => r.json())")
        paid = {a["text"]: a["payer"][4:] for a in st["asks"] if a["text"].startswith("job ")}
        ids = {m["name"]: m["id"] for m in st["members"]}
        check(all(paid[f"job {r}"] == ids[p.name] for p, r in zip(ps, roles)) and [len({id(x) for x in c.ai.requests}) > 0 for c in pcs] == [True] * 4, "every job ran on its own person's plan")
        await o.panel()
        for r in roles:
            await o.pg.click(f"#teamBox .tmcard[data-card]:has-text('job {r}') [data-add]")
            await o.pg.wait_for_selector(f"#teamBox .tmcard[data-card]:has-text('job {r}') [data-back]")
        check(all((srv.dir / "workspace" / f).read_text() == f"return '{r}'" for r, f in lanes.items()), "all four changes are in the game")
        oks = [await p.says("Game version 5") for p in ps if not await p.panel()]
        check(all(oks), "all four pages say game version 5")
        # four in the elevator
        for i, p in enumerate(ps):
            await p.pg.evaluate("document.getElementById('panelClose').click()")
            await p.pg.evaluate("(async () => { if (__world.kind() !== '3d') await __world.use('3d'); if (!__world.isExploring()) document.getElementById('exploreBtn').click(); await __world.ride(4); })()")
        await o.pg.wait_for_timeout(1500)
        people = [(await p.pg.evaluate("__world.info()"))["people"] for p in ps]
        check(people == [3, 3, 3, 3], f"four figures on floor 4 {people}")
        if shots:
            await o.pg.screenshot(path=str(shots / "four-people.png"))
        calls = await o.pg.evaluate("__world.info().calls")
        await asyncio.gather(*[p.pg.evaluate(f"__world.ride({n})") for p, n in zip(ps, (1, 2, 3, 6))])
        await o.pg.wait_for_timeout(1500)
        at = [(await p.pg.evaluate("__world.info()")) for p in ps]
        check([x["me"]["floor"] for x in at] == [1, 2, 3, 6] and all(x["people"] == 0 for x in at), f"four riders to four floors at once, nobody stuck ({calls} draw calls with all four in view)")
        # how long until the others see a change
        for p in ps[1:]:
            await p.pg.evaluate("""() => { window.__seen = {}; const el = document.querySelector('#teamBox'); new MutationObserver(() => { for (const m of el.innerText.matchAll(/ping (\\d+)/g)) __seen[m[1]] ??= Date.now(); }).observe(el, { childList: true, subtree: true, characterData: true }); }""")
            await p.panel()
        await o.panel()
        sent = await o.pg.evaluate("""async () => { const st = await (await fetch('/team/state')).json(), name = st.reviews.find(r => r.kind === 'change').name, out = [];
          for (let i = 0; i < 100; i++) { out.push(Date.now()); const r = await fetch('/team/do', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request: 'latency-' + i + '-' + out[i], action: 'comment', payload: { name, rev: 1, text: 'ping ' + i } }) }); if (!r.ok) throw Error(await r.text()); await new Promise(r => setTimeout(r, 120)); }
          return out; }""")
        await o.pg.wait_for_timeout(1500)
        for p in ps[1:]:
            seen = await p.pg.evaluate("__seen")
            ms = sorted(seen[str(i)] - sent[i] for i in range(100) if str(i) in seen)
            check(len(ms) >= 60 and ms[int(len(ms) * .95)] < 500, f"{p.name} sees changes after {ms[len(ms) // 2]} ms, 95% within {ms[int(len(ms) * .95)]} ms (100 sent, {len(ms)} caught on screen, same machine)")
        # Maya's line hangs (not closed, just silent); the others go on
        cable.unplug()
        t = await o.pg.evaluate("(async () => { const t = performance.now(); for (let i = 0; i < 10; i++) await fetch('/team/state'); return performance.now() - t; })()")
        check(t < 3000 and await ps[1].says("3 people", timeout=9000), f"Maya drops out, the other three go on ({t:.0f} ms for 10 looks)")
        cable.plug()
        check(await ps[2].says("Synced", timeout=30000) and await o.says("4 people"), "and she is back")
        # end it
        await o.pg.click("[data-solo]")
        await o.pg.click("#yesYes")
        await o.pg.wait_for_timeout(3500)
        out = [("shared" in await p.pg.inner_text("body")) for p in ps[1:]]
        for _ in range(60):
            if all(c.p.poll() is not None or "isn't shared" in c.text() for c in pcs[1:]):
                break
            await asyncio.sleep(0.5)
        check(all(out), "make solo: all three guests are out")
        check(all((srv.dir / "workspace" / f).is_file() for f in lanes.values()), "and the finished work stays")
        for p in ps:
            check(not p.errs, f"no page errors for {p.name} {p.errs[:2]}")
    except Exception:
        for c in pcs:
            print("---", c.home.name, c.text()[-500:])
        raise
    finally:
        for c in pcs:
            if c.p.poll() is None:
                c.kill()
            c.ai.close()
    for p in ps:
        await p.ctx.close()


async def main(shots, only):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(args=BROWSER_ARGS)
        for n, step in enumerate(STEPS, 1):
            if only and n != only:
                continue
            srv = Server()
            try:
                await step(b, srv, shots)
            finally:
                srv.close()
        await b.close()
    print(f"\n{len(fails)} FAILED" if fails else "\nALL PASSED")


STEPS = [step1, step2, step3, step4, step5]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots")
    ap.add_argument("--only", type=int, help="just this step")
    a = ap.parse_args()
    if a.shots:
        Path(a.shots).mkdir(parents=True, exist_ok=True)
    asyncio.run(main(Path(a.shots) if a.shots else None, a.only))
    sys.exit(bool(fails))
