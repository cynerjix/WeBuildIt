"""Discord bot: talk to your village from your phone.

- DM the bot like you'd type in the village: it goes to the Director (or "@scripter ..." / "scripter: ..." for one
  helper) and the answer comes back to Discord when the job finishes.
- Commands: status, plan, digest, stats, recordings, help (plain words in a DM, or slash commands).
- It pings you when something needs you: a plan to approve (Approve / Send back buttons), a helper question
  (one button per option), Studio needed, failed tasks, finished plans, self-improvement reviews, recordings,
  and the weekly digest.
- Only obeys ONE Discord account: discord_owner_id in config.json. Everyone else is ignored.
- The token lives in config.json on your PC (discord_bot_token). This module never logs or sends it anywhere.

The Brain holds all the logic (tested without Discord); run_discord() is the thin discord.py glue.
"""
import asyncio
import re
import time

HELP = """**What I can do** (only for you)
• Just type: it goes to the 👑 Director, and I'll send the answer here when it's done.
• `@scripter add a coin shop` or `scripter: …` talks to one helper.
• `status`: who's working on what, the plan, what's waiting on you.
• `plan`: the current plan, with Approve / Send back buttons if it's waiting.
• `digest`: this week's summary · `stats`: real player numbers · `recordings`: latest playtest recording
• I'll ping you when a plan needs approval, a helper asks you something, Studio needs opening, tasks fail, or the weekly digest is ready."""
COMMANDS = {"help", "status", "plan", "digest", "stats", "recordings", "recording"}
LIMIT = 1900


def chunks(text, n=LIMIT):
    text = text or ""
    out = []
    while len(text) > n:
        cut = text.rfind("\n", 0, n)
        cut = cut if cut > n // 2 else n
        out.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return out + ([text] if text else [])


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


