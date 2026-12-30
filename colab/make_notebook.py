"""Packs the simulator into one notebook that needs nothing else.

    python3.12 colab/make_notebook.py        writes colab/train_wake.ipynb
"""
import base64
import io
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEEDED = ["config.py", "phase2.py", "final.py", *(
    str(p.relative_to(ROOT)) for d in ("market", "agents", "evaluation", "rl") for p in sorted((ROOT / d).glob("*.py")))]

INTRO = """# Wake: retrain the whale and its predators

**Runtime → Run all**, then keep this tab open. A GPU does not help; the normal CPU runtime is right.

1. Colab asks to connect Google Drive. That is only so finished work survives a disconnect: files go in a folder called `wake-results`. If you decline, everything still runs, but a disconnect loses the progress.
2. Step 2 measures the speed and prints an estimate of the total time.
3. If Colab disconnects, choose **Run all** again. Finished runs are skipped.
4. At the end it downloads `wake-results.zip`."""

SETUP = '''#@title 1. Set up
QUICK = False      # True: a short trial to see that everything works. Its results mean nothing.
USE_DRIVE = True   # keep finished work in your Google Drive

import base64, io, json, os, shutil, subprocess, sys, tarfile, time
from pathlib import Path

HOME = Path("wake-quick" if QUICK else "wake").resolve()
HOME.mkdir(exist_ok=True)
CODE = "@@CODE@@"
with tarfile.open(fileobj=io.BytesIO(base64.b64decode(CODE))) as t:
    t.extractall(HOME)

KEEP = None
if USE_DRIVE and not QUICK:
    try:
        from google.colab import drive
        drive.mount("/content/drive")
        KEEP = Path("/content/drive/MyDrive/wake-results")
        KEEP.mkdir(exist_ok=True)
        shutil.copytree(KEEP, HOME / "results", dirs_exist_ok=True)
    except Exception as problem:
        KEEP = None
        print("Going on without Google Drive:", problem)

def keep():
    """Copy finished work to Drive."""
    if KEEP:
        shutil.copytree(HOME / "results", KEEP, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.part"))

def run(*command):
    """Run a command, showing its output as it happens. Stops here if it fails."""
    with subprocess.Popen([str(c) for c in command], cwd=HOME, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as p:
        for line in p.stdout:
            print(line, end="", flush=True)
    if p.returncode:
        raise RuntimeError(f"{command} stopped with code {p.returncode}")

print("Ready.", os.cpu_count(), "processors.", "Saving to Drive." if KEEP else "Not saving to Drive.")'''

SPEED = '''#@title 2. Pick the fastest Python and estimate the time
# PyPy is a faster Python. It is only used if it gives exactly the same answers.
import hashlib, urllib.request
CHECK = """
import random, sys, time
sys.path.insert(0, ".")
from evaluation.runner import build
from rl.policy import SIZE as P
from rl.whale import SIZE as W
r = random.Random(1)
w, p = [r.gauss(0, 1) for _ in range(W)], [r.gauss(0, 1) for _ in range(P)]
def cost(seed):
    m = build(seed, w, [p] * 3).run()
    return round(m.execution.shortfall(m), 6)
warm = [cost(s) for s in range(20)]
began = time.time()
print(warm + [cost(s) for s in range(20, 50)])
print((time.time() - began) / 30)
"""
def check(python):
    out = subprocess.run([str(python), "-c", CHECK], cwd=HOME, capture_output=True, text=True, check=True).stdout
    answers, seconds = out.strip().split("\\n")
    return answers, float(seconds)

PYTHON = sys.executable
answers, seconds = check(PYTHON)
print(f"Python: {seconds:.3f}s per simulated day")
if sys.platform == "linux" and os.uname().machine == "x86_64":
    try:
        name = "pypy3.11-v7.3.20-linux64"
        pypy = HOME.parent / name / "bin" / "pypy3"
        if not pypy.exists():
            data = urllib.request.urlopen(f"https://downloads.python.org/pypy/{name}.tar.bz2", timeout=120).read()
            assert hashlib.sha256(data).hexdigest() == "1410db3a7ae47603e2b7cbfd7ff6390b891b2e041c9eb4f1599f333677bccb3e", "bad download"
            with tarfile.open(fileobj=io.BytesIO(data)) as t:
                t.extractall(HOME.parent)
        other, fast = check(pypy)
        print(f"PyPy:   {fast:.3f}s per simulated day, same answers: {other == answers}")
        if other == answers and fast < seconds:
            PYTHON, seconds = pypy, fast
    except Exception as problem:
        print("PyPy is not available, using normal Python:", problem)
DAYS_TO_SIMULATE = 175_000
print("Using", PYTHON)
if not QUICK:
    print(f"Rough total if nothing is done yet: {DAYS_TO_SIMULATE * seconds / os.cpu_count() / 3600:.1f} hours, or longer")'''

