import random
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agents.execution import STRATEGIES
from config import Config
from evaluation.runner import build
from market.book import BUY, SELL
from market.session import Session
from rl.whale import CLUES, SIZE, LearnedWhale


def policy(seed, scale=1.5):
    return [random.Random(seed).gauss(0, scale) for _ in range(SIZE)]


class Whale(unittest.TestCase):
    def test_always_finishes_exactly_and_money_adds_up(self):
        for seed in range(4):
            for size in (0.05, 0.20):
                m = build(seed, policy(seed), True, replace(Config(), mandate=size)).run()
                self.assertEqual(m.execution.left(m), 0)
                self.assertEqual(sum(a.cash for a in m.accounts.values()), 0)

    def test_never_shows_more_than_it_has_left(self):
        for s in ("patient", policy(5, 3)):
            m, bad = build(5, s), []

            def watch(m):
                own = m._own["execution"].values()
                if any(o.side != m.execution.side for o in own):
                    bad.append("wrong side")
                if sum(o.left for o in own) > m.execution.left(m):
                    bad.append("too much")

            m.run(watch)
            self.assertEqual(bad, [])

    def test_resting_orders_are_never_pulled_early(self):
        m = build(6, policy(6), log=True).run()
        placed = {e[2]: (e[1], e[7]) for e in m.log if e[0] == "order" and e[3] == "execution"}
        lived = [e[1] - placed[e[2]][0] for e in m.log
                 if e[0] == "cancel" and e[2] in placed and placed[e[2]][1]]
        self.assertTrue(lived)
        self.assertGreaterEqual(min(lived), m.cfg.exec_every)

    def test_never_reads_hidden_information(self):
        w, other = policy(9), build(4, policy(9)).run()
        m = build(4, w)
        act = m.execution.act

        def blind(market):
            fair, market.fair = market.fair, None
            try:
                act(market)
            finally:
                market.fair = fair
        m.execution.act = blind
        self.assertEqual(m.run().mids, other.mids)

    def test_clues_flip_with_the_side(self):
        def clues(side):
            m = Session(Config())
            a = LearnedWhale(side, m.cfg, [0.0] * SIZE)
            a.start(m)
            a.arrival = 10_000.0
            m.limit("maker", BUY, 9999 + 3 * side, 30 + 10 * side)
            m.limit("maker", SELL, 10001 + 3 * side, 30 - 10 * side)
            m.market("someone", side, 5)
            m.limit("maker", -side, 10000 + 4 * side, 5)
            return a._clues(m, 3)

        for x, y in zip(clues(BUY), clues(SELL)):
            self.assertAlmostEqual(x, y)
        self.assertEqual(len(clues(BUY)), len(CLUES))

    def test_every_baseline_completes(self):
        for s in STRATEGIES:
            m = build(2, s).run()
            self.assertEqual(m.execution.left(m), 0, s)


if __name__ == "__main__":
    unittest.main()