class Brain:
    """everything the bot decides, no Discord objects in here"""

    def __init__(self, api, owner_id=0, alerts=None):
        self.api = api
        self.owner = int(owner_id or 0)
        self.alerts = set(alerts or ["plan", "question", "studio", "failed", "done", "review", "recording", "digest"])
        self.out = asyncio.Queue()          # messages to send: {"content", "buttons", "file", "embed"}
        self.pending = []                    # [(aid, key, sent_at)] replies we owe
        self.seen_plans, self.seen_questions = set(), set()
        self.last_studio = self.last_fail = 0.0
        self.fail_batch = []

    # ---------- who may talk
    def allowed(self, user_id):
        return bool(self.owner) and int(user_id) == self.owner

    def stranger_reply(self, user_id, is_dm):
        if self.owner or not is_dm:
            return None
        return (f"Hi! I don't take orders from anyone yet. Your Discord user ID is **{user_id}**.\n"
                f"Put `\"discord_owner_id\": \"{user_id}\"` in config.json and restart the village; then I'll work for you only.")

    # ---------- incoming text
    def find_agent(self, word):
        w = norm(word)
        if not w:
            return None
        for aid, a in self.api["agents"]().items():
            if w in (norm(aid), norm(a["name"])) or (len(w) >= 4 and norm(a["name"]).startswith(w)):
                return aid
        return None

    def route(self, text):
        t = (text or "").strip()
        low = t.lower().lstrip("/!")
        if low in COMMANDS:
            return ("cmd", low, "")
        m = re.match(r"^@?([\w ]{2,30}?)\s*[:,]\s*(.+)$", t, re.S) or re.match(r"^@(\S+)\s+(.+)$", t, re.S)
        if m:
            aid = self.find_agent(m.group(1))
            if aid:
                return ("tell", aid, m.group(2).strip())
        return ("tell", "director", t)

    async def handle_text(self, text, who):
        kind, a, body = self.route(text)
        if kind == "cmd":
            return await self.command(a)
        if not body:
            return [{"content": "Type a message, or `help`."}]
        info = self.api["agents"]().get(a, {})
        problem = await self.api["tell"](a, body, who)
        if problem:
            return [{"content": f"⚠️ {problem}"}]
        self.pending.append((a, body[:300], time.time()))
        return [{"content": f"👍 Sent to {info.get('emoji', '')} {info.get('name', a)}. I'll send the answer here when it's done."}]

    async def command(self, c):
        if c == "help":
            return [{"content": HELP}]
        if c == "status":
            return [{"content": x} for x in chunks(await self.api["status_text"]())]
        if c == "plan":
            p = self.api["plan"]()
            if not p:
                return [{"content": "There's no plan right now."}]
            return [self.plan_message(p, alert=False)]
        if c == "digest":
            d = await self.api["digest"]()
            return [{"content": x} for x in chunks(d["text"])]
        if c == "stats":
            return [{"content": x} for x in chunks(await self.api["stats_text"]())]
        if c in ("recordings", "recording"):
            r = self.api["recordings"]()
            if not r:
                return [{"content": "No playtest recordings yet (they need Windows + Studio while a tester works)."}]
            x = r[0]
            return [{"content": f"🎬 {self.name(x['agent'])} · {x['frames']} frames · {x.get('task', '')[:150]}",
                     "file": self.api["record_file"](x["folder"], x["files"]["contact"])}]
        return [{"content": HELP}]

    def name(self, aid):
        a = self.api["agents"]().get(aid, {})
        return f"{a.get('emoji', '')} {a.get('name', aid)}".strip()

    # ---------- messages with buttons
    def plan_message(self, p, alert=True):
        tasks = p.get("tasks", [])
        phases = {}
        for t in tasks:
            phases.setdefault(t.get("phase", 1), []).append(t)
        lines = [f"**{'🧭 A plan needs your OK' if alert and p.get('status') == 'pending' else '🧭 Plan'}** ({p.get('status', '?')})",
                 p.get("summary", "")[:600], ""]
        for ph in sorted(phases):
            lines.append(f"__Phase {ph}__")
            lines += [f"• {self.name(t['agent'])}: {t['task'][:110]}" + (f" _(✔︎ {len(t['done_when'])} checks)_" if t.get("done_when") else "")
                      for t in phases[ph][:8]]
            if len(phases[ph]) > 8:
                lines.append(f"• …and {len(phases[ph]) - 8} more")
        msg = {"content": "\n".join(lines)[:LIMIT]}
        if p.get("status") == "pending":
            msg["buttons"] = [("✅ Approve", f"rav:plan:approve:{p['id']}", "success"),
                              ("✏️ Send back", f"rav:plan:back:{p['id']}", "secondary")]
        return msg

    def question_message(self, q):
        b = [(o[:78], f"rav:q:{q['id']}:{i}", "primary") for i, o in enumerate(q.get("options", [])[:4])]
        b.append(("Something else…", f"rav:q:{q['id']}:other", "secondary"))
        why = f"\n_{q['why'][:300]}_" if q.get("why") else ""
        return {"content": f"❓ **{self.name(q['agent'])} asks:** {q['question'][:600]}{why}", "buttons": b}

    async def handle_click(self, cid, who, value=None):
        """returns (reply text, done) ; done=True means the buttons on that message should be disabled"""
        parts = cid.split(":")
        if cid.startswith("rav:plan:") and len(parts) == 4:
            _, _, act, pid = parts
            p = self.api["plan"]()
            if not p or p.get("id") != pid or p.get("status") != "pending":
                return "That plan isn't waiting for approval any more.", True
            if act == "approve":
                await self.api["approve_plan"](who)
                return f"✅ Approved by {who}. Building starts!", True
            if act == "back" and value:
                await self.api["send_back_plan"](value, who)
                return f"✏️ Sent back to the Planner: {value[:300]}", True
            return "", False
        if cid.startswith("rav:q:") and len(parts) == 4:
            _, _, qid, idx = parts
            q = self.api["question"](qid)
            if not q or q.get("status") != "open":
                return "That question was already answered.", True
            if idx == "other":
                if not value:
                    return "", False
                choice = value
            else:
                try:
                    choice = q["options"][int(idx)]
                except (ValueError, IndexError):
                    return "That option doesn't exist any more.", True
            await self.api["answer"](q, choice, who)
            return f"💬 Answered: {choice[:300]}", True
        if cid.startswith("rav:rate:") and len(parts) == 4 and "rate_run" in self.api:
            _, _, act, run = parts
            return await self.api["rate_run"](run, 1 if act == "up" else -1, value or "", who), True
        return "I don't know that button.", True

    # ---------- events from the village -> alerts
    def push(self, msg):
        self.out.put_nowait(msg)

    def on_event(self, ev):
        t = ev.get("type")
        if t == "plan" and "plan" in self.alerts | {"done"}:
            p = ev.get("plan") or {}
            key = (p.get("id"), p.get("status"))
            if key in self.seen_plans:
                return
            self.seen_plans.add(key)
            if p.get("status") == "pending" and "plan" in self.alerts:
                self.push(self.plan_message(p))
            elif p.get("status") == "done" and "done" in self.alerts:
                self.push({"content": f"🎉 **The plan finished.** {p.get('summary', '')[:300]}\nThe Director is writing a summary; say `status` anytime."})
            elif p.get("status") == "blocked" and "failed" in self.alerts:
                self.push({"content": "⛔ **The plan paused**: some tasks didn't pass their checks. Open the Plan panel to retry or fix."})
        elif t == "question" and "question" in self.alerts:
            for q in self.api["open_questions"]():
                if q["id"] not in self.seen_questions:
                    self.seen_questions.add(q["id"])
                    self.push(self.question_message(q))
        elif t == "studio_gate" and "studio" in self.alerts:
            g = ev.get("gate") or {}
            if g.get("waiting") and not g.get("ok") and time.time() - self.last_studio > 3600:
                self.last_studio = time.time()
                self.push({"content": f"🧱 Helpers are waiting for **Roblox Studio** to be open on your PC. {g.get('reason', '')[:200]}"})
        elif t == "recording" and "recording" in self.alerts:
            self.push({"content": f"🎬 {self.name(ev.get('agent'))} recorded a playtest ({ev.get('frames')} frames).",
                       "file": self.api["record_file"](ev["contact"].split("/")[-2], ev["contact"].split("/")[-1])})
        elif t == "note" and "review" in self.alerts and str(ev.get("text", "")).startswith("🔁 Self-improvement review"):
            self.push({"content": ev["text"][:LIMIT]})

    def on_run(self, rec, last_text):
        """a job finished: deliver replies we owe, batch failures"""
        aid = rec.get("agent")
        for i, (a, key, at) in enumerate(self.pending):
            task = rec.get("task", "")
            if a == aid and task and (key.endswith(task[-150:]) or task.endswith(key[-150:])):
                self.pending.pop(i)
                head = f"{self.name(aid)}{' ⚠️ (job failed)' if rec.get('status') != 'ok' else ''}:\n"
                parts = chunks(head + (last_text or "(no reply)"))
                for n, c in enumerate(parts):
                    msg = {"content": c}
                    if n == len(parts) - 1 and rec.get("id") and "rate_run" in self.api:
                        msg["buttons"] = [("👍", f"rav:rate:up:{rec['id']}", "secondary"), ("👎", f"rav:rate:down:{rec['id']}", "secondary")]
                    self.push(msg)
                return
        if rec.get("status") in ("failed", "error") and rec.get("task_id") and "failed" in self.alerts:
            self.fail_batch.append(f"• {self.name(aid)}: {(rec.get('error') or rec.get('task', ''))[:160]}")
            if time.time() - self.last_fail > 600:
                self.last_fail = time.time()
                self.push({"content": "⚠️ **Tasks failed:**\n" + "\n".join(self.fail_batch[-6:])})
                self.fail_batch = []
        self.pending = [p for p in self.pending if time.time() - p[2] < 6 * 3600]   # don't keep stale promises

    def on_digest(self, d):
        if "digest" in self.alerts:
            for c in chunks(d["text"]):
                self.push({"content": c})


