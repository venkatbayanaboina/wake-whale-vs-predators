<p align="center"><img src="docs/banner.svg" width="100%" alt="Wake. Can a whale cross the market without being hunted? Even slices cost 15.8 basis points and the learned whale 1.3, 4 of 7 pre-set checks passed, 1,000 simulated days with no lost cash or bad prices, no packages needed."></p>

<p align="center">
  <a href="#the-idea">Idea</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#method">Method</a> ·
  <a href="#results">Results</a> ·
  <a href="#what-changed-in-the-second-version">Second version</a> ·
  <a href="#run-it">Run it</a> ·
  <a href="#limits">Limits</a> ·
  <a href="#references">References</a> ·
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

In short: we simulate the market order by order, give both sides small policies, improve
them with evolution strategies, and test them on days and opponents they have never seen.

## Method

### 1. Problem

Wake is a partially observable, general-sum game on a simulated limit order book.
A day has $`T = 2000`$ ticks. The whale is told to buy or sell
$`Q`$ lots (side $`s = \pm 1`$) by the close, where $`Q`$ is 5%, 10% or 20% of normal
daily volume. It pays the **implementation shortfall** (Perold, 1988), in basis points:

```math
C = \frac{10^4}{Q P_0}\left[\, s\left(\sum_k p_k q_k - Q P_0\right) + \phi\, Q_{\text{taken}} \right]
```

$`P_0`$ is the mid price at its first decision, $`(p_k, q_k)`$ are its fills, and $`\phi = 0.1`$
ticks is the fee on each lot that crosses the spread. Whatever is left at the close is
forced through the book at the prices available. Each predator maximises its own
marked-to-market profit after fees. Neither reward mentions the other side:
nobody is paid for hiding or for hunting.

### 2. Market model

Prices are not drawn from a formula. They come out of orders meeting in the book.
A hidden fair value $`F_t`$ follows a driftless random walk that switches between calm
and busy periods, with rare jumps. Four kinds of trader surround the whale:

| Agent | Behaviour |
|---|---|
| **4 market makers** | Quote 5 levels on each side and move their belief $`b`$ with surprising order flow |
| **Value investors** | Trade when price strays more than 4 ticks from their noisy estimate of $`F_t`$, which also learns from others' trades |
| **Momentum traders** | Follow 40-tick moves larger than 14 ticks, then exit |
| **Noise traders** | Arrive at random, more often near the open and close; a quarter of their orders wait in the book |

Price impact comes from the first two. A maker updates its belief by

```math
b \leftarrow b + \lambda\,(f_t - \tfrac12 \bar f_t) + 0.3\,(m_t - b),
\qquad
f_t = \sum_{\text{trades}} s_i q_i + w\,\Delta W_t
```

where $`m_t`$ is the mid price, $`\bar f_t`$ a running average of past flow and
$`\lambda \approx 0.13`$ ticks per lot. $`W_t`$ is the net number of lots waiting within 2 ticks
of the best price. The first version had $`w = 0`$. The second uses $`w = 0.25`$, because
Hautsch and Huang find that a market order moves prices about four times as much as
a similar limit order.

### 3. Policies

Both policies are deliberately tiny, so they can be read and trained without a GPU.
With $`\sigma`$ the logistic function:

**Whale** (22 weights, acts every 10 ticks). From ten features $`x_t`$, with
$`L_t`$ lots and $`n_t`$ decisions left:

```math
\text{lots to trade} = 3\,\sigma(w_p^\top x_t - \ln 2)\;\frac{L_t}{n_t}\;e^{\,j\zeta_t - j^2/2},
\qquad
\text{share left waiting} = \sigma(w_r^\top x_t - 3)
```

$`\zeta_t \sim \mathcal N(0,1)`$ randomises order sizes by a learned amount $`j`$. The last weight sets
how far inside the spread to wait. All-zero weights give almost exactly even slicing (TWAP),
so learning starts from the industry baseline.

**Predator** (17 weights, acts every 5 ticks). It splits *which way* from *how sure*:

```math
\text{target position} = 60\,\tanh(w_\ell^\top z_t)\;\sigma(w_\tau^\top u_t)
```

$`z_t`$ holds signed clues that flip between buyers and sellers: order flow over 100 ticks, 400
ticks and the whole day, repeated order sizes, price moves, book imbalance and lots left
waiting. $`u_t`$ holds unsigned clue strengths and the time of day. A learned dead band stops
it trading on small changes.

<details>
<summary><b>The whale's ten features</b></summary>

<br>

Constant, time of day, progress against an even pace, price move against it since the start and over
100 ticks, market flow over 100 ticks, book imbalance, spread, share of its last waiting order
that filled, and order size. Everything is public or its own; `tests/test_whale.py`
checks that it never reads hidden state.

</details>

### 4. Learning algorithm

<img src="docs/algorithm.svg" width="100%" alt="One round of learning: 12 random directions tried both ways give 24 policies, each trades the same 24 new days, scores become ranks, and the policy moves towards what ranked higher. Every 5 rounds it is scored on 72 fixed validation days and the best version is kept.">

