"""Live game stats: what real players do in your published games. Read-only, never changes the game.

Two sources:
- public Roblox numbers (no key): total visits, players online now, favorites, likes/dislikes
- Open Cloud Analytics Query API (needs a key with ONLY universe-analytics / universe.analytics:read):
  daily active users, sessions, session length, D1/D7 retention, revenue, paying users, peak concurrents

Stored per game in knowledge/stats/<universe>.json (the updater never touches knowledge/).
"Markers" are when a plan finished, so you can see the numbers before and after each change.
"""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

UA = {"User-Agent": "RobloxAgentVillage/stats", "Accept": "application/json"}
ANALYTICS = "https://apis.roblox.com/analytics-query-api"
METRICS = {   # API name -> (label, unit)
    "DailyActiveUsers": ("Daily players", ""),
    "Visits": ("Sessions", ""),
    "AverageSessionLengthMinutes": ("Avg session", "min"),
    "AveragePlayTimeMinutesPerDAU": ("Playtime per player", "min"),
    "ForwardD1Retention": ("Day-1 retention", "%"),
    "ForwardD7Retention": ("Day-7 retention", "%"),
    "DailyRevenue": ("Revenue", "R$"),
    "PayingUsers": ("Paying players", ""),
    "PeakConcurrentPlayers": ("Peak players online", ""),
}


class StatsError(Exception):
    pass


