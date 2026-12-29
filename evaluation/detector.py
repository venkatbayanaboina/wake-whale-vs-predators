"""Can someone who sees only public data tell that a block is being traded?

A logistic regression, retrained for every strategy, on matched days with and
without the block. AUC 0.5 means invisible, 1.0 means obvious. A measuring
tool only: no agent is ever rewarded for its score.
"""
import math
from collections import Counter

from evaluation.runner import build
from market.book import BUY, SELL


def footprint(job, times=None):
    """Public clues from one day, each signed: + looks like a buyer. With
    `times`, a list of what was visible by each of those ticks."""
    seed, strategy, predators, cfg = job
    m = build(seed, strategy, predators, cfg)
    lean = []

    def watch(m):
        if m.tick % 10 == 0:
            bids = sum(q for _, q in m.book.depth(BUY))
            asks = sum(q for _, q in m.book.depth(SELL))
            lean.append((bids - asks) / max(1, bids + asks))

    m.run(watch)
    side = m.execution.side if m.execution else 0
    if times:
        return [(*_clues(m, lean, t), side) for t in times]
    return (*_clues(m, lean, cfg.ticks), side)


def _clues(m, lean, until):
    cfg, lean = m.cfg, lean[:until // 10]
    net = square = 0
    parts, count = [0] * 5, Counter()
    tape = [p for p in m.tape if p.tick < until]
    for p in tape:
        net += p.side * p.qty
        square += p.qty * p.qty
        parts[min(4, 5 * p.tick // until)] += p.side * p.qty
        count[p.side, p.qty] += 1
    repeat = 0.0
    for q in range(1, 41):
        b, s = count[BUY, q], count[SELL, q]
        if b + s >= 12 and abs(b - s) / math.sqrt(b + s) > abs(repeat):
            repeat = (b - s) / math.sqrt(b + s)
    root = math.sqrt(max(1, square))
    signed = [net / root, repeat, 10 * sum(lean) / len(lean),
              (m.mids[until - 1] - cfg.open_price) / 30, sum((x > 0) - (x < 0) for x in parts)]
    return signed, sum(p.qty for p in tape) / cfg.average_volume


def fit(rows, labels, rounds=400, rate=0.3, shrink=0.01):
    n, k = len(rows), len(rows[0])
    mean = [sum(r[j] for r in rows) / n for j in range(k)]
    dev = [math.sqrt(sum((r[j] - mean[j]) ** 2 for r in rows) / n) or 1.0 for j in range(k)]
    z = [[(r[j] - mean[j]) / dev[j] for j in range(k)] for r in rows]
    w, b = [0.0] * k, 0.0
    for _ in range(rounds):
        miss = [1 / (1 + math.exp(-max(-30, min(30, b + sum(a * x for a, x in zip(w, r)))))) - y
                for r, y in zip(z, labels)]
        b -= rate * sum(miss) / n
        w = [a - rate * (sum(e * r[j] for e, r in zip(miss, z)) / n + shrink * a)
             for j, a in enumerate(w)]
    return lambda r: b + sum(a * (r[j] - mean[j]) / dev[j] for j, a in enumerate(w))


def auc(yes, no):
    """Chance that a random block day looks more suspicious than a quiet one."""
    order = sorted([(s, 1) for s in yes] + [(s, 0) for s in no])
    total, i = 0.0, 0
    while i < len(order):
        j = i
        while j < len(order) and order[j][0] == order[i][0]:
            j += 1
        total += sum(y for _, y in order[i:j]) * (i + j + 1) / 2
        i = j
    return (total - len(yes) * (len(yes) + 1) / 2) / (len(yes) * len(no))


def detect(block, quiet):
    """First half trains, second half tests. Returns (AUC, share of sides right)."""
    def plain(row):
        return [abs(x) for x in row[0]] + [row[1]]

    half = len(block) // 2
    seen = fit([plain(r) for r in block[:half] + quiet[:half]], [1] * half + [0] * half)
    # Mirror each day, so the side model cannot favour buyers or sellers.
    rows = [r[0] for r in block[:half]] + [[-x for x in r[0]] for r in block[:half]]
    sides = [r[2] > 0 for r in block[:half]] + [r[2] < 0 for r in block[:half]]
    side = fit(rows, sides)
    right = sum((side(r[0]) > 0) == (r[2] > 0) for r in block[half:])
    return (auc([seen(plain(r)) for r in block[half:]], [seen(plain(r)) for r in quiet[half:]]),
            right / (len(block) - half))
