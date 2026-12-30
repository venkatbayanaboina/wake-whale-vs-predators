"""How much does one waiting order move the price, next to an equal trade?

    python3.12 calibrate_waiting.py [days] [weight ...]

Hautsch and Huang (2009) measure about a quarter. `waiting_weight` in config.py
is set so this market shows the same. Every line compares the same days.
"""
import sys
from dataclasses import replace
from multiprocessing import Pool
from statistics import fmean, pstdev

from config import Config
from evaluation.runner import build
from market.book import BUY

AT, LOTS, LOOK = 300, 30, (450, 900)     # when, how much, and which ticks count as lasting


def day(job):
    seed, kind, weight = job
    m = build(seed, cfg=replace(Config(), ticks=LOOK[1], waiting_weight=weight))

    def probe(m):
        if m.tick == AT and kind == "trade":
            m.market("probe", BUY, LOTS)
        if m.tick == AT and kind == "wait":
            m.limit("probe", BUY, m.book.best(BUY), LOTS)

    m.run(probe)
    return fmean(m.mids[LOOK[0]:])


if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    weights = [float(x) for x in sys.argv[2:]] or [Config().waiting_weight]
    with Pool(6) as pool:
        for w in weights:
            got = {k: pool.map(day, [(300_000 + s, k, w) for s in range(days)], chunksize=20)
                   for k in ("none", "trade", "wait")}
            moved = {}
            for k in ("trade", "wait"):
                d = [a - b for a, b in zip(got[k], got["none"])]
                moved[k] = fmean(d)
                print(f"weight {w}: {k:6s}{fmean(d):7.3f} ticks +- {1.96 * pstdev(d) / days ** 0.5:.3f}")
            print(f"weight {w}: ratio {moved['wait'] / moved['trade']:.2f}", flush=True)