def make_view(discord, msg):
    """buttons for a message (custom ids carry the action, so they still work after the app restarts)"""
    if not msg.get("buttons"):
        return None
    v = discord.ui.View(timeout=None)
    styles = {"success": discord.ButtonStyle.success, "primary": discord.ButtonStyle.primary,
              "secondary": discord.ButtonStyle.secondary, "danger": discord.ButtonStyle.danger}
    for label, cid, style in msg["buttons"]:
        v.add_item(discord.ui.Button(label=label, custom_id=cid, style=styles.get(style, discord.ButtonStyle.secondary)))
    return v


async def run_discord(brain, token, channel_id=0, log=print):
    """the discord.py side. Reconnects on its own; never raises into the app."""
    try:
        import discord
        from discord import app_commands
    except ImportError:
        log("Discord bot: discord.py isn't installed (pip install -r requirements.txt)")
        return
    intents = discord.Intents.default()          # DMs to the bot include message text without extra intents
    client = discord.Client(intents=intents)
    tree = app_commands.CommandTree(client)
    state = {"target": None}

    def who(user):
        return f"{getattr(user, 'display_name', None) or user.name} (Discord)"

    def view_for(msg):
        return make_view(discord, msg)

    async def send_to(dest, msg):
        kw = {"content": msg.get("content") or None}
        if msg.get("file"):
            try:
                kw["file"] = discord.File(str(msg["file"]))
            except (OSError, ValueError):
                pass
        v = view_for(msg)
        if v:
            kw["view"] = v
        await dest.send(**kw)

    async def sender():
        while True:
            msg = await brain.out.get()
            for attempt in range(3):
                try:
                    if state["target"] is None:
                        raise RuntimeError("no target yet")
                    await send_to(state["target"], msg)
                    break
                except Exception as e:
                    log(f"Discord send failed ({e}); retrying")
                    await asyncio.sleep(5 * (attempt + 1))

    class TextModal(discord.ui.Modal):
        def __init__(self, title, cid, label, required=True):
            super().__init__(title=title[:45], custom_id=cid, timeout=600)
            self.cid = cid
            self.text = discord.ui.TextInput(label=label[:45], style=discord.TextStyle.paragraph, max_length=1000, required=required)
            self.add_item(self.text)

        async def on_submit(self, interaction):
            if not brain.allowed(interaction.user.id):
                return await interaction.response.send_message("Not for you, sorry.", ephemeral=True)
            reply, _ = await brain.handle_click(self.cid, who(interaction.user), value=str(self.text.value))
            await interaction.response.send_message(reply or "OK")

    @client.event
    async def on_ready():
        try:
            if channel_id:
                state["target"] = client.get_channel(int(channel_id)) or await client.fetch_channel(int(channel_id))
            elif brain.owner:
                state["target"] = await (await client.fetch_user(brain.owner)).create_dm()
            await tree.sync()
        except Exception as e:
            log(f"Discord bot: couldn't open the alert channel/DM ({e})")
        log(f"Discord bot online as {client.user}")

    @client.event
    async def on_message(message):
        if message.author.bot:
            return
        is_dm = isinstance(message.channel, discord.DMChannel)
        mentioned = client.user in getattr(message, "mentions", [])
        if not (is_dm or mentioned):
            return
        if not brain.allowed(message.author.id):
            r = brain.stranger_reply(message.author.id, is_dm)
            if r:
                await message.channel.send(r)
            return
        text = re.sub(rf"<@!?{client.user.id}>", "", message.content).strip()
        for msg in await brain.handle_text(text, who(message.author)):
            await send_to(message.channel, msg)

    @client.event
    async def on_interaction(interaction):
        if interaction.type != discord.InteractionType.component:
            return
        cid = (interaction.data or {}).get("custom_id", "")
        if not cid.startswith("rav:"):
            return
        if not brain.allowed(interaction.user.id):
            return await interaction.response.send_message("Only the village owner can use these buttons.", ephemeral=True)
        if cid.startswith("rav:plan:back:"):
            return await interaction.response.send_modal(TextModal("What should change?", cid, "Changes for the Planner"))
        if cid.endswith(":other"):
            return await interaction.response.send_modal(TextModal("Your answer", cid, "Answer"))
        if cid.startswith("rav:rate:down:"):
            return await interaction.response.send_modal(TextModal("What was wrong?", cid, "What was wrong (optional)", required=False))
        reply, done = await brain.handle_click(cid, who(interaction.user))
        if done and interaction.message is not None:
            try:
                await interaction.response.edit_message(view=None)
                await interaction.followup.send(reply)
                return
            except Exception:
                pass
        await interaction.response.send_message(reply or "OK")

    for name, desc in [("status", "What's going on in the village"), ("plan", "The current plan"),
                       ("digest", "This week's digest"), ("stats", "Real player numbers")]:
        async def cmd(interaction, _n=name):
            if not brain.allowed(interaction.user.id):
                return await interaction.response.send_message("I only work for my owner.", ephemeral=True)
            await interaction.response.defer()
            for msg in await brain.command(_n):
                kw = {"content": msg.get("content") or "…"}
                v = view_for(msg)
                if v:
                    kw["view"] = v
                await interaction.followup.send(**kw)
        tree.command(name=name, description=desc)(cmd)

    @tree.command(name="ask", description="Talk to a helper (or the Director)")
    async def ask_cmd(interaction, message: str, helper: str = "director"):
        if not brain.allowed(interaction.user.id):
            return await interaction.response.send_message("I only work for my owner.", ephemeral=True)
        aid = brain.find_agent(helper) or "director"
        msgs = await brain.handle_text(f"{aid}: {message}", who(interaction.user))
        await interaction.response.send_message(msgs[0]["content"])

    asyncio.get_running_loop().create_task(sender())
    while True:
        try:
            await client.start(token)
        except discord.LoginFailure:
            log("Discord bot: the token in config.json was rejected. Reset it in the Developer Portal and paste the new one.")
            return
        except Exception as e:
            log(f"Discord bot disconnected ({e}); reconnecting in 30 s")
            await asyncio.sleep(30)
