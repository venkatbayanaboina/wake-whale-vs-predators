"""Flash crashes: a move far beyond normal inside a short window, at least half
of it undone soon after. Counts moves in both directions. These are properties
of this simulator, not of real markets."""
import math

from evaluation.runner import build

WINDOW, RECOVERY, MULTIPLE = 60, 120, 5.0


def typical_move(paths):
    moves = [p[i] - p[i - WINDOW] for p in paths for i in range(WINDOW, len(p), WINDOW)]
    return math.sqrt(sum(x * x for x in moves) / len(moves))


def crashes(path, normal):
    found, i = 0, WINDOW
    while i < len(path):
        move = path[i] - path[i - WINDOW]
        if abs(move) > MULTIPLE * normal:
            sign, end = (1 if move > 0 else -1), i
            while end + 1 < min(len(path), i + WINDOW) and sign * (path[end + 1] - path[end]) >= 0:
                end += 1
            after = path[end:end + RECOVERY]
            back = max(sign * (path[end] - x) for x in after)
            if back >= abs(path[end] - path[i - WINDOW]) / 2:
                found += 1
            i = end + WINDOW
        i += 1
    return found


def path(job):
    seed, strategy, predators, cfg = job
    return build(seed, strategy, predators, cfg).run().mids
