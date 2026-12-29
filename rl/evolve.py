"""The learning method both sides share: evolution strategies, a form of
policy-search reinforcement learning. Standard library only.

Each generation tries random variations of the current policy in mirrored
pairs, all on the same new market days, then moves towards what scored better.
"""
import json
import math
import random
import time
from multiprocessing import Pool
from statistics import fmean

PAIRS, SPREAD, STEP = 12, 0.4, 0.18


def ranks(values):
    """Scores as evenly spaced ranks from -0.5 to 0.5, so no single day
    dominates. Equal scores share a rank, so a tie teaches nothing."""
    place = {}
    for i, v in enumerate(sorted(values)):
        place.setdefault(v, []).append(i)
    return [fmean(place[v]) / (len(values) - 1) - 0.5 for v in values]


def save(out, result, must):
    """Never leaves a half-written file. A full disk only stops the last save,
    which waits up to ten minutes for room."""
    for _ in range(60 if must else 1):
        try:
            draft = out.with_suffix(".part")
            draft.write_text(json.dumps(result, indent=1))
            draft.replace(out)
            return
        except OSError:
            if must:
                time.sleep(10)
    if must:
        raise OSError(f"could not save {out}")


def evolve(name, start, play, days, checks, out, generations, processes, about=None):
    """`play((day, tried weights, current weights))` returns a score, higher is
    better. `days(g)` gives generation g's days; `checks` choose the winner."""
    rng, theta = random.Random(name), list(start)
    size, began = len(theta), time.time()
    first, second, history = [0.0] * size, [0.0] * size, []
    best, chosen = -math.inf, None
    out.parent.mkdir(parents=True, exist_ok=True)
    with Pool(processes) as pool:
        for g in range(1, generations + 1):
            today = days(g)
            noise = [[rng.gauss(0, 1) for _ in theta] for _ in range(PAIRS)]
            tries = [[t + sign * SPREAD * n for t, n in zip(theta, e)]
                     for e in noise for sign in (1, -1)]
            frozen, n = tuple(theta), len(today)
            got = pool.map(play, [(d, w, frozen) for w in tries for d in today], chunksize=6)
            totals = [fmean(got[i * n:(i + 1) * n]) for i in range(len(tries))]
            score = ranks(totals)
            for j in range(size):
                slope = sum((score[2 * i] - score[2 * i + 1]) * noise[i][j]
                            for i in range(PAIRS)) / PAIRS
                first[j] = 0.85 * first[j] + 0.15 * slope
                second[j] = 0.98 * second[j] + 0.02 * slope * slope
                theta[j] += STEP * (first[j] / (1 - 0.85 ** g)) / (
                    math.sqrt(second[j] / (1 - 0.98 ** g)) + 1e-3)
            line = {"generation": g, "tried": round(fmean(totals), 4)}
            if g % 5 == 0 or g == 1:
                now = tuple(theta)
                line["validation"] = round(fmean(
                    pool.map(play, [(d, now, now) for d in checks], chunksize=6)), 4)
                if line["validation"] > best:
                    best, chosen = line["validation"], [round(t, 4) for t in theta]
            history.append(line)
            save(out, {**(about or {}), "validation": best, "weights": chosen,
                       "history": history}, must=g == generations)
            try:
                print(line, f"{time.time() - began:.0f}s", flush=True)
            except OSError:
                pass