TRAIN = '''#@title 3. Train: predators, whale, predators again, whale again
STAGES = {"predator1": ("predators", 30), "whale1": ("whales", 25),
          "predator2": ("predators2", 15), "whale2": ("whales2", 15)}
began = time.time()
for stage, (folder, generations) in STAGES.items():
    generations = 1 if QUICK else generations
    for r in (1, 2, 3):
        out = HOME / "results" / folder / f"run-{r}.json"
        if out.exists() and len(json.loads(out.read_text())["history"]) >= generations:
            print(f"{stage} run {r}: already done")
            continue
        print(f"\\n=== {stage} run {r} ({(time.time() - began) / 60:.0f} min so far)", flush=True)
        run(PYTHON, "rl/train.py", stage, r, generations, os.cpu_count())
        keep()
print(f"\\nTraining finished in {(time.time() - began) / 60:.0f} minutes")'''

TEST = '''#@title 4. The final test, on days nobody has trained on
# Same pass marks as before. Run once: do not change anything after seeing the results.
PARTS = {"cross": (120, 71_000), "sizes": (120, 71_000), "crowds": (120, 71_000),
         "detector": (300, 72_000), "crashes": (200, 74_000), "stability": (1000, 80_000)}
if not (HOME / "results" / "phase2.json").exists():
    run(PYTHON, "phase2.py", 12 if QUICK else 120, 70_000, "results/phase2.json")
    keep()
for part, (days, first) in PARTS.items():
    if (HOME / "results" / "final" / f"{part}.json").exists():
        print(part, "already done")
        continue
    run(PYTHON, "final.py", part, 12 if QUICK else days, first)
    keep()
run(PYTHON, "final.py", "report")'''

SAVE = '''#@title 5. Download the results
(HOME / "results" / "about.json").write_text(json.dumps(
    {"python": str(PYTHON), "processors": os.cpu_count(), "quick": QUICK}))
archive = shutil.make_archive(str(HOME.parent / "wake-results"), "zip", HOME / "results")
keep()
try:
    from google.colab import files
    files.download(archive)
except ImportError:
    print("Saved", archive)'''


def pack():
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:xz") as t:
        for name in NEEDED:
            data = (ROOT / name).read_bytes()
            info = tarfile.TarInfo(name)      # no user name, no dates
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return base64.b64encode(raw.getvalue()).decode()


def cell(kind, text):
    extra = {"execution_count": None, "outputs": []} if kind == "code" else {}
    return {"cell_type": kind, "metadata": {}, "source": text.splitlines(True), **extra}


if __name__ == "__main__":
    cells = [cell("markdown", INTRO)] + [
        cell("code", c) for c in (SETUP.replace("@@CODE@@", pack()), SPEED, TRAIN, TEST, SAVE)]
    out = ROOT / "colab" / "train_wake.ipynb"
    out.write_text(json.dumps({"nbformat": 4, "nbformat_minor": 0, "cells": cells, "metadata": {
        "colab": {"name": "train_wake.ipynb"}, "kernelspec": {"name": "python3", "display_name": "Python 3"}}}, indent=1))
    print(out.relative_to(ROOT), f"{out.stat().st_size / 1000:.0f} KB")
