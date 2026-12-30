<p align="center"><img src="docs/banner.svg" width="100%" alt="Wake. Can a whale cross the market without being hunted? First version: cost fell from 19.9 to 0.6 basis points, 5 of 7 pre-set checks passed, 1,000 simulated days without a fault, no packages needed."></p>

<p align="center">
  <a href="#the-idea">Idea</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#results">Results</a> ·
  <a href="#second-version-in-progress">Second version</a> ·
  <a href="#run-it">Run it</a> ·
  <a href="#limits">Limits</a> ·
  <a href="ARCHITECTURE.md">Full write-up</a>
</p>

<p align="center"><a href="https://venkatbayanaboina.github.io/wake-whale-vs-predators/"><img src="docs/website.png" width="100%" alt="The 3D website: a whale swims along the market price with predators around it, above controls for the whale, the day and the predators"></a></p>
<p align="center"><b><a href="https://venkatbayanaboina.github.io/wake-whale-vs-predators/">Open the live 3D website</a></b><br><sub>It replays recorded days. Pick how the whale trades and who hunts it, then press Play.</sub></p>

## The idea

Big investors sometimes need to buy or sell a huge amount in one day. Trade too
fast and they push the price against themselves. Trade in a pattern and others
notice, jump ahead and profit from them.

Wake asks two questions:

1. Can a large trader (**the whale**) learn to trade without being exploited?
2. Can rival traders (**the predators**) learn to hunt it?

Both sides learn by trial and error, inside a stock market built from scratch.

> Simulated data only. This is a research demo, not trading advice.

## How it works

<img src="docs/how-it-works.svg" width="100%" alt="The whale and three predators trade in the same order book, alongside a crowd of market makers, investors, trend followers and noise traders. Every whale order passes a rule gate that rules out fake orders.">

<img src="docs/training.svg" width="100%" alt="Four training steps in order: predators learn to hunt rule-based whales, the whale learns against them, predators learn to hunt the learned whales, the whale learns against both generations.">

| Part | How it is built |
|---|---|
| **Market** | Limit order book with price-time priority, whole lots and exact cash accounting |
| **Learning** | Evolution strategies, a form of policy-search reinforcement learning, in plain Python |
| **Whale's policy** | 22 numbers: pace, share left waiting, randomness, and where in the spread to wait |
| **Predators' policy** | 17 numbers: which clues to trust, which way to lean, how much to hold (15 in the first version) |
| **Fair comparison** | Every strategy trades the same days, so differences are not down to luck in the market |

## Results

These are from the **first version**, where other traders did not react to large
waiting orders.

<img src="docs/cost.svg" width="100%" alt="Cost in basis points when hunted: all at once 65.7, panic at the close 53.2, random slices 26.6, share of volume 20.0, even slices 19.9, Almgren-Chriss 19.9, volume curve 19.4, patient rule 1.0, learned whale 0.6.">

- **The whale taught itself to be patient.** It leaves orders waiting and lets
  others come to it. Learned predators made nothing from it.
- **Learning did not reliably beat a simple patient rule.** The 0.4 bp gap could be luck.
- **Predators learned to profit from even slices**, which the rule-based ones could not.
- **Crashes came from panic, not predators.** Dumping the block at the close caused
  one on 52% of days, with or without predators.

<img src="docs/learning.svg" width="100%" alt="The whale's cost on practice check days fell from about 90% of the cost of even slices to under 10% after 25 rounds, in all three training runs.">

<img src="docs/checks.svg" width="100%" alt="Seven checks with pass marks set in advance. Five passed. Two failed: predators adding at least 1 basis point to the whale's cost, and the learned whale beating the unlearned patient rule.">

## Second version (in progress)

In the first version, patience was almost free because nobody noticed a large
waiting order. Now they do. A waiting order counts as a quarter of a trade, a
figure measured in real markets by Hautsch and Huang in
[*The market impact of a limit order*](https://www.econstor.eu/bitstream/10419/43229/1/615090982.pdf) (2009).

<img src="docs/second-version.svg" width="100%" alt="A trade of 30 lots moves the price 0.42 ticks; the same lots left waiting move it 0.12 to 0.13. The patient rule's cost rose from 1.2 to 5.6 basis points.">

| Step | Status |
|---|---|
| Make traders react to waiting orders | Done |
| Fix the pass marks and the test days | Done |
| Package training as a Google Colab notebook | Done, tried locally, not yet on Colab |
| Retrain both sides | Next |
| Final test, then update the website | After training |

## Run it

**Train it on Google Colab.** Download [`colab/train_wake.ipynb`](colab/train_wake.ipynb),
upload it to Colab and choose **Runtime → Run all**. It contains everything it needs.

**Watch the 3D website.** It is live at [venkatbayanaboina.github.io/wake-whale-vs-predators](https://venkatbayanaboina.github.io/wake-whale-vs-predators/) and replays
the first version. To run it yourself, you need Node.js 20.9 or newer.

```bash
cd site
npm install --ignore-scripts
npm run dev
```

Then open http://localhost:3200.

**Use the simulator.** Needs Python 3.12 and no packages.

| Command | What it does |
|---|---|
| `python3.12 -m unittest discover -s tests` | Runs all 28 tests in a few seconds |
| `python3.12 report.py v1` | Prints the first version's full results |
| `python3.12 calibrate_waiting.py` | Measures how far a waiting order moves the price |
| `python3.12 rl/train.py predator1 1` | Trains one run of one stage |
| `python3.12 docs/make_graphics.py` | Redraws the graphics on this page |

<details>
<summary><b>Training order and final tests</b></summary>

<br>

Stages run in the order `predator1`, `whale1`, `predator2`, `whale2`, with runs 1
to 3 of each. The final tests are `phase2.py` and `final.py`; the notebook runs
them on days set aside for this version. To rerun the first version itself, check out
commit `7a061f9`.

</details>

## Project map

| Folder | What is inside |
|---|---|
| [`market/`](market) | Order book, trading session and the rule gate |
| [`agents/`](agents) | The crowd, eight fixed whale strategies and the rule-based predators |
| [`rl/`](rl) | The learned whale, the learned predators and the training code |
| [`evaluation/`](evaluation) | Running days, the pattern detector and crash counting |
| [`results/v1/`](results/v1) | Trained policies and test results from the first version |
| [`colab/`](colab) | The training notebook and the script that builds it |
| [`site/`](site) | The 3D website, in Next.js and Three.js |
| [`web/`](web) | The first 2D demo; open `index.html`, no install |
| [`tests/`](tests) | 28 tests |

## Limits

- **This is not a real market.** The savings here would be much smaller in one, above
  all in the first version.
- **The whale is not hidden.** A detector spots it early in the day. The predators
  just cannot profit from it.
- **Few training runs.** Three per stage show some spread, but not all of it.
- **The first predator training failed** and was restarted before any test. That, and
  every change from the original design, is in [ARCHITECTURE.md](ARCHITECTURE.md),
  sections 14 and 15.
