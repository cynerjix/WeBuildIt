"""Self-improvement loop: every job is logged, a weekly review finds failures, wasted tokens and the user's
corrections, and turns them into short rules (with the why) that every helper gets at the start of its next job.

Deterministic on purpose: logging, finding issues, grouping them, checking whether old rules worked, writing the
rules files and measuring the before/after are all plain Python. The only AI step is one Librarian job that writes
or fixes rules, and it only runs when this module found something.
"""
import json
import re
import statistics
import time
from datetime import date, timedelta
from pathlib import Path

CORRECTION_RE = re.compile(
    r"\b(nope|wrong|not what i|that'?s not|didn'?t work|doesn'?t work|isn'?t working|not working|still (broken|wrong|not|doesn)|"
    r"broke|broken|undo|revert|why did you|i said|i told you|stop doing|you forgot|forgot to|"
    r"try again|redo|not right|incorrect)\b", re.I)
MIN_CORRECTIONS = 2          # one "that's wrong" can be a change of mind; the same correction twice is a lesson
WINDOW_S = 3 * 3600          # a user message this soon after a helper's job may be a correction of that job
WASTE_X = 3.0                # a successful job costing 3x the helper's median is flagged as waste
REPEAT_CALLS = 3             # the same tool call with the same input 3+ times in one job = going in circles
RULE_BUDGET = 900            # characters of learned rules added to one job (~225 tokens)
MAX_RULES_PER_AGENT = 12


def now():
    return time.time()


def signature(text):
    """stable short key for 'the same mistake': lowercase words, numbers/ids/paths removed"""
    t = (text or "").lower()
    t = re.sub(r"[a-z]:\\[^\s]+|/[\w./-]+|\b\w*\d\w*\b", " ", t)   # paths and any word with a digit (ids, counts)
    words = [w for w in re.findall(r"[a-z]{3,}", t) if w not in {"the", "and", "for", "with", "this", "that", "was", "from"}]
    return " ".join(words[:8])


def activity(runs, days=14, today=None):
    """numbers for the 2D overview, straight from the run log: today, yesterday, and jobs per helper per day"""
    today = today or date.today()
    names = [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    blank = lambda: {"jobs": 0, "failed": 0, "cost": 0.0, "tokens": 0, "split": {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}}
    totals, heat = {}, {}
    for r in runs:
        if not r.get("started") or not r.get("ended"):   # notes like "critic said FIX" aren't jobs
            continue
        d = date.fromtimestamp(r["ended"]).isoformat()
        if d not in names:
            continue
        t = totals.setdefault(d, blank())
        ok = r.get("status") == "ok"
        t["jobs"] += ok
        t["failed"] += not ok
        t["cost"] += r.get("cost", 0) or 0
        t["tokens"] += r.get("tokens", 0) or 0
        for k, n in (r.get("token_split") or {}).items():
            if k in t["split"]:
                t["split"][k] += n or 0
        heat.setdefault(r.get("agent", "?"), [0] * days)[names.index(d)] += 1
    return {"days": names, "today": totals.get(names[-1], blank()), "yesterday": totals.get(names[-2], blank()) if days > 1 else blank(), "heat": heat}


class RunLog:
    """append-only JSON lines, one file per month, in knowledge/runs/ (the updater never touches knowledge/)"""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.state_path = self.folder / "review.json"

    def append(self, rec):
        rec = {k: v for k, v in rec.items() if v not in (None, "", [], {})}
        f = self.folder / time.strftime("runs-%Y-%m.jsonl", time.localtime(rec.get("ended", now())))
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False)[:20000] + "\n")

    def read(self, since=0, until=None):
        until = until or now() + 86400
        out = []
        for f in sorted(self.folder.glob("runs-*.jsonl")):
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue   # a half-written line from a crash is skipped, never fatal
                if since <= r.get("ended", 0) < until:
                    out.append(r)
        return out

    def last_for(self, agent, before):
        for r in reversed(self.read(before - WINDOW_S, before)):
            if r.get("agent") == agent:
                return r
        return None

    def state(self):
        try:
            return json.loads(self.state_path.read_text())
        except (OSError, json.JSONDecodeError):
            return {"last_review": 0, "reports": []}

    def save_state(self, st):
        st["reports"] = st.get("reports", [])[-26:]
        self.state_path.write_text(json.dumps(st, indent=1))


