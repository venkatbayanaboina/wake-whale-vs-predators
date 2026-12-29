# Wake: adversarial execution simulator

Can a "whale" trade a huge block of shares without being hunted? This is a
simulated market where a whale and its predators both learn by trial and error,
with a 3D website that replays recorded days.

Simulated data only. A research demo, not trading advice.

## What happened

Average cost of trading a block worth 20% of a normal day, in basis points, over
120 days nobody trained on:

| Whale | No predators | Learned predators it never met |
|---|---|---|
| Random slices | 26.6 | 26.6 |
| Even slices (TWAP) | 19.4 | 19.9 |
| Patient: rests its orders, no learning | 1.0 | 1.0 |
| **Learned** | **0.6** | **0.6** |

- **The whale taught itself to be patient.** It rests its orders and lets others
  come to it. Predators made nothing from it.
- **Learning did not reliably beat plain patience.** That check failed.
- **Learned predators earn a profit from even slices**, which rule-based ones
  could not. They still add less than half a basis point to the cost, so their "hurts"
  check failed too.
- **The saving would be much smaller in a real market.** Traders here do not
  react to a large resting order. Real ones would.

Every check, the failed first attempt and the limits are in
[ARCHITECTURE.md](ARCHITECTURE.md), section 14.

## The 3D website (Next.js, Three.js)

Needs Node.js 20.9 or newer.

```
cd site
npm install --ignore-scripts
npm run dev
```

Then open http://localhost:3200. `npm run build` writes a static site to
`site/out/`, and `npm run preview` serves it at http://localhost:8430.

A simpler 2D demo of the first phase needs no install: open `web/index.html`.

## The simulator

Python 3.12, no packages needed. Times are for an M2 MacBook.

| Command | What it does |
|---|---|
| `python3.12 -m unittest discover -s tests` | All tests, a few seconds |
| `python3.12 calibrate.py` | Checks the crowd behaves like a market |
| `python3.12 rl/train.py predator1 1` | Trains one run of one stage, 12 to 30 minutes |
| `python3.12 phase2.py` | The predators' test, about 3 minutes |
| `python3.12 final.py cross` | One part of the final evaluation, 1 to 4 minutes |
| `python3.12 final.py report` | Prints the saved results |
| `python3.12 record.py` | Re-records the days both websites play |

Training stages run in the order `predator1`, `whale1`, `predator2`, `whale2`,
with runs 1 to 3 of each. The trained policies are already in `results/`.
