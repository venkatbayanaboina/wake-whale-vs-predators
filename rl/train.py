"""Four training stages, in this order, three separate runs of each.

    python3.12 rl/train.py predator1 RUN   predators learn to hunt rule-based whales
    python3.12 rl/train.py whale1 RUN      whale learns against round 1 predators
    python3.12 rl/train.py predator2 RUN   predators learn to hunt those whales
    python3.12 rl/train.py whale2 RUN      whale learns against both generations

Whales are scored on trading cost alone and predators on their own profit
alone. Run 3 of each predator generation is never shown to any whale, so the
final evaluation has opponents the whale has not met.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import Config
from evaluation.runner import build
from rl.evolve import evolve
from rl.whale import SIZE as WHALE_SIZE

RESULTS = Path(__file__).resolve().parent.parent / "results"
# Rough cost of even slices at each size, so big blocks do not drown small ones.
SCALE = {0.05: 6.5, 0.10: 11.0, 0.20: 24.0}
STAGES = {"predator1": (30, 1_000_000), "whale1": (25, 2_000_000),
          "predator2": (15, 3_000_000), "whale2": (15, 4_000_000)}
# Round 1 predators start from the scripted predator's idea, lean the way of
# one-sided flow, repeated sizes and waiting lots, and learn everything else. Starting from
# nothing they lost so much at first that they learned never to trade
# (results/v1/attempts), although there is profit to be found.
IDEA = [0, 0.3, 1, 1, 0, 0, 0, 0, 0.3, -3, 0, 0.3, 1, 1, 0, 0, 1]
LESSONS = 10        # early generations with only big blocks and quiet days


def load(kind, run):
    return json.loads((RESULTS / kind / f"run-{run}.json").read_text())


def best(kind):
    return max((load(kind, r) for r in (1, 2, 3)), key=lambda r: r["validation"])


def play_whale(job):
    """Minus the cost, with price moves nobody could foresee taken out."""
    (seed, size, hunters), learner, _ = job
    m = build(seed, learner, hunters, replace(Config(), mandate=size))
    whale, fair, luck = m.execution, m.fair, 0.0

    def watch(m):
        nonlocal luck
        if m.tick + 1 < len(fair):
            luck += whale.side * whale.left(m) * (fair[m.tick + 1] - fair[m.tick])

    m.run(watch)
    return -(whale.shortfall(m) - 1e4 * luck / (whale.total * whale.arrival)) / SCALE[size]


def play_predator(job):
    (seed, size, prey), learner, others = job
    m = build(seed, prey, [learner, others, others], replace(Config(), mandate=size))
    mine, fair, luck = m.accounts["predator0"], m.fair, 0.0

    def watch(m):
        nonlocal luck
        if mine.inventory and m.tick + 1 < len(fair):
            luck += mine.inventory * (fair[m.tick + 1] - fair[m.tick])

    m.run(watch)
    return m.equity("predator0") - luck


def predator_days(g):
    """A sixth of the days have no block at all, so false alarms cost money."""
    if g <= LESSONS:
        return [(0.20, None)] * 4 + [(0.20, "twap")] * 14 + [(0.20, "random")] * 6
    return [(0.05, None)] * 4 + [(z, s) for s in ("twap", "random")
                                 for z in (0.05,) * 3 + (0.10,) * 3 + (0.20,) * 4]


def setting(stage):
    """(play, starting weights, the mix of days, folder) for a stage."""
    if stage == "predator1":
        return play_predator, IDEA, predator_days(LESSONS + 1), "predators"
    sizes = (0.05, 0.10, 0.20)
    team = {k: [[load(k, r)["weights"]] * 3 for r in (1, 2)]
            for k in ("predators", "predators2") if (RESULTS / k / "run-2.json").exists()}
    if stage == "whale1":
        mix = [False, False, True] + team["predators"] * 2 + [False]
        return play_whale, [0.0] * WHALE_SIZE, [(z, h) for h in mix for z in sizes], "whales"
    if stage == "whale2":
        mix = [False, False, True] + team["predators"] + team["predators2"] + [team["predators2"][0]]
        return play_whale, best("whales")["weights"], [(z, h) for h in mix for z in sizes], "whales2"
    prey = [None, "twap", "random", "patient"] + [load("whales", r)["weights"] for r in (1, 2, 3)] + [
        best("whales")["weights"]]
    return play_predator, best("predators")["weights"], [(z, p) for p in prey for z in sizes], "predators2"


def train(stage, run, generations=None, processes=2):
    default, base = STAGES[stage]
    play, start, mix, folder = setting(stage)
    today = predator_days if stage == "predator1" else lambda g: mix
    evolve(f"{stage}/{run}", start, play,
           lambda g: [(base + run * 100_000 + g * 100 + i, *d) for i, d in enumerate(today(g))],
           [(61_000 + i, *mix[i % len(mix)]) for i in range(72)],
           RESULTS / folder / f"run-{run}.json", generations or default, processes, {"run": run})


if __name__ == "__main__":
    train(sys.argv[1], *(int(x) for x in sys.argv[2:]))