class Ratings:
    """👍/👎 the user gave finished jobs, plus the full answer of recent jobs (so a 👍 can become a good example).
    knowledge/runs/ratings.json and results.json; small, rewritten in place."""

    KEEP_RESULTS = 300

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.rpath, self.xpath = self.folder / "ratings.json", self.folder / "results.json"

    @staticmethod
    def _load(p):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _save(self, p, d):
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)

    def keep_result(self, rec, text):
        d = self._load(self.xpath)
        d[rec["id"]] = {"agent": rec.get("agent"), "task": (rec.get("task") or "")[:400], "status": rec.get("status"),
                        "text": (text or "")[-4000:], "cost": rec.get("cost", 0), "tools": rec.get("tools", 0),
                        "game": rec.get("game", ""), "ended": rec.get("ended", now())}
        if len(d) > self.KEEP_RESULTS:
            for k in sorted(d, key=lambda k: d[k].get("ended", 0))[:len(d) - self.KEEP_RESULTS]:
                d.pop(k)
        self._save(self.xpath, d)

    def result(self, run_id):
        return self._load(self.xpath).get(run_id)

    def rate(self, run_id, value, note="", who=""):
        if value not in (1, -1):
            raise ValueError("rating must be 1 or -1")
        d = self._load(self.rpath)
        d[run_id] = {"v": value, "note": (note or "")[:500], "who": who[:60], "at": now()}
        self._save(self.rpath, d)
        return d[run_id]

    def all(self):
        return self._load(self.rpath)

    def apply(self, runs):
        """add 'rating'/'rating_note' to the run records the user rated (the run log itself is append-only)"""
        r = self.all()
        for x in runs:
            if x.get("id") in r:
                x["rating"], x["rating_note"] = r[x["id"]]["v"], r[x["id"]].get("note", "")
        return runs


def is_correction(text):
    return bool(CORRECTION_RE.search(text or ""))


def find_issues(runs):
    """everything worth learning from, found by code. Each issue: kind, agent, run, sig, evidence (short)."""
    issues = []
    by_agent = {}
    for r in runs:
        by_agent.setdefault(r.get("agent"), []).append(r)
    for agent, rs in by_agent.items():
        ok_costs = [r["cost"] for r in rs if r.get("status") == "ok" and r.get("cost")]
        ok_tok = [r["tokens"] for r in rs if r.get("status") == "ok" and r.get("tokens")]
        med_c = statistics.median(ok_costs) if len(ok_costs) >= 4 else None
        med_t = statistics.median(ok_tok) if len(ok_tok) >= 4 else None
        for r in rs:
            base = {"agent": agent, "run": r.get("id"), "task": (r.get("task") or "")[:160], "ended": r.get("ended", 0)}
            if r.get("status") in ("failed", "error"):
                why = r.get("error") or r.get("result") or "failed"
                issues.append({**base, "kind": "failure", "sig": "fail " + signature(why), "evidence": why[:240]})
            for e in r.get("tool_errors", [])[:3]:
                issues.append({**base, "kind": "tool_error", "sig": "tool " + signature(e), "evidence": e[:200]})
            if r.get("repeats"):
                top = max(r["repeats"], key=lambda x: x[1])
                issues.append({**base, "kind": "circles", "sig": "repeat " + signature(top[0]),
                               "evidence": f"called {top[0][:120]} {top[1]} times with the same input"})
            if r.get("rating") == -1:
                why = r.get("rating_note") or "the user rated this job 👎 (no reason given)"
                issues.append({**base, "kind": "rated_down", "sig": "bad " + signature(r.get("rating_note") or r.get("task")),
                               "evidence": "rated 👎: " + why[:220]})
            if r.get("correction"):
                issues.append({**base, "kind": "correction", "sig": "fix " + signature(r["correction"]),
                               "evidence": "the user then said: " + r["correction"][:220]})
            waste = (med_c and r.get("cost", 0) > WASTE_X * med_c and r.get("cost", 0) > 0.05) or \
                    (med_t and r.get("tokens", 0) > WASTE_X * med_t and r.get("tokens", 0) > 20000)
            if waste and r.get("status") == "ok":
                issues.append({**base, "kind": "waste", "sig": "waste " + signature(r.get("task")),
                               "evidence": f"cost ${r.get('cost', 0):.2f} / {r.get('tokens', 0)} tokens vs usual "
                                           f"${(med_c or 0):.2f} / {int(med_t or 0)}; {r.get('tools', 0)} tool calls"})
            q = r.get("quality") if isinstance(r.get("quality"), dict) else {}
            for rule, n in sorted((q.get("rules") or {}).items()):   # one issue per Studio-check rule, so they group
                issues.append({**base, "kind": "quality", "sig": f"quality {rule}",
                               "evidence": f"the automatic Studio check found {n}x {rule} after this job"})
            for n in r.get("notes", [])[:3]:   # e.g. critic FIX verdicts, logic-gate blocks, plan rejections
                issues.append({**base, "kind": "review", "sig": "note " + signature(n), "evidence": n[:220]})
    return issues


