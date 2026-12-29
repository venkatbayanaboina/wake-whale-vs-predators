"""Tune the scripted predator for its OWN profit on training days.

It is never scored on the damage it does. A quarter of the days have no block,
so false alarms cost it money. These days are not used by phase1.py.
"""
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from statistics import fmean

from config import Config
from evaluation.runner import score

DAYS = range(30_000, 30_012)
SIZES = (None, 0.05, 0.10, 0.20)

if __name__ == "__main__":
    grid = list(product((200, 400, 800), (3.0, 4.0, 5.0, 6.0), (0.3, 0.6)))
    jobs = [(seed, "twap" if size else None, True,
             replace(Config(), mandate=size or 0.05, predator_window=w,
                     predator_enter=e, predator_leave=e * r))
            for w, e, r in grid for size in SIZES for seed in DAYS]
    with Pool(6) as pool:
        rows = [r["profit"] for r in pool.map(score, jobs, chunksize=8)]
    n, d = len(DAYS) * len(SIZES), len(DAYS)
    table = sorted(((fmean(rows[i * n:(i + 1) * n]), g,
                     [round(fmean(rows[i * n + j * d:i * n + (j + 1) * d])) for j in range(4)])
                    for i, g in enumerate(grid)), reverse=True)
    print("mean profit | window, enter, leave/enter | profit by size: none 5% 10% 20%")
    for mean, g, parts in table:
        print(f"{mean:11.0f} | {g} | {parts}")
