"""One trading session: clock, accounts, public tape and event log."""
import random
from collections import defaultdict, namedtuple

from config import Config
from market.book import BUY, SELL, Book
from market.gate import Gate

# What everyone can see. One print per aggressive order, with no names.
Print = namedtuple("Print", "tick side qty price")


class Account:
    __slots__ = ("inventory", "cash", "taken")

    def __init__(self):
        self.inventory = self.cash = self.taken = 0


class Session:
    def __init__(self, cfg=None, seed=0, log=False):
        self.cfg = cfg or Config()
        self.seed = seed
        self.tick = 0
        self.book = Book()
        self.gate = Gate()
        self.accounts = defaultdict(Account)
        self.tape = []
        self.mids = []
        self.shown = 0                  # signed lots others can see waiting to trade
        self.quoters = set()            # two-sided quoters, whose orders carry no news
        self._news = set()              # ids of resting orders counted in `shown`
        self.fills = []                 # (tick, taker, maker, side, price, qty)
        self.log = [] if log else None
        self.agents = []
        self._own = defaultdict(dict)   # owner -> {order id: Order}
        self._mid = float(self.cfg.open_price)
        self.fair = self._fair_path()

    def stream(self, name):
        """A private random stream, so one agent never disturbs another's luck."""
        return random.Random(f"{self.seed}/{name}")

    def _fair_path(self):
        c, rng = self.cfg, self.stream("fair")
        value, busy, path = float(c.open_price), 0, []
        for _ in range(c.ticks):
            if rng.random() < c.regime_switch:
                busy = 1 - busy
            value += rng.gauss(0, c.fair_sigma[busy])
            if rng.random() < c.jump_prob:
                value += rng.gauss(0, c.jump_size)
            path.append(value)
        return path

    # -- public data ------------------------------------------------------
    @property
    def mid(self):
        bid, ask = self.book.best(BUY), self.book.best(SELL)
        if bid is not None and ask is not None:
            self._mid = (bid + ask) / 2
        return self._mid

    # -- trading ----------------------------------------------------------
    def resting(self, owner, side):
        return sum(o.left for o in self._own[owner].values() if o.side == side)

    def limit(self, owner, side, price, qty):
        return self._send(owner, side, int(price), qty, True)

    def market(self, owner, side, qty):
        best = self.book.best(-side)
        if best is None:
            return 0
        return self._send(owner, side, best + side * self.cfg.collar, qty, False)

    def cancel_all(self, owner):
        for order in list(self._own[owner].values()):
            if self.gate.may_cancel(order, self.tick):
                self._drop(self.book.cancel(order.id))

    def _drop(self, order):
        self._own[order.owner].pop(order.id, None)
        if order.id in self._news:       # pulled orders take their news back
            self._news.remove(order.id)
            self.shown -= order.side * order.left
        if self.log is not None:
            self.log.append(("cancel", self.tick, order.id, order.left))

    def _send(self, owner, side, price, qty, rest):
        account = self.accounts[owner]
        qty = int(qty)
        if self.gate.watches(owner):
            qty = self.gate.allowed(owner, side, qty, account.inventory,
                                    self.resting(owner, side))
        if qty <= 0:
            return 0
        order, fills, dropped = self.book.submit(owner, side, price, qty, self.tick, rest)
        if self.log is not None:
            self.log.append(("order", self.tick, order.id, owner, side, price, qty, rest))
        for d in dropped:
            self._drop(d)
        done = value = 0
        for head, at, n in fills:
            other = self.accounts[head.owner]
            account.inventory += side * n
            account.cash -= side * n * at
            other.inventory -= side * n
            other.cash += side * n * at
            done += n
            value += n * at
            self.fills.append((self.tick, owner, head.owner, side, at, n))
            if self.log is not None:
                self.log.append(("trade", self.tick, order.id, head.id, at, n))
            if not head.left:
                self._own[head.owner].pop(head.id, None)
                self._news.discard(head.id)
        if done:
            account.taken += done
            self.tape.append(Print(self.tick, side, done, value / done))
        if rest and order.left:
            self._own[owner][order.id] = order
            if (owner not in self.quoters
                    and side * (self.book.best(side) - price) <= self.cfg.near_best):
                self._news.add(order.id)
                self.shown += side * order.left
        elif order.left and self.log is not None:
            self.log.append(("cancel", self.tick, order.id, order.left))
        return done

    def equity(self, owner):
        a = self.accounts[owner]
        return a.cash + a.inventory * self.mid - self.cfg.fee * a.taken

    # -- clock --------------------------------------------------------------
    def run(self, on_tick=None):
        for agent in self.agents:
            agent.start(self)
        for self.tick in range(self.cfg.ticks):
            due = [a for a in self.agents if (self.tick - a.offset) % a.every == 0]
            # Same-tick arrival order is random, drawn from each agent's stream.
            for _, _, agent in sorted((a.order_rng.random(), a.name, a) for a in due):
                agent.act(self)
            self.mids.append(self.mid)
            if on_tick:
                on_tick(self)
        for agent in self.agents:
            agent.close(self)
        return self
