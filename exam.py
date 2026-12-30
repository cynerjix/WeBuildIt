"""The agent exam: the same small tasks every time, graded automatically, so you can see whether the helpers got
better or worse after rules, prompts or models changed.

Grading is code, not opinion: a task passes when its builder finished, the Studio quality check didn't block it and
the Bug Tester confirmed every done-when check. Fewer fix rounds = more points. A task the tester couldn't verify
(Studio closed) is "ungraded" and left out of the score instead of counting as a pass or a fail.
Results live in knowledge/exams/ (the updater never touches knowledge/).
"""
import hashlib
import json
import time
from pathlib import Path

POINTS_FIRST_TRY = 100
POINTS_PER_FIX_ROUND = 20   # each fix round costs 20 points (2 rounds -> 60)
FAILED_MAX = 40             # a failed task can still earn up to 40 for done-when checks it met


class ExamError(Exception):
    pass


def load_tasks(path, agents=None):
    """the shipped exam (evals/exam.json), checked so a typo can't silently drop a task"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    tasks, seen = [], set()
    for t in data.get("tasks", []):
        missing = [k for k in ("id", "agent", "title", "task", "done_when") if not t.get(k)]
        if missing:
            raise ExamError(f"exam task {t.get('id', '?')} is missing {', '.join(missing)}")
        if t["id"] in seen:
            raise ExamError(f"exam task id {t['id']} is used twice")
        if agents is not None and t["agent"] not in agents:
            raise ExamError(f"exam task {t['id']} uses an unknown helper '{t['agent']}'")
        seen.add(t["id"])
        tasks.append({**t, "done_when": [str(c) for c in t["done_when"]][:4], "quick": bool(t.get("quick"))})
    return tasks


def pick(tasks, which="quick"):
    return [t for t in tasks if t["quick"]] if which == "quick" else list(tasks)


def score(report):
    """one task's grade from run_checked_task's report. Returns (status, points or None)."""
    outcome = report.get("outcome")
    if outcome == "passed":
        return "passed", max(POINTS_FIRST_TRY - POINTS_PER_FIX_ROUND * report.get("rounds", 0), 0)
    if outcome in ("unverified", "stopped"):
        return outcome, None
    acc = report.get("accept") or {}
    part = round(FAILED_MAX * acc["passed"] / acc["total"]) if acc.get("verified") and acc.get("total") else 0
    return "failed", part


def summarize(results):
    graded = [r for r in results if r.get("points") is not None]
    return {"tasks": len(results), "graded": len(graded), "passed": sum(r["status"] == "passed" for r in results),
            "first_try": sum(r["status"] == "passed" and not r.get("rounds") for r in results),
            "score": round(sum(r["points"] for r in graded) / len(graded), 1) if graded else None,
            "cost": round(sum(r.get("cost", 0) for r in results), 4), "minutes": round(sum(r.get("secs", 0) for r in results) / 60, 1),
            "fix_rounds": sum(r.get("rounds", 0) for r in results)}


def compare(cur, prev):
    """what changed since the last exam of the same kind: overall and per task"""
    if not prev:
        return None
    a, b = cur["summary"], prev["summary"]
    per = []
    old = {r["id"]: r for r in prev.get("results", [])}
    for r in cur.get("results", []):
        p = old.get(r["id"])
        if p and p.get("points") is not None and r.get("points") is not None and p["points"] != r["points"]:
            per.append({"id": r["id"], "title": r["title"], "before": p["points"], "after": r["points"]})
    delta = None if a["score"] is None or b["score"] is None else round(a["score"] - b["score"], 1)
    return {"previous": prev["id"], "score_change": delta, "passed_change": a["passed"] - b["passed"],
            "cost_change": round(a["cost"] - b["cost"], 4), "tasks": per,
            "verdict": "better" if delta and delta >= 3 else "worse" if delta and delta <= -3 else "about the same",
            "changed_setup": [k for k in cur.get("setup", {}) if cur["setup"].get(k) != prev.get("setup", {}).get(k)]}


def setup_fingerprint(config, rules, prompts):
    """what the helpers were running with, so a score change can be tied to what changed"""
    def h(x):
        return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:10]
    return {"models": h({k: config.get(k) for k in ("model", "agent_models", "job_models", "codex_model", "engine")}),
            "learned_rules": h(sorted(r.get("summary", "") for r in rules)), "rules_count": len(rules),
            "prompts": h(prompts), "fix_rounds": int(config.get("fix_rounds", 2))}


class Store:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def save(self, run):
        tmp = self.folder / (run["id"] + ".tmp")
        tmp.write_text(json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.folder / (run["id"] + ".json"))

    def all(self):
        out = []
        for f in sorted(self.folder.glob("exam-*.json")):
            try:
                out.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return out

    def last(self, which, before=None):
        """the latest finished exam of this kind (quick/full), optionally before another one"""
        runs = [r for r in self.all() if r.get("which") == which and r.get("status") == "finished"
                and (before is None or r["started"] < before)]
        return runs[-1] if runs else None


def new_run(which, tasks, setup, who):
    t = time.time()
    return {"id": time.strftime("exam-%Y%m%d-%H%M%S", time.localtime(t)), "which": which, "started": t, "by": who,
            "status": "running", "setup": setup, "task_ids": [x["id"] for x in tasks], "results": [], "summary": summarize([])}
