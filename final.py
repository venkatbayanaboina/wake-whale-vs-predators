"""The final evaluation, on days nobody has trained or tuned on.

    python3.12 final.py PART [days] [first day]     PART: cross sizes crowds
                                                    detector crashes stability
    python3.12 final.py report

Written before any whale had been trained. The whale and predators tested are
the runs with the best validation score. Run 3 of each predator generation was
never shown to a whale; those two are "unseen".

Pass marks, block of 20% of volume, 95% intervals on paired differences:
  whale_alone     round 1 whale is cheaper than TWAP and Almgren-Chriss, no predators
  predator_earns  round 1 predators earn more than scripted ones from TWAP
  whale_hides     final whale is cheaper than random slices against both unseen teams
  learning_helps  final whale is cheaper than the unlearned patient whale, with no
                  predators and against both unseen teams
"""
import json
import math
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from config import Config
from evaluation.crashes import crashes, path, typical_move
from evaluation.detector import detect, footprint
from evaluation.runner import build, interval
from rl.train import best, load

OUT = Path(__file__).parent / "results" / "final"
RULES = ("immediate", "panic", "twap", "random", "vwap", "almgren", "volume", "patient")
UNSEEN = ("round 1 unseen", "round 2 unseen")


def cast():
    whales = {s: s for s in RULES} | {"whale 1": best("whales")["weights"],
                                      "whale 2": best("whales2")["weights"]}
    hunters = {"none": False, "scripted": True}
    for i, kind in ((1, "predators"), (2, "predators2")):
        hunters[f"round {i} best"] = [best(kind)["weights"]] * 3
        hunters[f"round {i} unseen"] = [load(kind, 3)["weights"]] * 3
    return whales, hunters


def play(job):
    seed, strategy, hunters, cfg = job
    m = build(seed, strategy, hunters, cfg).run()
    return (m.execution.shortfall(m), sum(m.equity(p.name) for p in m.predators), m.execution.swept)


def short(values):
    return [round(x, 2) for x in interval(values)]


def grid(pool, cells, days, first):
    """cells: name -> (strategy, hunters, cfg). Returns name -> per-day columns."""
    rows = pool.map(play, [(first + d, *c) for c in cells.values() for d in range(days)], chunksize=8)
    return {k: list(zip(*rows[i * days:(i + 1) * days])) for i, k in enumerate(cells)}


