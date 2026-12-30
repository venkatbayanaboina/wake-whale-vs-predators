"""The background crowd. None of these know that a large order exists."""
from agents.base import Agent
from config import volume_curve
from market.book import BUY, SELL


class MarketMaker(Agent):
    """Quotes both sides and treats one-sided flow as information, so
    persistent buying lifts its price and persistent selling lowers it. Lots
    other people leave waiting near the best price count too, for less. Flow it
    already expected counts for less: only the surprise is fully news."""

    def __init__(self, i, cfg):
        super().__init__(f"maker{i}")
        self.every, self.offset = cfg.maker_every, i % cfg.maker_every

    def start(self, m):
        super().start(m)
        m.quoters.add(self.name)
        self.shown = m.shown
        self.belief, self.read, self.spread, self.usual = m.mid, 0, 0.0, 0.0
        self.impact = m.cfg.maker_impact * self.rng.uniform(0.8, 1.2)

    def act(self, m):
        c = m.cfg
        flow = sum(p.side * p.qty for p in m.tape[self.read:])
        self.read = len(m.tape)
        flow += c.waiting_weight * (m.shown - self.shown)
        self.shown = m.shown
        surprise = flow - c.maker_foresight * self.usual
        self.usual = 0.8 * self.usual + 0.2 * flow
        self.belief += self.impact * surprise + c.maker_pull * (m.mid - self.belief)
        self.spread = 0.93 * self.spread + 0.07 * abs(flow)
        m.cancel_all(self.name)
        centre = self.belief - c.maker_skew * m.accounts[self.name].inventory
        half = 1.0 + 0.06 * self.spread + self.rng.random() * 0.8
        for level in range(c.maker_levels):
            size = c.maker_size + 2 * level + self.rng.randrange(4)
            m.limit(self.name, BUY, int(centre - half - 1.6 * level), size)
            m.limit(self.name, SELL, int(centre + half + 1.6 * level) + 1, size)


class NoiseTraders(Agent):
    """People trading for their own reasons."""

    def __init__(self):
        super().__init__("noise")

    def act(self, m):
        rng, c = self.rng, m.cfg
        rate = c.noise_rate * volume_curve(m.tick / c.ticks)
        for _ in range(4):
            # Draw everything every time, so luck never depends on the market.
            arrives, side, size = rng.random(), rng.choice((BUY, SELL)), rng.expovariate(0.28)
            passive, away = rng.random() < 0.25, rng.randrange(1, 5)
            if arrives >= rate / 4:
                continue
            qty = min(30, 1 + int(size))
            if passive:
                m.limit(self.name, side, m.mid - side * away, qty)
            else:
                m.market(self.name, side, qty)
        if m.tick % 50 == 0:
            m.cancel_all(self.name)


class ValueInvestors(Agent):
    """Trade when price strays from their own noisy estimate of fair value."""

    def __init__(self):
        super().__init__("value")

    def start(self, m):
        super().start(m)
        self.error, self.learned, self.read, self.own = 0.0, 0.0, 0, 0
        self.shown = m.shown

    def act(self, m):
        c, rng = m.cfg, self.rng
        self.error = 0.98 * self.error + rng.gauss(0, 0.8)
        # Other people's trades may reveal news; their own do not. So may lots
        # left waiting near the best price, for less.
        others = sum(p.side * p.qty for p in m.tape[self.read:]) - self.own
        others += c.waiting_weight * (m.shown - self.shown)
        self.shown = m.shown
        self.learned += c.value_impact * others
        self.read, self.own = len(m.tape), 0
        luck = rng.random()
        gap = m.fair[m.tick] + self.error + self.learned - m.mid
        if abs(gap) > c.value_threshold and luck < 0.6:
            side = BUY if gap > 0 else SELL
            self.own = side * m.market(self.name, side, min(25, 1 + int(abs(gap) * 0.9)))


class MomentumTraders(Agent):
    """Chase recent moves, then get out."""

    every = 4

    def __init__(self):
        super().__init__("momentum")

    def act(self, m):
        c, held = m.cfg, m.accounts[self.name].inventory
        if len(m.mids) <= c.momentum_window:
            return
        move = m.mid - m.mids[-c.momentum_window]
        if abs(move) > c.momentum_trigger:
            side = BUY if move > 0 else SELL
            if side * held < 80:
                m.market(self.name, side, 8)
        elif held:
            m.market(self.name, SELL if held > 0 else BUY, min(5, abs(held)))


def crowd(cfg):
    return [MarketMaker(i, cfg) for i in range(cfg.makers)] + [
        NoiseTraders(), ValueInvestors(), MomentumTraders()]
