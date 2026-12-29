import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evaluation.crashes import crashes
from evaluation.detector import auc, detect


class Detector(unittest.TestCase):
    def test_auc(self):
        self.assertEqual(auc([3, 4], [1, 2]), 1.0)
        self.assertEqual(auc([1, 2], [3, 4]), 0.0)
        self.assertEqual(auc([1, 1], [1, 1]), 0.5)

    def rows(self, n, strength, rng):
        out = []
        for _ in range(n):
            s = rng.choice((-1, 1)) if strength else 0
            out.append(([rng.gauss(s * strength, 1) for _ in range(5)], rng.gauss(1, 0.1), s))
        return out

    def test_finds_a_real_footprint_and_not_a_missing_one(self):
        rng = random.Random(1)
        quiet = self.rows(300, 0, rng)
        found, side = detect(self.rows(300, 3, rng), quiet)
        self.assertGreater(found, 0.95)
        self.assertGreater(side, 0.95)
        same = [(a, b, rng.choice((-1, 1))) for a, b, _ in self.rows(300, 0, rng)]
        self.assertAlmostEqual(detect(same, quiet)[0], 0.5, delta=0.12)


class Crashes(unittest.TestCase):
    def test_needs_both_a_fall_and_a_recovery(self):
        flat = [0.0] * 300
        fall = flat + [-10.0 * i for i in range(1, 11)]
        self.assertEqual(crashes(flat * 3, 5), 0)
        self.assertEqual(crashes(fall + [-100.0] * 400, 5), 0)
        self.assertEqual(crashes(fall + [-100 + 5.0 * i for i in range(20)] + [0.0] * 400, 5), 1)


if __name__ == "__main__":
    unittest.main()