def describe(cols):
    worst = sorted(cols[0])[-max(1, len(cols[0]) // 20):]
    return {"cost": short(cols[0]), "worst5": round(sum(worst) / len(worst), 2),
            "profit": short(cols[1]), "swept": round(sum(cols[2]) / len(cols[2]), 1)}


def less(a, b):
    return short([x - y for x, y in zip(a[0], b[0])])


def cross(pool, days, first):
    whales, hunters = cast()
    cfg = replace(Config(), mandate=0.20)
    cells = {(w, h): (s, t, cfg) for w, s in whales.items() for h, t in hunters.items()}
    for r in (1, 2, 3):        # every training run, to show how much luck matters
        cells |= {(f"whale 2, run {r}", h): (load("whales2", r)["weights"], hunters[h], cfg)
                  for h in ("none", *UNSEEN)}
    got = grid(pool, cells, days, first)
    out = {"cells": [{"whale": w, "predators": h, **describe(c)} for (w, h), c in got.items()]}
    out["added"] = [{"whale": w, "predators": h, "added": less(got[w, h], got[w, "none"])}
                    for w in whales for h in hunters if h != "none"]
    alone = {b: less(got["whale 1", "none"], got[b, "none"]) for b in ("twap", "almgren")}
    earns = short([a - b for a, b in zip(got["twap", "round 1 best"][1], got["twap", "scripted"][1])])
    hides = {h: less(got["whale 2", h], got["random", h]) for h in UNSEEN}
    helps = {h: less(got["whale 2", h], got["patient", h]) for h in ("none", *UNSEEN)}
    out["marks"] = {
        "whale_alone": {"passed": all(v[2] < 0 for v in alone.values()), "margin": alone},
        "predator_earns": {"passed": earns[1] > 0, "margin": earns},
        "whale_hides": {"passed": all(v[2] < 0 for v in hides.values()), "margin": hides},
        "learning_helps": {"passed": all(v[2] < 0 for v in helps.values()), "margin": helps}}
    return out


def sizes(pool, days, first):
    whales, hunters = cast()
    names = ("twap", "random", "almgren", "patient", "whale 2")
    cells = {(z, w, h): (whales[w], hunters[h], replace(Config(), mandate=z))
             for z in (0.05, 0.10) for w in names for h in ("none", *UNSEEN)}
    got = grid(pool, cells, days, first)
    return {"cells": [{"size": z, "whale": w, "predators": h, **describe(c),
                       "less_than_patient": less(c, got[z, "patient", h])}
                      for (z, w, h), c in got.items()]}


def crowds(pool, days, first):
    """Do the conclusions survive a different background crowd?"""
    whales, hunters = cast()
    alter = {"as designed": {}, "less impact": {"maker_impact": 0.09}, "more impact": {"maker_impact": 0.18},
             "quieter": {"noise_rate": 1.2}, "busier": {"noise_rate": 2.0}}
    names = ("twap", "random", "patient", "whale 2")
    cells = {(a, w): (whales[w], hunters["round 2 unseen"], replace(Config(), mandate=0.20, **c))
             for a, c in alter.items() for w in names}
    got = grid(pool, cells, days, first)
    return {"cells": [{"crowd": a, "whale": w, **describe(c), "less_than_random": less(c, got[a, "random"]),
                       "less_than_patient": less(c, got[a, "patient"])} for (a, w), c in got.items()]}


def detector(pool, days, first):
    whales, _ = cast()
    cfg = replace(Config(), mandate=0.20)
    teams = {"no block": None} | whales
    rows = pool.map(footprint, [(first + d, s, False, cfg) for s in teams.values()
                                for d in range(days)], chunksize=8)
    split = {k: rows[i * days:(i + 1) * days] for i, k in enumerate(teams)}
    out = []
    for k in whales:
        found, side = detect(split[k], split["no block"])
        out.append({"whale": k, "auc": round(found, 3), "side": round(side, 3)})
    return {"cells": out}


def crash(pool, days, first):
    whales, hunters = cast()
    cfg = replace(Config(), mandate=0.20)
    normal = typical_move(pool.map(path, [(first + 5000 + d, None, False, cfg) for d in range(100)]))
    cells = {(w, h): (None if w == "no block" else whales[w], hunters[h])
             for w in ("no block", "twap", "panic", "whale 2") for h in ("none", "round 2 best")}
    rows = pool.map(path, [(first + d, *c, cfg) for c in cells.values() for d in range(days)], chunksize=8)
    return {"normal_move": round(normal, 2), "cells": [
        {"whale": w, "predators": h,
         "days_with_crash": short([100.0 * (crashes(p, normal) > 0) for p in rows[i * days:(i + 1) * days]])}
        for i, (w, h) in enumerate(cells)]}


def steady(seed):
    m = build(seed)
    empty = [0]

    def watch(m):
        empty[0] += not (m.book.depth(1) and m.book.depth(-1))

    m.run(watch)
    return (empty[0], sum(a.cash for a in m.accounts.values()),
            sum(a.inventory for a in m.accounts.values()), max(abs(x - 10_000) for x in m.mids),
            all(math.isfinite(x) and x > 0 for x in m.mids))


def stability(pool, days, first):
    rows = pool.map(steady, range(first, first + days), chunksize=8)
    return {"ticks_with_an_empty_side": sum(r[0] for r in rows),
            "days_where_cash_or_lots_leaked": sum(bool(r[1] or r[2]) for r in rows),
            "days_with_bad_prices": sum(not r[4] for r in rows),
            "largest_move_bp": max(r[3] for r in rows)}


PARTS = {"cross": (cross, 120, 10_000), "sizes": (sizes, 120, 10_000), "crowds": (crowds, 120, 10_000),
         "detector": (detector, 300, 20_000), "crashes": (crash, 200, 50_000),
         "stability": (stability, 1000, 40_000)}


def report():
    r = {p: json.loads((OUT / f"{p}.json").read_text()) for p in PARTS}
    names = list(dict.fromkeys(c["predators"] for c in r["cross"]["cells"]))
    print("cost in bp, 20% block\n" + " " * 16 + "".join(f"{n:>16s}" for n in names))
    table = {(c["whale"], c["predators"]): c for c in r["cross"]["cells"]}
    seen = {d["whale"]: d["auc"] for d in r["detector"]["cells"]}
    for w in dict.fromkeys(c["whale"] for c in r["cross"]["cells"]):
        print(f"{w:16s}" + "".join(f"{table[w, n]['cost'][0]:16.2f}" if (w, n) in table else " " * 16
                                   for n in names), f"  seen {seen.get(w, '')}")
    print(json.dumps(r["cross"]["marks"], indent=1))
    for p in ("sizes", "crowds", "crashes"):
        print("\n" + p)
        for c in r[p]["cells"]:
            print("  ", c)
    print("\nstability", r["stability"])


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report()
    else:
        began, (work, days, first) = time.time(), PARTS[sys.argv[1]]
        days = int(sys.argv[2]) if len(sys.argv) > 2 else days
        first = int(sys.argv[3]) if len(sys.argv) > 3 else first
        with Pool(6) as pool:
            result = {"days": days, "first_day": first, **work(pool, days, first)}
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{sys.argv[1]}.json").write_text(json.dumps(result, indent=1))
        print(sys.argv[1], f"{time.time() - began:.0f}s")
