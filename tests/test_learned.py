import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import Config
from evaluation.runner import build
from market.book import BUY, SELL
from market.session import Session
from rl.policy import SIZE, LearnedPredator
from rl.evolve import ranks


class Learned(unittest.TestCase):
    def test_limits_and_flat_at_the_close(self):
        rng = random.Random(3)
        for seed in range(3):
            w = [rng.gauss(0, 2) for _ in range(SIZE)]
            m, worst = build(seed, "twap", [w, w, None]), [0]
            m.run(lambda m: worst.append(max(abs(m.accounts[p.name].inventory) for p in m.predators)))
            self.assertLessEqual(max(worst), m.cfg.predator_limit)
            self.assertEqual([m.accounts[p.name].inventory for p in m.predators], [0, 0, 0])
            self.assertEqual(sum(a.cash for a in m.accounts.values()), 0)

    def test_an_untrained_policy_does_nothing(self):
        m = build(1, "twap", [[0.0] * SIZE] * 3).run()
        self.assertEqual([m.accounts[p.name].taken for p in m.predators], [0, 0, 0])

    def test_clues_flip_with_the_side_of_the_market(self):
        def clues(side):
            m = Session(Config())
            a = LearnedPredator(0, m.cfg, [0.0] * SIZE)
            a.start(m)
            m.limit("maker", BUY, 9999 - (side < 0), 50)
            m.limit("maker", SELL, 10001 + (side > 0), 50)
            for m.tick in range(0, 300, 5):
                m.limit("maker", SELL, 10001 + (side > 0), 4)
                m.limit("maker", BUY, 9999 - (side < 0), 4)
                m.market("someone", side, 4)
                m.mids.append(m.mid)
                signed, plain = a._clues(m)
            return signed, plain

        (up, a), (down, b) = clues(BUY), clues(SELL)
        for x, y in zip(up, down):
            self.assertAlmostEqual(x, -y)
        self.assertEqual(a, b)

    def test_never_reads_hidden_information(self):
        """Behaviour must not change when hidden values are unreadable."""
        w = [random.Random(9).gauss(0, 1.5) for _ in range(SIZE)]
        m = build(4, "twap", [w, w, w])
        for p in m.predators:
            act = p.act

            def blind(market, act=act):
                fair, fills, run = market.fair, market.fills, market.execution
                market.fair = market.execution = None
                market.fills = []
                try:
                    act(market)
                finally:
                    fills += market.fills
                    market.fair, market.fills, market.execution = fair, fills, run
            p.act = blind
        other = build(4, "twap", [w, w, w]).run()
        self.assertEqual(m.run().mids, other.mids)

    def test_ranks(self):
        self.assertEqual(ranks([5, 1, 9]), [0.0, -0.5, 0.5])
        self.assertEqual(ranks([0, 0, 0]), [0.0, 0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
