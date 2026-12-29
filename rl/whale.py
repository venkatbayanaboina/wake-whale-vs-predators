"""A whale whose trading is learned. It sees public data and its own order.

The policy is 22 numbers. At each decision, from the same ten clues, it picks

    pace     0 to 3 times the even pace for what is left
    patience the share to rest in the book instead of trading at once

plus two constants: how much to randomise its sizes, and how far inside the
spread to rest. All zeros means almost exactly even slicing. Clues are flipped
for buyers, so one policy handles both sides. Resting orders stay at least one
full decision and never exceed what is left to trade, so it cannot spoof.
"""
import math

from agents.execution import Execution
from market.book import BUY, SELL

CLUES = ("always", "time of day", "ahead of even pace", "price move against me",
         "price move against me, 100 ticks", "market flow my way, 100 ticks",
         "book leaning my way", "spread", "share of last resting order filled",
         "order size")
SIZE = 2 * len(CLUES) + 2


def _sigmoid(x):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


class LearnedWhale(Execution):
    def __init__(self, side, cfg, weights):
        super().__init__(side, cfg)
        if len(weights) != SIZE:
            raise ValueError(f"expected {SIZE} weights, got {len(weights)}")
        n = len(CLUES)
        self.pace, self.patience = weights[:n], weights[n:2 * n]
        self.jitter = 1.5 * _sigmoid(weights[-2] - 3)
        self.inside = 0.8 * _sigmoid(weights[-1] - 1)

    def prepare(self, m):
        self.read, self.flow, self.carry = 0, [0], 0.0
        self.rested, self.before, self.filled = 0, 0, 0.0

    def _clues(self, m, step):
        self.flow.append(self.flow[-1] + sum(p.side * p.qty for p in m.tape[self.read:]))
        self.read = len(m.tape)
        recent = self.flow[-1] - self.flow[max(0, len(self.flow) - 11)]
        before = m.mids[-100] if len(m.mids) >= 100 else self.arrival
        bids = sum(q for _, q in m.book.depth(BUY))
        asks = sum(q for _, q in m.book.depth(SELL))
        s, left = self.side, self.left(m)
        bid, ask = m.book.best(BUY), m.book.best(SELL)
        spread = ask - bid if bid is not None and ask is not None else 4
        return (1.0, step / self.decisions, 5 * ((self.total - left) / self.total - step / self.decisions),
                s * (m.mid - self.arrival) / 30, s * (m.mid - before) / 15, s * recent / 200,
                s * (bids - asks) / max(1, bids + asks), (spread - 3.5) / 3, self.filled,
                10 * m.cfg.mandate - 1)

    def act(self, m):
        if self.arrival is None:
            self.arrival = m.mid
        if self.rested:
            self.filled = min(1.0, max(0, self.before - self.left(m)) / self.rested)
        m.cancel_all(self.name)
        step, left = m.tick // self.every, self.left(m)
        x, luck = self._clues(m, step), self.rng.gauss(0, 1)
        self.rested = 0
        if not left:
            return
        pace = 3 * _sigmoid(sum(w * v for w, v in zip(self.pace, x)) - math.log(2))
        patience = _sigmoid(sum(w * v for w, v in zip(self.patience, x)) - 3)
        due = pace * left / (self.decisions - step)
        due *= math.exp(self.jitter * luck - self.jitter ** 2 / 2)
        self.carry += due
        qty = min(left, int(self.carry))
        self.carry = min(1.0, self.carry - qty)
        last = step == self.decisions - 1         # nothing may rest into the close
        rest = 0 if last else round(qty * patience)
        if qty > rest:
            m.market(self.name, self.side, qty - rest)
        if rest:
            self.post(m, rest, self.inside)
        self.rested, self.before = rest, self.left(m)
