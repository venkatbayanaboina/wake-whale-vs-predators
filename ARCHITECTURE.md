# Adversarial Execution: system architecture

A simulated stock market in which one agent must trade a large block of shares
while predator agents try to detect it and trade ahead of it.

**Research question:** how much does being detected cost, and can an execution
agent learn to hide its footprint from predators it has never met?

**Status:** built. Sections 1 to 12 are the original design; section 13 has the
Phase 1 findings and section 14 what was built after it, how that differs from
the design, and the first version's results. Section 15 covers the second version and its
results. Numbers marked *(start)* were starting
guesses; `config.py` holds the current values.

**Out of scope:** live trading, real broker connections, and any claim that a
strategy which wins here would make money in a real market.

---

## 1. The whole system

```
                         config + seed
                               |
                               v
+-------------------------- MARKET CORE ---------------------------+
|                                                                  |
|   Session clock ----> Agent scheduler ----> Risk and rule gate   |
|        ^                                           |             |
|        |                                           v             |
|        |                                  Limit order book       |
|        |                                  (matching engine)      |
|        |                                           |             |
|        +------------- event log <------------------+             |
|                           |                                      |
+---------------------------|--------------------------------------+
                            |
          +-----------------+------------------+
          v                                    v
   PUBLIC MARKET DATA                   PRIVATE STATE
   top-5 book, trade tape               own cash, inventory, orders
          |                                    |
          +-----------------+------------------+
                            v
+--------------------------- AGENTS -------------------------------+
|  Crowd (rules)         Execution agent        Predators          |
|  - market makers       - baselines (rules)    - scripted         |
|  - noise traders       - RL policy            - RL policy        |
|  - value investors                                               |
|  - momentum traders                                              |
+------------------------------------------------------------------+
          |                                    |
          v                                    v
   TRAINING                             EVALUATION
   Gymnasium wrappers                   paired market days
   recurrent PPO                        cross-play matrix
   opponent pool                        footprint detector
                                        crash analysis
```

Two rules hold everywhere:

1. **Agents only see what a real participant could see.** Nobody receives
   another trader's identity, inventory or orders, or the true fair value. The
   one exception is value investors, who get a noisy estimate of fair value to
   stand in for their own research.
2. **Everything reaches the market through the same gate and order book.** RL
   agents get no special path.

---

## 2. Time

| Item | Value *(start)* |
|---|---|
| One episode | one trading session of 2,000 ticks |
| Execution agent decides | every 10 ticks (200 decisions) |
| Predators decide | every 5 ticks (400 decisions) |
| Crowd | random arrivals on any tick |

Predators react faster than the execution agent, which is the advantage they
have in practice. Orders arriving on the same tick are shuffled with a seeded
random generator, so no agent wins by being first in a list.

---

## 3. Market core

### 3.1 Limit order book

- Prices are whole ticks and quantities are whole lots. No floating point.
- Price-time priority: best price first, then earliest order.
- Operations: `submit_limit`, `submit_market`, `cancel`, `snapshot(depth=5)`.
- Market orders carry a price limit, so they cannot sweep an empty book to an
  absurd price. Any unfilled remainder is cancelled.
- If an agent would trade with itself, its resting order is cancelled.

Must always be true, and tested with random order streams:

- the best bid is below the best ask
- shares and cash are conserved across all accounts, counting fees
- filled + cancelled + resting = submitted, for every order
- the same seed and config give an identical event log

### 3.2 Risk and rule gate

Checks every order before it reaches the book. This is also where the design
**rules out spoofing** (placing orders you intend to cancel to mislead others):

- the execution agent may only trade in the direction of its mandate
- its open orders can never exceed the shares it still has to trade
- resting orders must stay for a minimum time before being cancelled (at most
  one execution decision, so unfilled orders can still be replaced on schedule)
- each predator has an inventory limit and one small quote per side at most

Varying size and timing is allowed. That is what we want the agent to learn.

### 3.3 Event log

An append-only record of orders, trades and cancels. Metrics, replays and the
detector are computed from it. Agent identities are kept in the log for
analysis and stripped from the public feed.