def group(issues, limit=40):
    """same agent + same signature = one lesson, most frequent first"""
    g = {}
    for i in issues:
        k = (i["agent"], i["sig"])
        if k not in g:
            g[k] = {**i, "count": 0, "runs": []}
        g[k]["count"] += 1
        g[k]["runs"].append(i["run"])
    keep = [x for x in g.values() if x["kind"] != "correction" or x["count"] >= MIN_CORRECTIONS]
    return sorted(keep, key=lambda x: (-x["count"], x["agent"]))[:limit]


def rule_checks(rules, issues):
    """a rule 'didn't work' if its own mistake happened again after the rule existed, or a helper reported it wrong"""
    bad = []
    for r in rules:
        f = r.get("fields") or {}
        made = r.get("created", 0)
        sig = f.get("signature", "")
        again = [i for i in issues if sig and i["sig"] == sig and i["agent"] in (f.get("agent"), "team", r.get("scope_agent"))
                 and i.get("ended", 0) > made]
        flagged = [u for u in r.get("usage", []) if u.get("kind") == "failed"]
        if again or flagged:
            bad.append({"id": r["id"], "rule": r["summary"], "agent": f.get("agent") or r.get("scope_agent") or "team",
                        "repeats": len(again), "flags": [u.get("note", "")[:160] for u in flagged][:3]})
    return bad


def measure(runs):
    """per helper: jobs, failure rate, corrections, cost and tokens. Measured from the run log, not estimated."""
    out = {}
    for r in runs:
        a = out.setdefault(r.get("agent"), {"jobs": 0, "failed": 0, "corrected": 0, "cost": 0.0, "tokens": 0, "up": 0, "down": 0})
        a["jobs"] += 1
        a["up"] += r.get("rating") == 1
        a["down"] += r.get("rating") == -1
        a["failed"] += r.get("status") in ("failed", "error")
        a["corrected"] += bool(r.get("correction"))
        a["cost"] += r.get("cost", 0) or 0
        a["tokens"] += r.get("tokens", 0) or 0
    for a in out.values():
        a["fail_rate"] = round(a["failed"] / a["jobs"], 3) if a["jobs"] else 0
        a["avg_cost"] = round(a["cost"] / a["jobs"], 4) if a["jobs"] else 0
        a["avg_tokens"] = round(a["tokens"] / a["jobs"]) if a["jobs"] else 0
        a["cost"] = round(a["cost"], 4)
    return out


REVIEW_FORMAT = """End with ONE ```json block, exactly this shape:
{"rules": [{"agent": "<helper id or team>", "rule": "<one short imperative rule, max 200 chars>",
            "why": "<what went wrong and what it cost, max 200 chars>", "signature": "<copy the issue's sig>",
            "replaces": "<id of a rule this fixes, or empty>"}],
 "retire": ["<id of a rule that is wrong and should be removed>"]}"""


