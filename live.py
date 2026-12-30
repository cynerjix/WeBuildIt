"""The live connection to every open page: numbered messages, replay after a short break, and one slow laptop never holds up the others."""
import asyncio
import secrets
from collections import deque

KEEP = 600          # messages kept for people who were gone for a moment
FULL = 300          # waiting messages for one page before we stop and ask it to start fresh
# moments, not facts: never numbered and never replayed
FLEETING = {"presence", "pos", "usage", "team", "pong", "welcome", "resync", "setup_checks", "stats"}


class Log:
    """epoch = this run of the app. A page that comes back says how far it got and gets the rest, or a fresh start"""
    def __init__(self):
        self.epoch, self.seq, self.rows = secrets.token_hex(6), 0, deque(maxlen=KEEP)

    def add(self, ev):
        if ev.get("type") in FLEETING:
            return ev
        self.seq += 1
        ev = {**ev, "seq": self.seq}
        self.rows.append(ev)
        return ev

    def after(self, epoch, seq):
        """the messages this page missed, or None when it has to load everything again"""
        if epoch != self.epoch or not isinstance(seq, int) or seq > self.seq or seq < 0:
            return None
        if seq < self.seq and (not self.rows or self.rows[0]["seq"] > seq + 1):
            return None
        return [e for e in self.rows if e["seq"] > seq]


class Peer:
    """one open page. Messages go out in order from its own line"""
    def __init__(self, ws, on_dead=None):
        self.ws, self.on_dead = ws, on_dead
        self.line, self.pos, self.more, self.dead = deque(), {}, asyncio.Event(), False
        self.sending = False
        self.task = asyncio.create_task(self.run())

    def push(self, ev):
        if self.dead:
            return
        if ev.get("type") == "pos":       # only where someone is now matters, never the way there
            self.pos[ev["id"]] = ev
        elif ev.get("type") == "presence":
            self.line = deque(e for e in self.line if e.get("type") != "presence")
            self.line.append(ev)
        else:
            self.line.append(ev)
            if len(self.line) > FULL:     # hopelessly behind: throw the pile away, the page loads the current state instead
                self.line.clear()
                self.pos.clear()
                self.line.append({"type": "resync"})
        self.more.set()

    async def run(self):
        try:
            while True:
                await self.more.wait()
                self.more.clear()
                while self.line or self.pos:
                    ev = self.line.popleft() if self.line else self.pos.pop(next(iter(self.pos)))
                    self.sending = True
                    await asyncio.wait_for(self.ws.send_json(ev), 30)
                    self.sending = False
        except asyncio.CancelledError:
            raise
        except Exception:                 # gone, or stuck for 30 seconds
            self.dead = True
            if self.on_dead:
                self.on_dead(self.ws)

    async def drain(self, seconds=2):
        """let what was already sent arrive (before we close the connection ourselves)"""
        for _ in range(int(seconds / 0.02)):
            if self.dead or not (self.line or self.pos or self.sending):
                return
            await asyncio.sleep(0.02)

    def stop(self):
        self.dead = True
        self.task.cancel()
