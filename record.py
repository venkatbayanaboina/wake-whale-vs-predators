"""Record real sessions for the websites: site/public/data and web/data.js.

The sites only play these back. They never invent a price, a fill or a result.
"""
import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from config import Config
from evaluation.runner import build
from rl.train import best
from market.book import BUY, SELL

STEP, BINS, WIDTH = 5, 6, 2
DAYS = [int(x) for x in sys.argv[1:]] or [8000, 8001, 8002, 8003]
SIZE = 0.20
STYLES = ("twap", "random", "patient", "whale", "panic")
HUNTERS = ("", "+", "*")        # none, scripted, learned
CFG = replace(Config(), mandate=SIZE)


def ladder(m, side):
    """Lots resting in 2-tick bins, moving away from the mid price."""
    out = [0] * BINS
    for price, lots in m.book.depth(side, 40):
        i = int(abs(price - m.mid) // WIDTH)
        if i < BINS:
            out[i] += lots
    return out


def one(job):
    seed, style, hunters = job
    strategy = best("whales2")["weights"] if style == "whale" else style
    predators = {"": False, "+": True, "*": [best("predators2")["weights"]] * 3}[hunters]
    f = {k: [] for k in ("mid", "spread", "bids", "asks", "buy", "sell",
                         "left", "hunters", "suspicion")}
    m = build(seed, strategy, predators, CFG)
    seen = 0

    def frame(m):
        nonlocal seen
        if (m.tick + 1) % STEP:
            return
        prints, seen = m.tape[seen:], len(m.tape)
        f["mid"].append(m.mid)
        f["spread"].append(m.book.best(SELL) - m.book.best(BUY))
        f["bids"].append(ladder(m, BUY))
        f["asks"].append(ladder(m, SELL))
        f["buy"].append(sum(p.qty for p in prints if p.side == BUY))
        f["sell"].append(sum(p.qty for p in prints if p.side == SELL))
        if m.execution:
            f["left"].append(m.execution.left(m))
        if predators:
            f["hunters"].append([m.accounts[p.name].inventory for p in m.predators])
            f["suspicion"].append([round(p.suspicion / p.patience, 2) for p in m.predators])

    m.run(frame)
    if not strategy:
        return {"mid": f["mid"]}
    fills = {}
    rested = 0
    for tick, taker, maker, _, price, n in m.fills:
        if "execution" in (taker, maker):
            rested += n * (maker == "execution")
            q, v = fills.get(tick, (0, 0))
            fills[tick] = (q + n, v + n * price)
    f["fills"] = [[t, q, round(v / q, 1)] for t, (q, v) in fills.items()]
    f.update(side=m.execution.side, total=m.execution.total, arrival=m.execution.arrival,
             scale=1 if hunters == "*" else CFG.predator_enter,
             rested=round(rested / m.execution.total, 3), cost=round(m.execution.shortfall(m), 2), swept=m.execution.swept,
             profit=round(sum(m.equity(p.name) for p in m.predators)))
    return {k: v for k, v in f.items() if v != []}


if __name__ == "__main__":
    jobs = [(d, None, "") for d in DAYS]
    jobs += [(d, s, p) for d in DAYS for s in STYLES for p in HUNTERS
             if s != "panic" or p != "*"]
    with Pool(4) as pool:
        rows = dict(zip(jobs, pool.map(one, jobs)))
    days = [{"seed": d, "quiet": rows[d, None, ""]["mid"],
             "runs": {s + p: rows[day, s, p] for day, s, p in jobs if day == d and s}}
            for d in DAYS]

    def only(styles, hunters):
        return [{**d, "runs": {s + p: d["runs"][s + p] for s in styles for p in hunters}}
                for d in days]

    here = Path(__file__).parent
    results = here / "results" / "phase1.json"
    data = {"ticks": CFG.ticks, "step": STEP, "binWidth": WIDTH, "size": SIZE,
            "enter": CFG.predator_enter, "leave": CFG.predator_leave,
            "limit": CFG.predator_limit, "days": only(("twap", "random", "panic"), ("", "+")),
            "results": json.loads(results.read_text())}
    out = here / "web" / "data.js"
    out.write_text("window.DATA=" + json.dumps(data, separators=(",", ":")) + ";\n")
    print(out, f"{out.stat().st_size / 1e3:.0f} KB")
    site = here / "site"
    for i, day in enumerate(only(STYLES[:4], HUNTERS)):
        (site / "public" / "data" / f"day-{i}.json").write_text(
            json.dumps(day, separators=(",", ":")))
    (site / "lib" / "results.json").write_text(json.dumps(
        {k: v for k, v in data.items() if k not in ("days", "results")}
        | {"days": len(days), "final": {p: json.loads((here / "results" / "final" / f"{p}.json").read_text())
                                        for p in ("cross", "early")},
           "hurts": json.loads((here / "results" / "phase2.json").read_text())["sizes"][-1]
           ["teams"]["run 1"]["added"]["twap"]}, indent=1))
    for d in days:
        print(d["seed"], {k: r["cost"] for k, r in d["runs"].items()})