---

## 4. The crowd

The crowd decides whether the project works. If large orders do not move the
price, predators have nothing to exploit.

| Trader | Behaviour | Why it is needed |
|---|---|---|
| Market makers | Quote both sides, shift quotes with inventory, widen after one-sided flow | Provide depth and cause short-term price impact |
| Noise traders | Random side, size and timing, busier near open and close | Provide volume to hide in |
| Value investors | Trade when price strays from a noisy estimate of fair value, and partly update that estimate from order flow | Anchor the price and cause lasting impact |
| Momentum traders | Follow recent moves, small share of volume | Allow cascades |

**Hidden fair value** is a random walk with occasional zero-mean jumps. It must
have no predictable drift, because section 6.3 relies on that.

**Calibration checks**, all measured without RL:

- price changes are close to unpredictable from one step to the next
- volatility clusters and large moves are more common than a bell curve implies
- impact grows with order size, but less than proportionally
- part of the impact fades after the order ends
- the market survives 1,000 sessions without the book emptying or exploding

---

## 5. Execution agent (the prey)

### 5.1 Mandate

Buy or sell 5% of average session volume before the close. Average volume is
measured beforehand from crowd-only sessions, so the agent never sees the
future. The size is configurable (5%, 10%, 20%) because 5% may turn out to be
too small to leave a visible footprint.

Side is random. Observations are mirrored so one policy handles both.

### 5.2 Observation

| Group | Features |
|---|---|
| Task | inventory left, time left, distance from an even schedule |
| Price | mid price relative to arrival price, spread, recent volatility |
| Book | top-5 sizes on each side, imbalance |
| Flow | recent volume and signed trade flow |
| Own orders | resting quantity, distance from best price, recent fill rate |

### 5.3 Action

One discrete choice combining size and placement: "wait", or
{0.5, 1, 1.5, 2, 3} x the even pace, placed {passive, inside the spread,
aggressive}. That is 16 actions.

*Even pace* is inventory left divided by decisions left. It keeps the meaning
of an action stable all session, unlike "% of remaining inventory". Unfilled
passive orders are replaced at the next decision once the minimum rest time
has passed.

### 5.4 Reward

For a sell order of `Q` shares with arrival price `P0`, each step earns:

```
sum over fills of  quantity x (fill price - P0) / (Q x P0)     in basis points
```

The sign flips for a buy. Over the session this adds up to minus the
implementation shortfall, so nothing is counted twice.

At the close, whatever is left is traded aggressively **at the real price in
the book**. A fixed penalty applies only to shares the book cannot absorb. This
prices a last-minute panic honestly instead of through a hand-picked number.

An optional risk term (`-lambda x inventory^2 x variance`) allows a direct
comparison with Almgren-Chriss. It is off by default.

---

## 6. Predators and learning

### 6.1 Predators

- **Sees:** public book and trade tape, plus its own inventory and profit. It
  must infer that a large order exists.
- **Does:** picks a target inventory from -3 to +3 units, and passive or
  aggressive placement (14 actions).
- **Reward:** change in account value at the mid price, minus fees and an
  inventory penalty. All positions are closed at the end of the session.

Account value is used instead of realised profit. With realised profit only, a
predator could hide its losses by never closing a losing position.

**Scripted predator:** watches for persistent one-sided flow, trades ahead of
it, and exits when the flow stops. It is used for the Phase 1 go/no-go check
and later as a fixed yardstick.

### 6.2 Policy

Recurrent PPO from `sb3-contrib` with a small LSTM, for both roles. Memory
matters because a footprint is a pattern over time.

Stable-Baselines3 trains one learner at a time, so there are two Gymnasium
wrappers around the same market:

- `ExecutionEnv`: execution agent learns, predators are frozen
- `PredatorEnv`: one predator learns, everyone else is frozen

Recurrent PPO there has no action masking, so the gate trims invalid actions to
the nearest legal one.

### 6.3 Reducing noise

