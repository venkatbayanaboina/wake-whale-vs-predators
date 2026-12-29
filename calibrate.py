"""Check the crowd on its own: does it behave like a market? No predators."""
import sys
import time
from multiprocessing import Pool
from statistics import fmean, pstdev

from config import Config
from evaluation.runner import build
from market.book import BUY, SELL


def one(seed):
    spreads = []

    def watch(m):
        bid, ask = m.book.best(BUY), m.book.best(SELL)
        spreads.append(ask - bid if bid is not None and ask is not None else None)

    m = build(seed).run(watch)
    r = [b - a for a, b in zip(m.mids, m.mids[1:])]
    five = [m.mids[i + 5] - m.mids[i] for i in range(0, len(m.mids) - 5, 5)]
    return (sum(p.qty for p in m.tape), spreads.count(None),
            fmean(s for s in spreads if s is not None), corr(five, 1),
            corr([abs(x) for x in five], 1), kurtosis(five),
            m.mids[-1] - m.mids[0], fmean(abs(a - b) for a, b in zip(m.mids, m.fair)))


def corr(x, lag):
    mu = fmean(x)
    return sum((a - mu) * (b - mu) for a, b in zip(x, x[lag:])) / sum((a - mu) ** 2 for a in x)


def kurtosis(x):
    mu, sd = fmean(x), pstdev(x)
    return fmean(((a - mu) / sd) ** 4 for a in x)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    start = time.time()
    with Pool() as pool:
        rows = pool.map(one, range(10_000, 10_000 + n))
    names = ["volume", "ticks with an empty side", "spread", "return autocorrelation",
             "volatility clustering", "kurtosis (normal = 3)", None, "distance from fair value"]
    for i, name in enumerate(names):
        if name:
            print(f"{name:28s}{fmean(r[i] for r in rows):10.2f}")
    print(f"{'session move (sd)':28s}{pstdev(r[6] for r in rows):10.2f}")
    print(f"{n} sessions in {time.time() - start:.1f}s; mandate {Config().mandate_lots} lots")
