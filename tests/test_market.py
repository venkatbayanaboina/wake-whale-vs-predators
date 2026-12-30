import random
import sys
import unittest
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import Config
from evaluation.runner import build
from market.book import BUY, SELL, Book
from market.session import Session


class BookTests(unittest.TestCase):
    def test_price_then_time_priority(self):
        b = Book()
        b.submit("a", SELL, 101, 5, 0)
        b.submit("b", SELL, 100, 5, 1)
        b.submit("c", SELL, 100, 5, 2)
        _, fills, _ = b.submit("x", BUY, 101, 12, 3)
        self.assertEqual([(h.owner, p, n) for h, p, n in fills],
                         [("b", 100, 5), ("c", 100, 5), ("a", 101, 2)])
        self.assertEqual(b.depth(SELL), [(101, 3)])

    def test_partial_fill_rests_and_cancels(self):
        b = Book()
        b.submit("a", SELL, 100, 3, 0)
        order, _, _ = b.submit("x", BUY, 100, 10, 1)
        self.assertEqual(b.depth(BUY), [(100, 7)])
        b.cancel(order.id)
        self.assertEqual((b.depth(BUY), b.best(BUY)), ([], None))

    def test_market_remainder_never_rests(self):
        b = Book()
        b.submit("a", SELL, 100, 3, 0)
        b.submit("x", BUY, 100, 10, 1, rest=False)
        self.assertIsNone(b.best(BUY))

    def test_no_self_trade(self):
        b = Book()
        b.submit("a", SELL, 100, 3, 0)
        b.submit("b", SELL, 100, 3, 0)
        _, fills, dropped = b.submit("a", BUY, 100, 3, 1)
        self.assertEqual([h.owner for h, _, _ in fills], ["b"])
        self.assertEqual(len(dropped), 1)

    def test_random_stream_never_crosses_or_loses_lots(self):
        rng, b, sent = random.Random(1), Book(), 0
        filled = cancelled = 0
        for t in range(5000):
            if rng.random() < 0.3 and b.orders:
                cancelled += b.cancel(rng.choice(list(b.orders))).left
            else:
                q = rng.randrange(1, 20)
                sent += q
                _, fills, dropped = b.submit(rng.randrange(5), rng.choice((BUY, SELL)),
                                             100 + rng.randrange(-8, 9), q, t)
                filled += 2 * sum(n for _, _, n in fills)
                cancelled += sum(o.left for o in dropped)
            bid, ask = b.best(BUY), b.best(SELL)
            self.assertTrue(bid is None or ask is None or bid < ask)
        self.assertEqual(sent, filled + cancelled + sum(o.left for o in b.orders.values()))


class GateTests(unittest.TestCase):
    def setUp(self):
        self.m = Session()
        self.m.gate.mandates["e"] = (SELL, 10)
        self.m.gate.min_rest["e"] = 5

    def test_execution_cannot_trade_or_quote_the_other_way(self):
        self.m.limit("maker", SELL, 101, 50)
        self.assertEqual(self.m.market("e", BUY, 5), 0)
        self.m.limit("e", BUY, 90, 5)
        self.assertEqual(self.m.resting("e", BUY), 0)

    def test_execution_cannot_show_more_than_it_has_left(self):
        self.m.limit("e", SELL, 105, 8)
        self.m.limit("e", SELL, 106, 8)
        self.assertEqual(self.m.resting("e", SELL), 10)

    def test_orders_cannot_be_pulled_early(self):
        self.m.limit("e", SELL, 105, 8)
        self.m.tick = 4
        self.m.cancel_all("e")
        self.assertEqual(self.m.resting("e", SELL), 8)
        self.m.tick = 5
        self.m.cancel_all("e")
        self.assertEqual(self.m.resting("e", SELL), 0)

    def test_inventory_limit(self):
        self.m.gate.limits["p"] = 6
        self.m.limit("maker", SELL, 101, 50)
        self.assertEqual(self.m.market("p", BUY, 50), 6)


class SessionTests(unittest.TestCase):
    def test_conservation_and_completion(self):
        for strategy in ("twap", "random", "panic", "immediate"):
            for seed in (1, 2):
                m = build(seed, strategy, True).run()
                self.assertEqual(sum(a.inventory for a in m.accounts.values()), 0)
                self.assertEqual(sum(a.cash for a in m.accounts.values()), 0)
                self.assertEqual(m.execution.left(m), 0)
                for p in m.predators:
                    self.assertEqual(m.accounts[p.name].inventory, 0)
                held = defaultdict(int)
                for _, taker, maker, side, _, n in m.fills:
                    held[taker] += side * n
                    held[maker] -= side * n
                self.assertTrue(all(held[k] == a.inventory for k, a in m.accounts.items()))

    def test_replay_is_identical(self):
        a, b = (build(7, "random", True, log=True).run() for _ in range(2))
        self.assertEqual(a.log, b.log)

    def test_public_tape_has_no_names(self):
        m = build(3, "twap", True).run()
        self.assertEqual(m.tape[0]._fields, ("tick", "side", "qty", "price"))


class WaitingOrders(unittest.TestCase):
    def test_waiting_lots_are_noticed_and_taken_back_when_pulled(self):
        m = build(3)
        m.quoters.add("quoter")
        m.limit("quoter", BUY, 9990, 5)
        m.limit("quoter", SELL, 10010, 5)
        self.assertEqual(m.shown, 0)                 # two-sided quotes are not news
        m.limit("x", BUY, 9991, 40)
        self.assertEqual(m.shown, 40)
        m.limit("x", BUY, 9980, 40)                  # too deep to matter
        self.assertEqual(m.shown, 40)
        m.market("y", SELL, 10)                      # trades carry their own news
        self.assertEqual(m.shown, 40)
        m.cancel_all("x")
        self.assertEqual(m.shown, 10)

    def test_a_waiting_buyer_lifts_the_price_only_if_noticed(self):
        def lift(weight):
            def end(probe, seed):
                m = build(seed, cfg=replace(Config(), ticks=500, waiting_weight=weight))
                m.run(lambda m: probe and m.tick % 10 == 0
                      and m.limit("probe", BUY, m.book.best(BUY), 15))
                return m.mid
            return sum(end(True, s) - end(False, s) for s in range(20)) / 20
        self.assertGreater(lift(0.25), lift(0.0) + 1)


if __name__ == "__main__":
    unittest.main()
