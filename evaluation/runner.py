"""Run sessions and compare strategies over identical market days."""
import random
from statistics import fmean

from agents.crowd import crowd
from agents.execution import STRATEGIES
from agents.predators import Predator
from rl.policy import LearnedPredator
from rl.whale import LearnedWhale
from config import Config
from market.book import BUY, SELL
from market.session import Session


def build(seed, strategy=None, predators=False, cfg=None, log=False):
    """`predators` is False, True for the scripted ones, or a list with one
    entry per predator: learned weights, or None for a scripted one.
    `strategy` is a name from STRATEGIES, or a learned whale's weights."""
    cfg = cfg or Config()
    m = Session(cfg, seed, log)
    m.agents = crowd(cfg)
    side = SELL if m.stream("mandate").random() < 0.5 else BUY
    if not strategy:
        m.execution = None
    elif isinstance(strategy, str):
        m.execution = STRATEGIES[strategy](side, cfg)
    else:
        m.execution = LearnedWhale(side, cfg, strategy)
    if m.execution:
        m.agents.append(m.execution)
    if predators is True:
        predators = [None] * cfg.predators
    m.predators = [Predator(i, cfg) if w is None else LearnedPredator(i, cfg, w)
                   for i, w in enumerate(predators or [])]
    m.agents += m.predators
    return m


def score(job):
    """(seed, strategy, predators, cfg) -> plain numbers, safe across processes."""
    seed, strategy, predators, cfg = job
    m = build(seed, strategy, predators, cfg).run()
    return {
        "cost": m.execution.shortfall(m) if m.execution else None,
        "swept": m.execution.swept if m.execution else 0,
        "profit": sum(m.equity(p.name) for p in m.predators),
        "spotted": any(m.accounts[p.name].taken for p in m.predators),
        "volume": sum(p.qty for p in m.tape),
    }


def interval(values, rounds=2000):
    """Mean with a 95% bootstrap interval."""
    rng, n = random.Random(0), len(values)
    means = sorted(fmean(rng.choices(values, k=n)) for _ in range(rounds))
    return fmean(values), means[int(0.025 * rounds)], means[int(0.975 * rounds)]
