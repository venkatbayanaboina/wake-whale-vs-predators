"""How early does each whale give itself away?   python3.12 explore.py [days]

Exploratory: written AFTER the final evaluation, because its detector scored a
perfect 1.0 for every strategy over a full day and so could not tell them
apart. Not one of the pre-registered checks.
"""
import json
import sys
from dataclasses import replace
from functools import partial
from multiprocessing import Pool

from config import Config
from evaluation.detector import detect, footprint
from final import OUT, cast

TIMES = (100, 200, 500, 1000, 2000)

if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 240
    whales, _ = cast()
    out = {"days": days, "times": TIMES, "cells": []}
    look = partial(footprint, times=TIMES)
    with Pool(7) as pool:
        def rows(strategy, size, first):
            cfg = replace(Config(), mandate=size)
            return pool.map(look, [(first + d, strategy, False, cfg) for d in range(days)], chunksize=8)

        quiet, other = rows(None, 0.05, 21_000), rows(None, 0.05, 22_000)
        def add(name, size, block):
            auc = [round(detect([r[i] for r in block], [r[i] for r in quiet])[0], 3)
                   for i in range(len(TIMES))]
            out["cells"].append({"whale": name, "size": size, "auc": auc})
            print(f"{name:10s}{size:5.0%}", auc)

        add("no block", 0, other)      # sanity check: must be about 0.5
        for size in (0.05, 0.20):
            for name in ("twap", "random", "patient", "whale 2"):
                add(name, size, rows(whales[name], size, 21_000))
    (OUT / "early.json").write_text(json.dumps(out, indent=1))