Most of an execution result is luck: the price moved for unrelated reasons.
During training we subtract `shares left to trade x change in fair value` from
the execution agent's reward each step (added instead for a buy order), scaled
to basis points like the reward. Since fair value has no predictable drift, this does not
change which policy is best on average; it only removes noise. It is used in
the training reward, never shown to the agent, and never used in reported
results.

### 6.4 Alternating training with an opponent pool

```
 scripted predators ---> train execution agent ---> snapshot --+
        ^                                                      |
        |                                                      v
   opponent pool <--- snapshot <--- train predator against execution pool
        |                                                      ^
        +----------------------- repeat ------------------------+
```

Opponents drawn each episode *(start)*: 50% latest, 30% older snapshots, 20%
scripted or none. A snapshot joins the pool only if it does well on validation
sessions. The pool stops the two sides chasing each other in circles.

---

## 7. Evaluation

### 7.1 Baselines

Immediate execution, TWAP (even slices), randomised TWAP, VWAP, fixed
percentage of volume, and Almgren-Chriss fitted to this simulated market.

**Randomised TWAP is the one to beat.** If RL cannot beat simple randomness, it
has not learned to hide in any useful sense.

### 7.2 Metrics

| Question | Metric |
|---|---|
| What did it cost? | implementation shortfall: mean, spread, worst 5% |
| Did it finish? | shares left for the closing sweep |
| Was it seen? | detector accuracy (AUC; 0.5 means invisible) |
| Did predators gain? | predator profit with and without the block order |
| Does it generalise? | cost against predators never used in training |

### 7.3 Fair comparison

- Every strategy faces the same seeds. Each crowd member has its own random
  stream, so one extra order does not reshuffle everyone else's luck.
- Results are paired differences with bootstrap confidence intervals.
- Training, validation and test seeds are separate. Test seeds are used once.
- RL results are repeated over at least 3 training seeds *(start)*.
- A cross-play matrix scores every execution policy against every predator.

### 7.4 Footprint detector

A classifier that sees only the public tape and answers "is a large order
running now, and on which side?" The simulator supplies the true labels, using
matched sessions with and without the block.

It is retrained for each execution strategy; a detector trained only on TWAP
would make everything else look falsely invisible. It is a measuring tool and
is not part of the reward.

**Main result:** a chart of detectability against execution cost, one point per
strategy.

### 7.5 Flash crashes

A crash is a drop of more than a set multiple of normal volatility within a
short window, followed by recovery of at least half. We compare how often it
happens across four cases: block order on/off x predators on/off. Results are
described as properties of this simulator, not of real markets.

---

## 8. Code layout

```
config.py                all parameters in one place
market/                  book.py, gate.py, session.py
agents/                  base.py, crowd.py, execution.py, predators.py
rl/
  policy.py              the learned predator (15 numbers)
  whale.py               the learned whale (22 numbers)
  evolve.py              the learning method
  train.py               the four training stages
evaluation/
  runner.py              paired sessions, bootstrap intervals
  detector.py            footprint detector
  crashes.py             flash-crash counting
phase1.py phase2.py      the two gate checks
final.py explore.py      final evaluation; exploratory follow-up
results/                 trained policies and every reported number
site/ web/               3D website; simpler Phase 1 demo
tests/
```

Every agent, scripted or learned, implements one interface:

```python
class Agent:
    def act(self, public: PublicView, private: PrivateView) -> list[Order]: ...
```

`market/` never imports from `agents/` or `rl/`, so the market can be tested
alone.

---

## 9. Tools

| Phase | Needs |
|---|---|
| 1 | Python 3.12 standard library only, **no downloads** |
| 2 to 4 | NumPy, Gymnasium, PyTorch, Stable-Baselines3, `sb3-contrib` |

The policies are small, so the simulator is likely to be the bottleneck rather
than the neural network. Phase 1 measures sessions per second. If that is too
slow for RL, the order book is optimised before training starts. Training can
run on the Mac or on Colab.

---

## 10. Phases and gates

