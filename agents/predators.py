"""Scripted predator. Sees only the public tape and book.

Two clues give a large order away: flow that stays one-sided, and the same
order size turning up on one side far more often than on the other.
"""
import math
from collections import Counter, deque

from agents.base import Agent
from market.book import BUY, SELL


class Predator(Agent):
    def __init__(self, i, cfg):
        super().__init__(f"predator{i}")
        self.every, self.offset = cfg.predator_every, i % cfg.predator_every
        self.patience = 1 + 0.15 * i     # they do not all move together

    def start(self, m):
        super().start(m)
        m.gate.limits[self.name] = m.cfg.predator_limit
        self.window = m.cfg.predator_window
        self.enter, self.leave = m.cfg.predator_enter, m.cfg.predator_leave
        self.recent, self.read = deque(), 0
        self.count, self.net, self.square = Counter(), 0, 0
        self.suspicion = 0.0             # signed: + thinks a buyer is there
        self.mine = Counter()

    def _update(self, m):
        for p in m.tape[self.read:]:
            self.recent.append(p)
            self._tally(p, 1)
        self.read = len(m.tape)
        while self.recent and self.recent[0].tick < m.tick - self.window:
            self._tally(self.recent.popleft(), -1)

    def _tally(self, p, sign):
        self.count[p.side, p.qty] += sign
        self.net += sign * p.side * p.qty
        self.square += sign * p.qty * p.qty

    def _evidence(self):
        if len(self.recent) < 100:
            return 0.0
        return self.net / math.sqrt(self.square) + self._repeats()

    def _repeats(self):
        """How lopsided the most suspicious order size is."""
        repeat = 0.0
        for qty in range(2, 31):
            b, s = self.count[BUY, qty], self.count[SELL, qty]
            if b + s >= 12:
                z = (b - s) / math.sqrt(b + s)
                if abs(z) > abs(repeat):
                    repeat = z
        # The largest of many z-scores is biased up, so discount it.
        return math.copysign(max(0.0, abs(repeat) - 1.5), repeat)

    def act(self, m):
        self._update(m)
        self.suspicion += 0.15 * (self._evidence() - self.suspicion)
        held, unit = m.accounts[self.name].inventory, m.cfg.predator_unit
        strength = abs(self.suspicion) / self.patience
        side = BUY if self.suspicion > 0 else SELL
        if m.tick > m.cfg.ticks - 60:
            target = 0
        elif strength > self.enter:
            target = side * min(m.cfg.predator_limit, unit * int(strength - self.enter + 1))
        elif strength < self.leave or held * side < 0:
            target = 0
        else:
            target = held
        gap = target - held
        if gap:
            m.market(self.name, BUY if gap > 0 else SELL, min(5, abs(gap)))

    def close(self, m):
        held = m.accounts[self.name].inventory
        while held and m.market(self.name, SELL if held > 0 else BUY, abs(held)):
            held = m.accounts[self.name].inventory