def http_json(url, data=None, headers=None, timeout=20):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={**UA, **({"Content-Type": "application/json"} if body else {}), **(headers or {})},
                                 method="POST" if body else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode() or "{}")
        except Exception:
            detail = {}
        msg = (detail.get("error") or {}).get("message") if isinstance(detail.get("error"), dict) else detail.get("message")
        raise StatsError(f"Roblox said {e.code}: {msg or e.reason}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise StatsError(f"couldn't reach Roblox ({getattr(e, 'reason', e)})") from None


def parse_universe(text, resolve=True, get=http_json):
    """accepts a universe id, a place id, or a roblox.com/games/<placeId>/... link"""
    import re
    t = (text or "").strip()
    m = re.search(r"roblox\.com/(?:[a-z-]+/)?games/(\d+)", t)
    if m:
        place = m.group(1)
    elif re.fullmatch(r"u?\d{4,}", t):
        if t.startswith("u"):
            return int(t[1:])
        place = None
        num = int(t)
    else:
        raise StatsError("Paste the game's link (roblox.com/games/…) or its Universe ID from the Creator Dashboard.")
    if m:
        if not resolve:
            raise StatsError("need to look up the place")
        _, d = get(f"https://apis.roblox.com/universes/v1/places/{place}/universe")
        if not d.get("universeId"):
            raise StatsError("Roblox didn't return a universe for that place.")
        return int(d["universeId"])
    # a bare number could be either: try it as a place first, fall back to universe id
    if resolve:
        try:
            _, d = get(f"https://apis.roblox.com/universes/v1/places/{num}/universe")
            if d.get("universeId"):
                return int(d["universeId"])
        except StatsError:
            pass
    return num


def fetch_public(universe_id, get=http_json):
    _, g = get(f"https://games.roblox.com/v1/games?universeIds={universe_id}")
    rows = g.get("data") or []
    if not rows:
        raise StatsError("Roblox has no public game with that universe ID (is it published and public?).")
    x = rows[0]
    up = down = None
    try:
        _, v = get(f"https://games.roblox.com/v1/games/votes?universeIds={universe_id}")
        if v.get("data"):
            up, down = v["data"][0].get("upVotes"), v["data"][0].get("downVotes")
    except StatsError:
        pass
    return {"at": time.time(), "name": x.get("name", ""), "visits": x.get("visits"), "playing": x.get("playing"),
            "favorites": x.get("favoritedCount"), "up": up, "down": down, "updated": x.get("updated", "")}


def fetch_metric(universe_id, key, metric, days=35, get=http_json, sleep=time.sleep, max_polls=15):
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    status, d = get(f"{ANALYTICS}/v1/universes/{universe_id}/metrics",
                    {"metric": metric, "granularity": "OneDay", "startTime": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "endTime": end.strftime("%Y-%m-%dT%H:%M:%SZ")}, {"x-api-key": key})
    polls = 0
    while not d.get("done") and d.get("path") and polls < max_polls:
        sleep(min(2 + polls, 6))
        polls += 1
        status, d = get(f"{ANALYTICS}/{d['path']}", None, {"x-api-key": key})
    if not d.get("done"):
        raise StatsError(f"{metric}: Roblox was still working on it; will try again next time")
    if d.get("error"):
        raise StatsError(f"{metric}: {d['error'].get('message', d['error'])}")
    out = {}
    for series in (d.get("response") or {}).get("values", [])[:1]:
        for p in series.get("dataPoints", []):
            if p.get("value") is None or p.get("status") == "NotStatisticallySignificant":
                continue
            out[str(p.get("time", ""))[:10]] = p["value"]
    return out


class Store:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def path(self, uid):
        return self.folder / f"{int(uid)}.json"

    def load(self, uid):
        try:
            return json.loads(self.path(uid).read_text())
        except (OSError, json.JSONDecodeError):
            return {"universe_id": int(uid), "public": [], "analytics": {}, "markers": [], "errors": []}

    def save(self, uid, d):
        d["public"] = d.get("public", [])[-400:]
        d["markers"] = d.get("markers", [])[-100:]
        d["errors"] = d.get("errors", [])[-10:]
        tmp = self.path(uid).with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        tmp.replace(self.path(uid))

    def add_marker(self, uid, text, at=None):
        d = self.load(uid)
        d.setdefault("markers", []).append({"at": at or time.time(), "text": text[:200]})
        self.save(uid, d)

    def refresh(self, uid, key="", get=http_json, sleep=time.sleep, metrics=METRICS):
        """one public snapshot (at most every 6 h) + the analytics metrics if a key is set. Returns (data, problems)."""
        d = self.load(uid)
        problems = []
        last = (d.get("public") or [{}])[-1].get("at", 0)
        if time.time() - last > 6 * 3600:
            try:
                d.setdefault("public", []).append(fetch_public(uid, get))
            except StatsError as e:
                problems.append(f"public numbers: {e}")
        if key:
            for m in metrics:
                try:
                    d.setdefault("analytics", {}).setdefault(m, {}).update(fetch_metric(uid, key, m, get=get, sleep=sleep))
                except StatsError as e:
                    problems.append(str(e))
                    if "401" in str(e) or "403" in str(e):
                        break   # the key is wrong or lacks the permission: no point asking 8 times
        d["checked"] = time.time()
        if problems:
            d.setdefault("errors", []).append({"at": time.time(), "problems": problems[:5]})
        self.save(uid, d)
        return d, problems


def _avg(series, start, end):
    vals = [v for k, v in series.items() if start <= k < end]
    return sum(vals) / len(vals) if vals else None


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def visits_per_day(public):
    """turn total-visit snapshots into visits gained per day"""
    out, prev = {}, None
    for s in sorted(public, key=lambda x: x["at"]):
        if prev and s.get("visits") is not None and prev.get("visits") is not None and s["at"] > prev["at"]:
            out[day(s["at"])] = round((s["visits"] - prev["visits"]) / ((s["at"] - prev["at"]) / 86400))
        prev = s
    return out


def summary(d, now=None):
    """what the panel, the digest and Discord show. Pure arithmetic on stored numbers."""
    now = now or time.time()
    pub = d.get("public") or []
    latest = pub[-1] if pub else {}
    week_ago = next((s for s in reversed(pub) if s["at"] <= now - 6.5 * 86400), None)
    t0, t7, t14 = day(now), day(now - 7 * 86400), day(now - 14 * 86400)
    out = {"name": latest.get("name", ""), "latest": latest, "checked": d.get("checked", 0), "has_analytics": bool(d.get("analytics")),
           "visits_week": (latest.get("visits") - week_ago["visits"]) if week_ago and latest.get("visits") is not None and week_ago.get("visits") is not None else None,
           "like_ratio": round(latest["up"] / (latest["up"] + latest["down"]) * 100, 1) if latest.get("up") is not None and (latest["up"] + (latest.get("down") or 0)) else None,
           "metrics": {}, "markers": []}
    for m, series in (d.get("analytics") or {}).items():
        label, unit = METRICS.get(m, (m, ""))
        this, last = _avg(series, t7, t0), _avg(series, t14, t7)
        out["metrics"][m] = {"label": label, "unit": unit, "this_week": this, "last_week": last,
                             "change_pct": round((this - last) / last * 100, 1) if this is not None and last else None,
                             "series": [[k, series[k]] for k in sorted(series)][-35:]}
    base = (d.get("analytics") or {}).get("DailyActiveUsers") or visits_per_day(pub)
    basis = "daily players" if (d.get("analytics") or {}).get("DailyActiveUsers") else "visits per day"
    for mk in (d.get("markers") or [])[-10:]:
        dd = day(mk["at"])
        before = _avg(base, day(mk["at"] - 7 * 86400), dd)
        after = _avg(base, dd, day(min(now, mk["at"] + 7 * 86400) + 86400))
        out["markers"].append({"at": mk["at"], "text": mk["text"], "basis": basis, "before": before, "after": after,
                               "days_after": round((now - mk["at"]) / 86400, 1)})
    return out


KEY_METRICS = ["ForwardD1Retention", "ForwardD7Retention", "AveragePlayTimeMinutesPerDAU", "DailyActiveUsers",
               "AverageSessionLengthMinutes", "PayingUsers", "DailyRevenue", "PeakConcurrentPlayers"]
IMPACT_DAYS = 7          # compare the 7 days before an update with the 7 days after it
CLEAR_CHANGE = 3.0       # % change we call a move (smaller is noise)


def update_impact(d, marker, now=None):
    """what happened to the numbers after one update (a marker): 7 days before vs the 7 days after the update day.
    None until a full week after the update has passed. Pure arithmetic on stored numbers."""
    now = now or time.time()
    at = marker["at"]
    if now - at < (IMPACT_DAYS + 1) * 86400:
        return None
    b0, b1 = day(at - IMPACT_DAYS * 86400), day(at)
    a0, a1 = day(at + 86400), day(at + (IMPACT_DAYS + 1) * 86400)
    rows = []
    analytics = d.get("analytics") or {}
    for m in KEY_METRICS + [k for k in analytics if k not in KEY_METRICS]:
        series = analytics.get(m)
        if not series:
            continue
        before, after = _avg(series, b0, b1), _avg(series, a0, a1)
        if before is None or after is None:
            continue
        label, unit = METRICS.get(m, (m, ""))
        rows.append({"metric": m, "label": label, "unit": unit, "before": round(before, 3), "after": round(after, 3),
                     "change_pct": round((after - before) / before * 100, 1) if before else None})
    if not rows:   # no analytics key: fall back to public visits per day
        vpd = visits_per_day(d.get("public") or [])
        before, after = _avg(vpd, b0, b1), _avg(vpd, a0, a1)
        if before is not None and after is not None:
            rows.append({"metric": "VisitsPerDay", "label": "Visits per day", "unit": "", "before": round(before),
                         "after": round(after), "change_pct": round((after - before) / before * 100, 1) if before else None})
    if not rows:
        return {"text": marker.get("text", ""), "at": at, "rows": [], "headline": "Not enough numbers around this update to compare."}
    moves = [r for r in rows if r["change_pct"] is not None and abs(r["change_pct"]) >= CLEAR_CHANGE]
    moves.sort(key=lambda r: (r["metric"] not in KEY_METRICS[:3], -abs(r["change_pct"])))
    headline = ", ".join(f"{r['label']} {r['change_pct']:+}%" for r in moves[:3]) or "no clear change (all within ±3%)"
    return {"text": marker.get("text", ""), "at": at, "rows": rows, "headline": headline}


def impact_page(impact, game_name=""):
    """Library page text for one update result (facts only; the caveats say what it can't prove)"""
    when = day(impact["at"])
    lines = []
    for r in impact["rows"]:
        change = "" if r["change_pct"] is None else f"{r['change_pct']:+}%"
        if r["unit"] == "%" and change:   # retention: also say it in points (20% -> 24% is +4 points, +20% relative)
            change += f" ({r['after'] - r['before']:+.1f} pts)"
        lines.append(f"| {r['label']} | {r['before']}{r['unit']} | {r['after']}{r['unit']} | {change} |")
    body = (f"**Update:** {impact['text']} ({when})\n\n"
            f"**Result:** {impact['headline']}\n\n"
            f"Average per day, {IMPACT_DAYS} days before the update vs the {IMPACT_DAYS} days after it (update day left out):\n\n"
            "| Number | Before | After | Change |\n|---|---|---|---|\n" + "\n".join(lines) +
            "\n\n**Read with care:** one update is one data point. Weekends, holidays, ads, other updates in the same "
            "week and Roblox-wide trends also move these numbers. Trust a pattern when several updates point the same way.")
    return {"title": f"Update result {when}: {impact['text'][:90]}",
            "summary": f"After '{impact['text'][:80]}': {impact['headline']}"[:300], "body": body}