| Phase | Build | Continue only if |
|---|---|---|
| **1. Market** | Book, gate, crowd, rule-based strategies, scripted predator | The predator clearly raises TWAP's cost, and randomising wins some of it back |
| **2. Execution RL** | `ExecutionEnv`, training, detector | RL matches or beats TWAP and Almgren-Chriss with no predators |
| **3. Predator RL** | `PredatorEnv` | The learned predator earns more than the scripted one |
| **4. Co-evolution** | Pool, alternating training, cross-play | RL beats randomised TWAP against unseen predators |

If Phase 1 fails, we adjust the crowd or the order size **once, with the reason
written down**. Repeated tuning until the predator wins would build the answer
into the simulator.

---

## 11. Main risks

| Risk | Response |
|---|---|
| Predators have nothing to exploit | Phase 1 gate, before any RL |
| Agent exploits simulator quirks | Conservation tests, replaying its best sessions by eye |
| Luck hides the learning signal | Noise reduction (6.3), paired seeds |
| Training goes in circles | Opponent pool, cross-play matrix |
| Python is too slow | Measured in Phase 1, before training depends on it |
| Findings reflect our crowd design | Repeat key results with different crowd settings |

---

## 12. Changes from the original proposal

| Original | Here | Reason |
|---|---|---|
| Spoof small orders to test depth | Blocked by the gate | Illegal manipulation in real markets |
| Noise traders and value investors | Added market makers and momentum traders | Needed for depth, impact and cascades |
| RLlib or PettingZoo | Two Gymnasium wrappers | One learner at a time is enough and easier to debug |
| Slice as % of remaining inventory | Multiple of the even pace | Action means the same thing all session |
| Leftover penalty only | Real closing sweep, then a penalty | Prices panic honestly |
| Predator realised profit | Change in account value | Losses cannot be hidden |
| RL straight after the order book | Scripted predator check first | Cheap test of the core idea |

---

## 13. Phase 1 findings

Measured over 120 simulated days not used for tuning (`results/phase1.json`).

| Block, share of volume | Predators' added cost, TWAP | Extra cost of randomising | Days attacked, TWAP / random |
|---|---|---|---|
| 5% | 0.02 bp | 0.42 bp | 34% / 7% |
| 10% | 0.02 bp | 1.63 bp | 50% / 8% |
| 20% | 0.18 bp | 6.91 bp | 98% / 8% |

With no block at all, predators still attack on 9% of days (false alarms).

**Verdict: the gate in section 10 is not met.** Predators reliably *find* a 20%
TWAP order, but the added cost is far too small to call "clearly raised", and
they make no reliable profit. Randomising hides the order and costs much more
than it saves.

### What was changed along the way

1. **Crowd calibration, before any predator test.** Returns were 0.47
   autocorrelated. Makers now react to surprise in order flow, not all flow.
2. **The one allowed crowd adjustment.** The first check failed at every size.
   Value investors were treating their own trades as news, which cancelled out
   market impact. With that fixed and no parameter changed, a 5% order costs 6.5 bp
   against 6.2 bp from the square-root impact rule. Impact at 10% and 20% is
   above that rule (11.3 against 8.7, and 20.7 against 12.3). The check failed again.
3. **Predator thresholds tuned once** for the predator's own profit on separate
   days (`tune_predator.py`), never on the damage done. This goes beyond the
   original "adjust once" rule, so it is recorded here. The check still failed.

The crowd is now frozen. A learned predator (Phase 3) is the fair next test of
whether there is anything to exploit.

### Not built at the end of Phase 1

The detector (7.4), cross-play matrix, crash analysis (7.5), passive orders for
the execution agent, the percentage-of-volume baseline, and the 1,000-session
stability check. VWAP, Almgren-Chriss and immediate execution exist but are
not in the results above. All of these were added later; see section 14.

---

## 14. What was built and found after Phase 1

### 14.1 Where the build differs from the design

| Design | Built | Why |
|---|---|---|
| Recurrent PPO in Stable-Baselines3 | Evolution strategies in plain Python | Nothing to download, and small policies train in minutes on a laptop |
| LSTM memory | Clues measured over short, long and whole-day windows | Same purpose, readable weights |
| 16 and 14 discrete actions | Continuous pace, share rested, and target position | Suits the simpler method |
| Repeated rounds with a growing pool | One extra round for each side | Neither side was gaining much by then |
| Continue only if each gate passes | Continued after Phase 1 and the predators' "hurts" check failed | To answer the question fully; the failures are reported here |

