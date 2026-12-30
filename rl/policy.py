"""A predator whose behaviour is learned. It sees only the public tape and
book, plus its own inventory.

The policy is small on purpose, 17 numbers:

    lean    = tanh(sum of LEAN weights x signed clues)     which way, how much
    trust   = sigmoid(sum of TRUST weights x unsigned clues)
    target  = limit x lean x trust                          lots to hold

It trades towards the target when it is more than `band` lots away. Signed
clues flip with the side of the market, so buyers and sellers are hunted alike.
Memory comes from clues measured over short, long and whole-day windows.
"""
import math

from agents.predators import Predator
from market.book import BUY, SELL

LEAN = ("flow, 100 ticks", "flow, 400 ticks", "flow, all day", "repeated sizes",
        "price move, 100 ticks", "price move, all day", "book imbalance", "own position",
        "lots left waiting, 400 ticks")
TRUST = ("always", "time of day", "flow strength, 400 ticks", "flow strength, all day",
         "repeat strength", "time of day, squared",
         "strength of lots left waiting")
SIZE = len(LEAN) + len(TRUST) + 1


def _sigmoid(x):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


class LearnedPredator(Predator):
    def __init__(self, i, cfg, weights):
        super().__init__(i, cfg)
        if len(weights) != SIZE:
            raise ValueError(f"expected {SIZE} weights, got {len(weights)}")
        self.patience = 1.0
        self.lean, self.trust = weights[:len(LEAN)], weights[len(LEAN):-1]
        self.band = 2 + 12 * _sigmoid(weights[-1])

    def start(self, m):
        super().start(m)
        self.nets, self.squares, self.net_all, self.square_all = [0], [0], 0, 0
        self.shown = [m.shown]
        self.repeat, self.opening, self.target = 0.0, m.cfg.open_price, 0

    def _flow(self, ticks):
        back = max(0, len(self.nets) - 1 - ticks // self.every)
        return (self.nets[-1] - self.nets[back]) / math.sqrt(
            max(400, self.squares[-1] - self.squares[back]))

    def _clues(self, m):
        for p in m.tape[self.read:]:
            self.net_all += p.side * p.qty
            self.square_all += p.qty * p.qty
        self.nets.append(self.net_all)
        self.squares.append(self.square_all)
        self.shown.append(m.shown)
        self._update(m)
        self.repeat += 0.15 * (self._repeats() - self.repeat)
        mid, mids = m.mid, m.mids
        before = mids[-100] if len(mids) >= 100 else self.opening
        bids = sum(q for _, q in m.book.depth(BUY))
        asks = sum(q for _, q in m.book.depth(SELL))
        held = m.accounts[self.name].inventory / m.cfg.predator_limit
        f100, f400, day = self._flow(100), self._flow(400), self._flow(m.cfg.ticks)
        waiting = (self.shown[-1] - self.shown[max(0, len(self.shown) - 1 - 400 // self.every)]) / 200
        signed = (f100 / 2, f400 / 2, day / 2, self.repeat / 2, (mid - before) / 15,
                  (mid - self.opening) / 40, (bids - asks) / max(1, bids + asks), held, waiting)
        t = m.tick / m.cfg.ticks
        return signed, (1.0, t, abs(f400) / 2, abs(day) / 2, abs(self.repeat) / 2, t * t,
                        abs(waiting))

    def act(self, m):
        signed, plain = self._clues(m)
        lean = math.tanh(sum(w * x for w, x in zip(self.lean, signed)))
        trust = _sigmoid(sum(w * x for w, x in zip(self.trust, plain)))
        self.suspicion = lean * trust        # -1..1, for replays
        held = m.accounts[self.name].inventory
        if m.tick > m.cfg.ticks - 60:
            self.target = 0
        elif abs(m.cfg.predator_limit * lean * trust - held) > self.band:
            self.target = round(m.cfg.predator_limit * lean * trust)
        gap = self.target - held
        if gap:
            m.market(self.name, BUY if gap > 0 else SELL, min(5, abs(gap)))
