"""The learned predators' one final test, on days nobody has trained or tuned on.

    python3.12 phase2.py [sessions] [first seed] [output.json]

The rules below were written while training was still running, before any
result existed. The run with the best validation profit is "the" learned
predator; the others are reported too, to show how much luck is involved.

Pass marks, for a block of 20% of volume:
  1. earns   hunting an even slicer is profitable (95% interval above 0)
  2. hurts   it adds at least 1 bp to an even slicer's cost (interval above 1)
  3. hideable  randomising avoids some of that damage (interval above 0)
Marks 2 and 3 are the check that the scripted predators failed in phase 1.
"""
import json
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from config import Config
from evaluation.runner import build, interval

SIZES, HERE = (0.05, 0.10, 0.20), Path(__file__).parent


def score(job):
    """Real cost and real profit, with nothing smoothed out."""
    seed, strategy, predators, size = job
    cfg = replace(Config(), mandate=size)
    m = build(seed, strategy, predators, cfg)
    held = []

    def watch(m):
        if m.tick % 20 == 0 and m.predators:
            held.append(sum(m.accounts[p.name].inventory for p in m.predators))

    m.run(watch)
    full = cfg.predator_limit * max(1, len(m.predators))
    side = m.execution.side if m.execution else 1
    return {"cost": m.execution.shortfall(m) if m.execution else 0.0,
            "profit": sum(m.equity(p.name) for p in m.predators),
            # How far they lean the same way as the whale: 100 is all in, all day.
            "lean": 100 * side * sum(held) / (len(held) * full) if held else 0.0,
            "size": 100 * sum(map(abs, held)) / (len(held) * full) if held else 0.0}


def summary(values):
    return [round(x, 2) for x in interval(values)]


def minus(a, b):
    return [x - y for x, y in zip(a, b)]


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 9000
    began, seeds = time.time(), range(first, first + n)
    runs = sorted((json.loads(p.read_text())
                   for p in (HERE / "results" / "predators").glob("run-*.json")),
                  key=lambda r: -r["validation"])
    teams = {"none": False, "scripted": True}
    teams |= {f"run {r['run']}": [r["weights"]] * 3 for r in runs}
    chosen = f"run {runs[0]['run']}"
    keys = [(s, t, z) for z in SIZES for s in ("twap", "random") for t in teams]
    keys += [(None, t, 0.05) for t in teams if t != "none"]
    with Pool(6) as pool:
        rows = pool.map(score, [(seed, s, teams[t], z) for s, t, z in keys for seed in seeds],
                        chunksize=8)
    got = {k: {f: [r[f] for r in rows[i * n:(i + 1) * n]] for f in rows[0]}
           for i, k in enumerate(keys)}
    out = {"sessions": n, "first_seed": first, "chosen": chosen,
           "validation": {f"run {r['run']}": r["validation"] for r in runs},
           "sizes": [], "no_block": {}}
    for z in SIZES:
        block = {"size": z, "alone": {s: summary(got[s, "none", z]["cost"])
                                      for s in ("twap", "random")}, "teams": {}}
        for t in teams:
            if t == "none":
                continue
            added = {s: minus(got[s, t, z]["cost"], got[s, "none", z]["cost"])
                     for s in ("twap", "random")}
            block["teams"][t] = {
                "added": {s: summary(v) for s, v in added.items()},
                "profit": {s: summary(got[s, t, z]["profit"]) for s in added},
                "lean": {s: summary(got[s, t, z]["lean"]) for s in added},
                "avoided": summary(minus(added["twap"], added["random"])),
                "hunted_gap": summary(minus(got["random", t, z]["cost"], got["twap", t, z]["cost"]))}
            if t == chosen:
                block["teams"][t]["added_over_scripted"] = summary(
                    minus(got["twap", t, z]["cost"], got["twap", "scripted", z]["cost"]))
        out["sizes"].append(block)
    for t in teams:
        if t != "none":
            out["no_block"][t] = {f: summary(got[None, t, 0.05][f]) for f in ("profit", "size")}
    big = out["sizes"][-1]["teams"][chosen]
    out["passed"] = {"earns": big["profit"]["twap"][1] > 0, "hurts": big["added"]["twap"][1] > 1,
                     "hideable": big["avoided"][1] > 0}
    for b in out["sizes"]:
        print(f"\nblock {b['size']:.0%}  cost alone {b['alone']}")
        for t, v in b["teams"].items():
            print(f"  {t}{' (chosen)' if t == chosen else ''}")
            for k, x in v.items():
                print(f"    {k:20s}{x}")
    print("\nno block", json.dumps(out["no_block"]), "\npassed", out["passed"])
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps(out, indent=1))
    print(f"{time.time() - began:.0f}s")
