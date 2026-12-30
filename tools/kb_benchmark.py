"""Measure the knowledge library on a throwaway copy (never touches your real library).

    python tools/kb_benchmark.py              # 5000 entries
    python tools/kb_benchmark.py --n 20000 --out docs/benchmarks/kb.json

Everything here is measured on this machine; nothing is estimated. No AI is called.
"""
import argparse
import json
import platform
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import knowledge as K  # noqa: E402

WORDS = ("rarity pity egg hatch pet zone coin rebirth gamepass luck trade quest boss sword obby tycoon plot upgrade "
         "streak daily reward leaderboard shop crate spin wheel aura dice fish bait rod dungeon raid npc dialog tutorial "
         "camera vfx particle sound music ui button mobile performance datastore profile session lock remote exploit").split()
CATS = [c[0] for c in K.CATEGORIES]
AGENTS = ["scout", "scripter", "economy", "ui", "vfx", "librarian", "planner", "playtester", "critic", "modeler"]


def pct(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(len(xs) * p))] * 1000, 3)


def timed(fn, reps):
    out = []
    for _ in range(reps):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return {"p50_ms": pct(out, 0.5), "p95_ms": pct(out, 0.95), "max_ms": round(max(out) * 1000, 3), "runs": reps}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5000)
    ap.add_argument("--games", type=int, default=5)
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    games = [f"game{i}" for i in range(a.games)]
    with tempfile.TemporaryDirectory() as tmp:
        lib = K.Library(Path(tmp) / "knowledge")
        t0 = time.perf_counter()
        ids = []
        for i in range(a.n):
            w = rnd.sample(WORDS, 6)
            scope = rnd.choice(["global", "global", "game", "agent", "lesson"])
            e, _ = lib.add({"title": f"{w[0].title()} {w[1]} {w[2]} #{i}", "summary": " ".join(rnd.sample(WORDS, 14)),
                            "body": " ".join(rnd.sample(WORDS, 40)) * 2, "category": rnd.choice(CATS), "scope": scope,
                            "status": rnd.choice(["observed", "inferred", "proposed", "tested_sim"])},
                           rnd.choice(AGENTS), game=rnd.choice(games))
            ids.append(e["id"])
        add_s = time.perf_counter() - t0
        for _ in range(a.n // 5):
            x, y = rnd.sample(ids, 2)
            try:
                lib.link(x, y, "librarian", game="")
            except K.KnowledgeError:
                pass   # game-scoped pairs from other games are (correctly) refused
        qs = [" ".join(rnd.sample(WORDS, rnd.randint(1, 3))) for _ in range(200)]
        qi = iter(qs * 10)
        res = {
            "machine": {"python": platform.python_version(), "platform": platform.platform(), "sqlite": K.sqlite3.sqlite_version,
                        "fts5": lib.fts},
            "entries": a.n, "games": a.games,
            "add": {"total_s": round(add_s, 2), "per_entry_ms": round(add_s / a.n * 1000, 3)},
            "search_top40": timed(lambda: lib.search(next(qi), game=rnd.choice(games), limit=40), 200),
            "search_filtered": timed(lambda: lib.search(next(qi), game=rnd.choice(games), category=rnd.choice(CATS), limit=40), 200),
            "packet_1800": timed(lambda: lib.packet(next(qi), rnd.choice(AGENTS), rnd.choice(games)), 200),
            "read_entry": timed(lambda: lib.get(rnd.choice(ids), game=rnd.choice(games)), 200),
            "books": timed(lambda: lib.books(rnd.choice(games)), 20),
            "graph_1500": timed(lambda: lib.graph(rnd.choice(games)), 10),
            "analytics": timed(lambda: lib.analytics(rnd.choice(games)), 10),
            "reconcile": timed(lambda: lib.reconcile(rnd.choice(games)), 5),
        }
        sizes = [len(lib.packet(q, rnd.choice(AGENTS), rnd.choice(games))[0]) for q in qs[:100]]
        res["packet_chars"] = {"avg": round(statistics.mean(sizes)), "max": max(sizes), "budget": 1800,
                               "approx_tokens_avg": round(statistics.mean(sizes) / 4)}
        t = time.perf_counter()
        b = lib.backup()
        res["backup"] = {"ms": round((time.perf_counter() - t) * 1000, 1), "bytes": b.stat().st_size}
        t = time.perf_counter()
        z = lib.export_zip(Path(tmp) / "export.zip")
        res["export_zip"] = {"ms": round((time.perf_counter() - t) * 1000, 1), "bytes": z.stat().st_size}
        res["db_bytes"] = lib.path.stat().st_size
        lib.db.close()
    txt = json.dumps(res, indent=2)
    print(txt)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(txt + "\n")


if __name__ == "__main__":
    main()