We use **evolution strategies** (Salimans et al., 2017), a gradient-free form of policy search. It suits this
problem because the reward arrives once, at the end of a long day, and the order book
cannot be differentiated. For weights $`\theta`$ and mirrored Gaussian noise
$`\epsilon_i`$:

```math
g = \frac{1}{12}\sum_{i=1}^{12}\Big[u\big(\theta + 0.4\,\epsilon_i\big) - u\big(\theta - 0.4\,\epsilon_i\big)\Big]\,\epsilon_i
```

$`u`$ is the centred rank of a policy's mean score among all 24. An Adam-style
optimiser (Kingma and Ba, 2014) then takes a step of 0.18 along $`g`$.

**Taking luck out of the reward.** Most of a day's cost is the market drifting while the
whale still holds lots, which no policy could foresee. During training only, we
subtract that part, whose expected value is zero:

```math
\tilde C = C - \frac{10^4}{Q P_0}\sum_t s\,L_t\,(F_{t+1} - F_t)
```

For even slicing of a 20% block, this control variate cuts the day-to-day standard deviation of cost
from 26.3 to 2.7 bp (240 days, first-version market) and moves the average by only 0.15 bp.
Predators get the same treatment. **Final tests always use the real, unadjusted cost.**

### 5. Training the two sides against each other

<img src="docs/training.svg" width="100%" alt="Four training steps in order: predators learn to hunt rule-based whales, the whale learns against them, predators learn to hunt the learned whales, the whale learns against both generations.">

Training alternates approximate best responses against a small, fixed pool of opponents.
This is not a proof of equilibrium, only two rounds of adaptation.

- **Mixed opponents.** Whales also train on days with no predators and with rule-based
  ones. Predators also train on days with no whale, so false alarms cost them money.
- **Teams.** A learning predator hunts beside two frozen copies of its current self.
- **Warm start.** Predators start from a hand-written idea (lean with one-sided flow) and
  their first ten rounds use only big blocks and quiet days. From a blank start they learned
  never to trade.
- **Three seeds per stage.** The third predator of each generation is held out from every whale.

### 6. Evaluation

| Step | What we do | Why |
|---|---|---|
| **Separate days** | Training, validation and test use different random seeds | No tuning on the test |
| **Paired days** | All strategies face the same fair-value path and the same random draws | Compares strategies, not luck |
| **Uncertainty** | 95% bootstrap intervals on paired daily differences, 2,000 resamples | Shows what the data can support |
| **Fixed pass marks** | Written into the test scripts before results existed | No moving the goalposts |
| **Unseen opponents** | Held-out predators from both generations | Tests more than memorised rivals |
| **Changed markets** | Impact 0.09 and 0.18, noise rate 1.2 and 2.0 | Tests dependence on our settings |
| **Detectability** | Logistic regression on public clues, scored by held-out AUC | Measures the footprint separately from profit |

The intervals cover variation between days, not between training runs, and are not corrected for
making several comparisons.

## Results

These are from the **second version**, where other traders react to large waiting
orders. Both sides were retrained from the start and tested on days nobody had used.
Four of seven checks passed.

<img src="docs/cost.svg" width="100%" alt="Cost in basis points when hunted: all at once 66.1, panic at the close 46.5, random slices 21.9, Almgren-Chriss 16.6, share of volume 15.8, even slices 15.8, volume curve 15.5, learned whale 1.3, patient rule 0.8.">

- **The whale taught itself to be patient again.** It leaves nearly all of its orders
  waiting, even though others now notice, and costs 14.5 bp less than even slices.
- **Learning did not beat a simple patient rule.** It came out 0.4 bp dearer, a gap that
  could be luck.
- **Learned predators stayed away from the patient whales.** On a 20% block they never
  found it worth trading against them, so they earned nothing.
- **Their profit from even slices is not settled.** They made money in the first test. In the
  second, on other days, the profit was too uneven to rule out luck.
- **Crashes came from panic, not predators.** Dumping the block at the close caused
  one on 47% of days, with or without predators.

<img src="docs/learning.svg" width="100%" alt="The whale's cost on practice check days fell from about 92% of the cost of even slices to about 24% after 25 rounds, in all three training runs.">

<img src="docs/checks.svg" width="100%" alt="Seven checks with pass marks set in advance. Four passed. Three failed: predators adding at least 1 basis point to the whale's cost, learned predators earning more than rule-based ones, and the learned whale beating the unlearned patient rule.">

### The learned whale against each alternative

Paired differences in cost for a 20% block, in bp. Negative means the learned whale is cheaper.

| Compared with | Predators | Difference | 95% interval | Reading |
|---|---|---|---|---|
| Even slices (TWAP) † | None | −13.4 | [−13.8, −12.9] | Clearly cheaper |
| Almgren-Chriss † | None | −15.3 | [−16.3, −14.2] | Clearly cheaper |
| Random slices | Unseen, round 2 | −20.6 | [−21.4, −19.7] | Clearly cheaper |
| **Patient rule** | Unseen, round 2 | **+0.4** | **[−0.4, +1.3]** | **No reliable difference** |