Everything runs through the same gate, so the learned whale cannot spoof: it
only trades its own side, never shows more than it has left, and cannot pull an
order early. `tests/test_whale.py` checks this.

### 14.2 The predators' failed first attempt

The first training run started from nothing. Random trading lost so much that
all three runs learned never to trade, and two were stuck there
(`results/v1/attempts/`). It was stopped before the test. A cheating predator that
knows the whale's side earns about 1,340 a day against a 20% TWAP order, so
there was something to learn. The second attempt starts from the scripted
predator's idea, and its first ten generations use only 20% blocks and quiet days. A
bug that ranked tied scores by position was also fixed. The test was not changed.

### 14.3 Checks written before the results

Block of 20% of volume, 120 unseen days, 95% intervals. Differences compare the
same days. Profit is in lots times ticks for three predators together.

| Check | Result | |
|---|---|---|
| Learned predators profit from TWAP | +682 a day [280, 1,094] | Passed |
| They add at least 1 bp to TWAP's cost | 0.38 bp [0.34, 0.41] | **Failed** |
| Randomising avoids some of that | 0.39 bp [0.35, 0.42] | Passed |
| They earn more than scripted ones | +716 a day [395, 1,007] | Passed |
| First whale beats TWAP and Almgren-Chriss alone | 18.0 and 18.7 bp cheaper | Passed |
| Final whale beats random slices, unseen predators | 26.0 bp cheaper [24.8, 27.1] | Passed |
| Final whale beats the unlearned patient whale | 0.4 bp cheaper [-0.7, 1.4] | **Failed** |

The first three come from `phase2.py` (days 9000 to 9119), the rest from
`final.py` (days 10000 to 10119).

### 14.4 What it means

1. **The whale discovered resting orders.** It started as even slicing and ended
   resting almost its whole block. Cost fell from 19.9 to 0.6 bp.
2. **Learning added nothing reliable beyond that.** `patient`, a rule that rests
   even slices, costs 1.0 bp.
3. **The whale is not hidden, only unprofitable to hunt.** When it sells, others
   buy from it, so the public trades lean the opposite way. Scripted predators
   bet the wrong way and make its cost slightly *lower*. Learned ones mostly
   stay out.
4. **Predators can profit without doing much damage.** The most they added to
   TWAP in any test was under 1 bp.
5. **Crashes come from panic, not predators.** Dumping the block at the close
   caused a crash and rebound on 52% of 200 days, with or without predators.
   TWAP and quiet days had none; the learned whale had them on 1%.

### 14.5 Limits

- **The big saving is partly a feature of this simulator.** Its market makers
  react to trades but not to orders waiting in the book. Real traders would see
  a large resting order and move away. This is the most important next change.
- Results hold in four altered crowds, but all share that blind spot. Learning
  beat plain patience in only one of them, barely.
- The detector scored a perfect 1.0 for every strategy over a full day, so the
  planned chart of detectability against cost says nothing. `explore.py`, written
  afterwards, looks earlier in the day: with 5% of the day gone it scores the
  learned whale 0.98, TWAP 0.87 and the patient whale 0.61. Days with no
  block score about 0.5, as they should.
- For round 2 predators the best run by validation was also the held-out run 3,
  so the "best" and "unseen" columns in `results/v1/final/cross.json` are the same
  team. No whale ever trained against it.
- Three training runs per stage show some spread but are few.
- Stability: 1,000 crowd-only days with no empty book, no lost cash or lots, and
  no bad prices.

## 15. Second version: traders who notice waiting orders

Written before any training on the changed market.

**The change.** Lots left waiting within 2 ticks of the best price now count as
a quarter of a trade for market makers and value investors. Pulled orders take
their effect back. Two-sided quotes from market makers do not count. The quarter
comes from Hautsch and Huang, *The market impact of a limit order* (2009),
section 5.3: a market order moves the price about four times as much as a similar
limit order, and orders deeper in the book hardly move it. For a 30-lot order,
`calibrate_waiting.py` measures a ratio of 0.30 here. Setting `waiting_weight`
to 0 gives back the first version exactly.

