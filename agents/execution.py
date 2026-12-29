"""Rule-based ways to trade a large block. These are the baselines RL must beat."""
import math

from agents.base import Agent
from config import volume_curve


class Execution(Agent):
    """Trades towards a schedule: the fraction that should be done by time x."""

    def __init__(self, side, cfg):
        super().__init__("execution")
        self.side, self.total, self.every = side, cfg.mandate_lots, cfg.exec_every
        self.decisions = cfg.ticks // cfg.exec_every

    def start(self, m):
        super().start(m)
        m.gate.mandates[self.name] = (self.side, self.total)
        m.gate.min_rest[self.name] = self.every
        self.arrival, self.swept = None, 0
        self.prepare(m)

    def prepare(self, m):
        pass

    def left(self, m):
        return self.total - abs(m.accounts[self.name].inventory)

    def schedule(self, x):
        return x

    def slice(self, m, step):
        due = round(self.total * self.schedule((step + 1) / self.decisions))
        return due - (self.total - self.left(m))

    def act(self, m):
        if self.arrival is None:
            self.arrival = m.mid
        qty = min(self.left(m), self.slice(m, m.tick // self.every))
        if qty > 0:
            m.market(self.name, self.side, qty)

    def post(self, m, qty, inside):
        """Rest an order at the best price, or a share of the spread better."""
        own, other = m.book.best(self.side), m.book.best(-self.side)
        if own is None or other is None:
            return
        better = min(int((abs(other - own)) * inside), abs(other - own) - 1)
        m.limit(self.name, self.side, own + self.side * max(0, better), qty)

    def close(self, m):
        """Whatever is left is traded at the real prices in the book."""
        self.swept = self.left(m)
        while self.left(m) and m.market(self.name, self.side, self.left(m)):
            pass

    def shortfall(self, m):
        """Cost against the arrival price, in basis points, including fees."""
        a = m.accounts[self.name]
        done = abs(a.inventory)
        cost = -a.cash - self.side * done * self.arrival + m.cfg.fee * a.taken
        # Lots the book could not absorb are charged at the full collar.
        cost += (self.total - done) * (abs(m.mid - self.arrival) + m.cfg.collar)
        return 1e4 * cost / (self.total * self.arrival)


class Twap(Execution):
    """Even slices at even intervals."""


class RandomTwap(Execution):
    """The same average pace with random sizes and random pauses."""

    def prepare(self, m):
        w = [self.rng.expovariate(1) if self.rng.random() < 0.6 else 0.0
             for _ in range(self.decisions)]
        total, run, self.path = sum(w), 0.0, []
        for x in w:
            run += x
            self.path.append(run / total)

    def schedule(self, x):
        return self.path[min(self.decisions, round(x * self.decisions)) - 1]


class Vwap(Execution):
    """Follows the usual time-of-day volume curve."""

    def prepare(self, m):
        w = [volume_curve(i / self.decisions) for i in range(self.decisions)]
        run, self.path = 0.0, []
        for x in w:
            run += x
            self.path.append(run / sum(w))

    schedule = RandomTwap.schedule


class AlmgrenChriss(Execution):
    """Front-loaded, trading extra impact for less exposure to price risk."""

    kappa = 2.0

    def schedule(self, x):
        return 1 - math.sinh(self.kappa * (1 - x)) / math.sinh(self.kappa)


class Immediate(Execution):
    """Everything in the first few decisions."""

    def schedule(self, x):
        return min(1.0, x * self.decisions / 5)


class LastMinute(Execution):
    """Waits, then has to dump the block just before the close."""

    def schedule(self, x):
        return max(0.0, (x - 0.9) / 0.1)


class ShareOfVolume(Execution):
    """Trades a fixed share of whatever everyone else trades."""

    def prepare(self, m):
        self.read, self.seen = 0, 0

    def slice(self, m, step):
        self.seen += sum(p.qty for p in m.tape[self.read:])
        self.read = len(m.tape)
        done = self.total - self.left(m)
        return round(m.cfg.mandate * (self.seen - done)) - done


class PatientTwap(Execution):
    """Even slices rested in the book, crossing the spread only when behind.

    Nothing here is learned. It shows how much of any gain comes simply from
    using resting orders.
    """

    def act(self, m):
        if self.arrival is None:
            self.arrival = m.mid
        m.cancel_all(self.name)
        step = m.tick // self.every
        behind, even = self.slice(m, step), self.total / self.decisions
        late = behind if step == self.decisions - 1 else int(behind - 4 * even)
        if late > 0:
            m.market(self.name, self.side, min(self.left(m), late))
            behind -= late
        if behind > 0:
            self.post(m, min(self.left(m), behind), 0.3)


STRATEGIES = {"twap": Twap, "random": RandomTwap, "vwap": Vwap,
              "almgren": AlmgrenChriss, "immediate": Immediate, "panic": LastMinute,
              "volume": ShareOfVolume, "patient": PatientTwap}
