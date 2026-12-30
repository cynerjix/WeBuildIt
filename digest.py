"""Weekly digest: one message with what got done, what it cost, what the team learned, how the game is doing,
and what is waiting on you. Built from data by code: no AI call, so it costs nothing.
"""
import time


def _pct(a, b):
    if a is None or not b:
        return ""
    ch = round((a - b) / b * 100)
    return f" ({'▲' if ch >= 0 else '▼'} {abs(ch)}% vs the week before)"


def totals(metrics):
    t = {"jobs": 0, "failed": 0, "corrected": 0, "cost": 0.0, "tokens": 0}
    for a in (metrics or {}).values():
        for k in t:
            t[k] += a.get(k, 0) or 0
    return t


def build(d, names=None, now=None):
    """d: {since, until, done:[{title, owner}], metrics, previous, reviews:[{added,fixed,retired}], rules_in_force,
    library_new, game:{name, summary}, waiting:[text], recordings, spend_cap}. Returns {title, sections, text}."""
    names = names or {}
    now = now or time.time()
    nm = lambda a: names.get(a, a)
    t, p = totals(d.get("metrics")), totals(d.get("previous"))
    days = max(1, round((d["until"] - d["since"]) / 86400))
    sec = []
    done = d.get("done") or []
    by = {}
    for it in done:
        by.setdefault(it.get("owner", "?"), []).append(it.get("title", ""))
    built = [f"• **{nm(o)}**: " + "; ".join(x[:70] for x in titles[:3]) + (f" (+{len(titles) - 3} more)" if len(titles) > 3 else "")
             for o, titles in sorted(by.items(), key=lambda kv: -len(kv[1]))[:8]]
    sec.append(("✅ Done", [f"{len(done)} task{'' if len(done) == 1 else 's'} finished in the last {days} days."] + built if done else ["No tasks finished this week."]))
    work = [f"{t['jobs']} helper jobs{_pct(t['jobs'], p['jobs'])}; {t['failed']} failed ({round(t['failed'] / t['jobs'] * 100) if t['jobs'] else 0}%)"
            f"{_pct(t['failed'] / t['jobs'] if t['jobs'] else None, p['failed'] / p['jobs'] if p['jobs'] else None)}; "
            f"you corrected them {t['corrected']} times."]
    if t["cost"]:
        work.append(f"Spent ${t['cost']:.2f} on Claude{_pct(t['cost'], p['cost'])}.")
    if t["tokens"]:
        work.append(f"{t['tokens']:,} tokens used, about {round(t['tokens'] / max(1, t['jobs'])):,} per job"
                    f"{_pct(t['tokens'] / max(1, t['jobs']), p['tokens'] / max(1, p['jobs']) if p['jobs'] else None)}.")
    busiest = sorted((d.get("metrics") or {}).items(), key=lambda kv: -kv[1].get("jobs", 0))[:3]
    if busiest:
        work.append("Busiest: " + ", ".join(f"{nm(a)} ({m['jobs']})" for a, m in busiest) + ".")
    sec.append(("🛠️ Work and cost", work))
    rv = d.get("reviews") or []
    learn = [f"{sum(r.get('added', 0) for r in rv)} new rules, {sum(r.get('fixed', 0) for r in rv)} fixed, "
             f"{sum(r.get('retired', 0) for r in rv)} retired; {d.get('rules_in_force', 0)} rules in force."] if rv else \
        [f"No self-improvement review this week; {d.get('rules_in_force', 0)} rules in force."]
    if d.get("library_new"):
        learn.append(f"The Library gained {d['library_new']} pages.")
    if d.get("recordings"):
        learn.append(f"{d['recordings']} playtests recorded.")
    sec.append(("🧠 Learned", learn))
    g = d.get("game") or {}
    s = g.get("summary")
    if s and s.get("latest"):
        lines = []
        if s.get("visits_week") is not None:
            lines.append(f"+{s['visits_week']:,} visits this week; {s['latest'].get('playing', '?')} playing at the last check.")
        for m in (s.get("metrics") or {}).values():
            if m.get("this_week") is not None:
                lines.append(f"{m['label']}: {round(m['this_week'], 1)}{m['unit']}"
                             + (f" ({'▲' if m['change_pct'] >= 0 else '▼'} {abs(m['change_pct'])}%)" if m.get("change_pct") is not None else ""))
        sec.append((f"📈 {g.get('name') or 'Your game'} (real players)", lines[:6] or ["No new numbers yet."]))
    elif g.get("linked") is False:
        sec.append(("📈 Player stats", ["Not linked yet: 📚 → More → 📈 Player stats → paste your game's link."]))
    wait = d.get("waiting") or []
    sec.append(("⏳ Waiting on you", wait[:8] if wait else ["Nothing. 🎉"]))
    title = f"📰 Weekly digest · {time.strftime('%b %d', time.localtime(d['since']))}–{time.strftime('%b %d', time.localtime(d['until']))}"
    text = title + "\n\n" + "\n\n".join(f"**{h}**\n" + "\n".join(lines) for h, lines in sec)
    return {"title": title, "sections": sec, "text": text, "at": now}