† First-round whale, as fixed in the test plan. The other rows use the final whale.

**Where the gain comes from.** The patient rule is our ablation: it leaves even slices waiting
in the book and learns nothing. It captures all of the saving. So the policy
*discovered* passive trading from reward alone, but we have no evidence that it
adds anything beyond it.

**Does it hold in other markets?** In four altered markets the learned whale stayed 14 to 24 bp
cheaper than random slices. It did not beat the patient rule in any of them, and where
prices react less to trades it was slightly worse (+1.3 bp [+0.4, +2.3]).

## What changed in the second version

In the first version, patience was almost free because nobody noticed a large
waiting order. Now they do. A waiting order counts as a quarter of a trade, a
figure measured in real markets by Hautsch and Huang in
[*The market impact of a limit order*](https://www.econstor.eu/bitstream/10419/43229/1/615090982.pdf) (2009).

<img src="docs/second-version.svg" width="100%" alt="A trade of 30 lots moves the price 0.42 ticks; the same lots left waiting move it 0.12 to 0.13. The patient rule's saving over even slices fell from 18.9 to 14.9 basis points. Learning did not beat it in either version.">

The question was whether learning would pull ahead once waiting had a price. It did not.

| Check, 20% block | First version | Second version |
|---|---|---|
| Learned predators profit from even slices | Passed | Passed |
| They add at least 1 bp to its cost | **Failed** | **Failed** |
| Randomising avoids some of that damage | Passed | Passed |
| They earn more than rule-based predators | Passed | **Failed** |
| Whale beats even slices and Almgren-Chriss | Passed | Passed |
| Whale beats random slices when hunted | Passed | Passed |
| Whale beats the unlearned patient rule | **Failed** | **Failed** |

The two versions were tested on different days, so compare the gaps between
strategies, not the cost levels.

## Run it

**Train it on Google Colab.** Download [`colab/train_wake.ipynb`](colab/train_wake.ipynb),
upload it to Colab and choose **Runtime → Run all**. It contains everything it needs, and
it produced the results on this page. Replaying 720 of its test days on a Mac gave exactly
the same numbers.

**Watch the 3D website.** It is live at [venkatbayanaboina.github.io/wake-whale-vs-predators](https://venkatbayanaboina.github.io/wake-whale-vs-predators/) and replays
the second version. To run it yourself, you need Node.js 20.9 or newer.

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
| `python3.12 report.py` | Prints the full results; add `v1` for the first version |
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
| [`results/`](results) | Trained policies and test results; the first version is in `v1/` |
| [`colab/`](colab) | The training notebook and the script that builds it |
| [`site/`](site) | The 3D website, in Next.js and Three.js |
| [`web/`](web) | The first 2D demo; open `index.html`, no install |
| [`tests/`](tests) | 28 tests |

## Limits

- **This is not a real market.** The savings here would be much smaller in one. Traders
  react to waiting orders in one simple way, with a strength taken from a single study.
- **The whale is not hidden.** A detector spots it early in the day. The predators
  just cannot profit from it.
- **Few training runs.** Three per stage show some spread, but not all of it.
- **One unseen team counts twice.** The best round 2 predators were also the held-out ones,
  so "best" and "unseen" are the same team in that round. No whale trained against it.
- **Two brief gaps in 1,000 days.** One side of the order book was empty for a single
  moment on two days. The first version had none.
- **The first predator training failed** and was restarted before any test. That, and
  every change from the original design, is in [ARCHITECTURE.md](ARCHITECTURE.md),
  sections 14 and 15.

## References

- R. Almgren and N. Chriss (2001). [Optimal execution of portfolio transactions](https://doi.org/10.21314/JOR.2001.041). *The Journal of Risk* 3(2), 5–39. Our front-loaded baseline.
- M. Brunnermeier and L. Pedersen (2005). [Predatory trading](https://doi.org/10.1111/j.1540-6261.2005.00781.x). *The Journal of Finance* 60(4), 1825–1863. The behaviour our predators are meant to learn.
- R. Cont, A. Kukanov and S. Stoikov. [The price impact of order book events](https://arxiv.org/abs/1011.6402). Why orders, not only trades, should move prices.
- N. Hautsch and R. Huang (2012). [The market impact of a limit order](https://doi.org/10.1016/j.jedc.2011.09.012). *Journal of Economic Dynamics and Control* 36(4), 501–522. Source of the one-quarter weight, taken from the 2009 working paper.
- D. Kingma and J. Ba (2014). [Adam: a method for stochastic optimization](https://arxiv.org/abs/1412.6980).
- A. Perold (1988). [The implementation shortfall](https://doi.org/10.3905/jpm.1988.409150). *The Journal of Portfolio Management* 14(3), 4–9. How we measure cost.
- T. Salimans et al. (2017). [Evolution strategies as a scalable alternative to reinforcement learning](https://arxiv.org/abs/1703.03864). The learning method.
