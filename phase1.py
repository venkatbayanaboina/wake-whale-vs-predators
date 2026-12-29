"""The phase 1 question: does a scripted predator make an obvious order more
expensive, and does randomising win some of that back?

    python3 phase1.py [sessions] [first seed] [output.json] [size ...]
"""
import json
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from statistics import fmean

from config import Config
from evaluation.runner import interval, score


def show(label, values):
    mean, low, high = interval(values)
    print(f"  {label:42s}{mean:8.2f}   [{low:6.2f}, {high:6.2f}]")
    return [round(x, 2) for x in (mean, low, high)]


def compare(pool, cfg, seeds, strategies):
    keys = [(s, p) for s in strategies for p in (False, True)] + [(None, True)]
    rows = pool.map(score, [(seed, s, p, cfg) for s, p in keys for seed in seeds],
                    chunksize=8)
    n = len(seeds)
    runs = {k: rows[i * n:(i + 1) * n] for i, k in enumerate(keys)}
    cost = {k: [r["cost"] for r in v] for k, v in runs.items()}
    out = {"size": cfg.mandate, "lots": cfg.mandate_lots, "strategies": {}}
    print(f"\nblock = {cfg.mandate:.0%} of volume, basis points, 95% interval")
    extra = {}
    for s in strategies:
        extra[s] = [b - a for a, b in zip(cost[s, False], cost[s, True])]
        out["strategies"][s] = {
            "alone": show(f"{s}: cost alone", cost[s, False]),
            "hunted": show(f"{s}: cost with predators", cost[s, True]),
            "added": show(f"{s}: added by predators", extra[s]),
            "profit": show(f"{s}: predator profit (ticks x lots)",
                           [r["profit"] for r in runs[s, True]]),
            "spotted": show(f"{s}: % of days predators attacked",
                            [100.0 * r["spotted"] for r in runs[s, True]])}
    out["idle_profit"] = show("no block: predator profit",
                              [r["profit"] for r in runs[None, True]])
    out["idle_spotted"] = show("no block: % of days predators attacked",
                               [100.0 * r["spotted"] for r in runs[None, True]])
    if {"twap", "random"} <= set(strategies):
        out["hiding"] = show("price of hiding (random minus twap, alone)",
                             [b - a for a, b in zip(cost["twap", False], cost["random", False])])
        out["avoided"] = show("damage avoided by randomising",
                              [a - b for a, b in zip(extra["twap"], extra["random"])])
    return out


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
    sizes = [float(x) for x in sys.argv[4:]] or [0.05, 0.10, 0.20]
    began, result = time.time(), {"sessions": n, "first_seed": first, "sizes": []}
    with Pool(6) as pool:
        for size in sizes:
            result["sizes"].append(compare(pool, replace(Config(), mandate=size),
                                           range(first, first + n), ("twap", "random")))
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w") as f:
            json.dump(result, f, indent=1)
    print(f"\n{time.time() - began:.0f}s")