def review_prompt(groups, bad_rules, current_rules, period_days):
    lines = [f"- [{g['agent']}] {g['kind']} x{g['count']} sig=\"{g['sig']}\" runs={','.join(map(str, g['runs'][:4]))}\n"
             f"  task: {g['task'][:120]}\n  evidence: {g['evidence'][:220]}" for g in groups]
    bad = [f"- {b['id']} [{b['agent']}] \"{b['rule'][:160]}\": mistake repeated {b['repeats']}x"
           + (f"; reported wrong: {' / '.join(b['flags'])}" if b['flags'] else "") for b in bad_rules]
    cur = [f"- {r['id']} [{(r.get('fields') or {}).get('agent') or r.get('scope_agent') or 'team'}] {r['summary'][:160]}" for r in current_rules[:60]]
    return f"""[Self-improvement review of the last {period_days} days. Found by code from the run logs. Library work only:
don't edit the game, don't assign work.]
Turn real, repeated or costly mistakes into SHORT rules so the next run never repeats them and wastes fewer tokens.
- One rule per real lesson. Imperative, specific, checkable ("Run run_checks before saying DONE", not "be careful").
- Skip one-off noise (a single network blip, a user simply changing their mind). Merge issues that are the same lesson.
- "waste"/"circles" issues: write the shortcut that would have saved the tokens (where to look first, what to stop retrying).
- Rules that didn't work: rewrite them (set "replaces") or retire them. Don't duplicate a current rule.
- Use "team" only for lessons every helper needs. Max {MAX_RULES_PER_AGENT} rules per helper: replace weaker ones.
- Never put secrets, personal data or game-specific numbers in rules.

Issues found:
{chr(10).join(lines) or '(none)'}

Rules that did NOT work:
{chr(10).join(bad) or '(none)'}

Current rules:
{chr(10).join(cur) or '(none yet)'}

{REVIEW_FORMAT}"""


JSON_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)


def parse_review(text, agents):
    m = None
    for m in JSON_RE.finditer(text or ""):
        pass
    if not m:
        return None, "no JSON block found"
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        return None, f"JSON didn't parse: {e}"
    rules = []
    for r in data.get("rules", [])[:40] if isinstance(data, dict) else []:
        if not isinstance(r, dict) or not str(r.get("rule", "")).strip():
            continue
        ag = str(r.get("agent", "team")).strip().lower()
        if ag not in agents:
            ag = "team"
        rules.append({"agent": ag, "rule": str(r["rule"]).strip()[:220], "why": str(r.get("why", "")).strip()[:220],
                      "signature": str(r.get("signature", ""))[:120], "replaces": str(r.get("replaces", "") or "")[:20]})
    retire = [str(x)[:20] for x in (data.get("retire") or []) if x] if isinstance(data, dict) else []
    return {"rules": rules, "retire": retire[:20]}, ""


def hits(r):
    try:
        return int(float((r.get("fields") or {}).get("hits", 1)))
    except (TypeError, ValueError):
        return 1


def failures(r):
    return sum(1 for u in r.get("usage", []) or [] if u.get("kind") == "failed")


def pick_rules(rules, agent, budget=RULE_BUDGET):
    """the rules one helper gets at job start: its own first, then team ones; most-hit first; within budget"""
    mine = [r for r in rules if (r.get("fields") or {}).get("agent") == agent]
    team = [r for r in rules if (r.get("fields") or {}).get("agent") == "team"]
    out, used, ids = [], 0, []
    def order(x):   # rules a helper reported as wrong go last (the review fixes or retires them)
        return (failures(x), -hits(x))
    for r in sorted(mine, key=order) + sorted(team, key=order):
        line = f"- {r['summary']} ({r['id']})"
        if used + len(line) > budget:
            continue   # a long rule doesn't stop shorter ones from fitting
        out.append(line)
        ids.append(r["id"])
        used += len(line)
    return "\n".join(out), ids


def render_md(rules, agent_names):
    """vault/rules/*.md: human-readable copies of the rules (the Library is the source of truth)"""
    files = {}
    for r in rules:
        f = r.get("fields") or {}
        ag = f.get("agent") or "team"
        files.setdefault(ag, []).append(f"- **{r['summary']}**  \n  Why: {f.get('why', '')} · `{r['id']}` · learned "
                                         f"{time.strftime('%Y-%m-%d', time.localtime(r.get('created', 0)))}")
    out = {}
    for ag, lines in files.items():
        title = "Team rules (every helper)" if ag == "team" else f"Rules for {agent_names.get(ag, ag)}"
        out[f"{ag}.md"] = f"# {title}\n\nLearned automatically from past runs (weekly review). Edit or remove them in the " \
                          f"Knowledge library; this file is regenerated.\n\n" + "\n".join(lines) + "\n"
    return out