**Two decisions made while building it.** At first only market makers reacted.
That barely changed the patient whale's cost (1.2 to 1.3 bp), because lasting
price moves come from the value investors, so they now react as well (5.6 bp).
A 60-lot order gave a ratio of 0.11, because a trade that large eats through
several price levels. The weight was not adjusted in response.

**Predators** get the same information as two extra clues, so they now have 17
weights. Training is otherwise unchanged.

**The test.** `phase2.py` and `final.py`, unchanged, with the same pass marks,
on days nobody has used: 70000 onwards. The main question is `learning_helps`:
does the learned whale now beat the unlearned patient one?

First-version results are in `results/v1/`.

### 15.1 Results

Trained and tested on Google Colab with the notebook in `colab/`, using PyPy.
Replaying six strategy and predator pairings from the final test, 720 days in all,
with normal Python on a Mac gave exactly the same numbers. Same format as section
14.3: blocks of 20% of volume, 120 unseen days, 95% intervals.

| Check | Result | |
|---|---|---|
| Learned predators profit from TWAP | +689 a day [302, 1,089] | Passed |
| They add at least 1 bp to TWAP's cost | 0.43 bp [0.38, 0.47] | **Failed** |
| Randomising avoids some of that | 0.45 bp [0.40, 0.50] | Passed |
| They earn more than scripted ones | +278 a day [-57, 617] | **Failed** |
| First whale beats TWAP and Almgren-Chriss alone | 13.4 and 15.3 bp cheaper | Passed |
| Final whale beats random slices, unseen predators | 20.6 bp cheaper [19.7, 21.4] | Passed |
| Final whale beats the unlearned patient whale | 0.4 bp dearer [-0.4, 1.3] | **Failed** |

The first three come from `phase2.py` (days 70000 to 70119), the rest from
`final.py` (days 71000 to 71119).

### 15.2 What it means

1. **The answer to the main question is no.** Giving patience a price did not
   open a gap for learning. The final whale rests almost its whole block, as before.
2. **Patience saves less, but still wins.** Against unseen round 2 predators the
   patient rule beat TWAP by 14.9 bp, down from 18.9 bp in the first version.
3. **Predators leave resting whales alone.** Learned teams made no trades worth
   counting against the patient or learned whale at 20%, so those columns are
   identical to having no predators. Scripted ones still bet the wrong way, lose
   money and lower the whale's cost by about 1.4 bp.
4. **Predator profit is fragile.** The round 1 team earned 689 a day from TWAP on
   one set of days and 299 [-139, 721] on another. The second cannot be told apart
   from zero. Round 2 predators added the most to TWAP's cost, 0.78 bp.
5. **Crashes still come from panic:** 47% of 200 days, with or without predators.

### 15.3 Limits

- **Cost levels depend on the days drawn.** The 5.6 bp quoted above for the patient
  rule was on calibration days; on the test days it cost 0.85 bp. TWAP moved with it, from
  19.8 to 15.0 bp without predators, so the gap between them hardly changed. Only
  paired gaps should be compared across versions.
- **Smaller blocks and altered crowds agree.** At 5% and 10% the learned whale and the
  patient rule cannot be separated. Of four altered crowds, learning beat patience in none
  and was worse in one, with lower price impact: 1.3 bp dearer [0.4, 2.3].
- **"Best" and "unseen" are again the same round 2 team,** because run 3 validated best.
- **The whale chosen by validation (run 3) was the dearest of the three on the test:**
  1.3 bp against 0.8 and 1.1. It was not swapped afterwards.
- **Stability was slightly worse.** In 1,000 crowd-only days, one side of the book was
  empty for a single tick on two days (80433 and 80984). No cash or lots were lost and no
  price was bad.
- **Detection.** The full-day detector again scored 1.0 for everything. With 5% of the
  day gone, `explore.py` scores the learned whale 0.96, TWAP 0.88 and the patient rule 0.63.

First-version results are in `results/v1/`; these are in `results/`.
