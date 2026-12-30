"""Draws the README's graphics from the saved results: python3.12 docs/make_graphics.py"""
import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
INK, SOFT, FOAM, HAIR, CARD = "#07323c", "#3d626a", "#eef6f1", "#c3d8d3", "#ffffff"
DEEP, CORAL, RUST, BLUE, GOLD, GREY = "#052f3a", "#ff6a4d", "#b8361a", "#0074a8", "#b06a00", "#8fa9a9"
W = 960


def read(name):
    return json.loads((RESULTS / name).read_text())


def text(x, y, s, size=17, fill=INK, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>'


def lines(x, y, rows, size=16, fill=SOFT, step=22, **k):
    return "".join(text(x, y + i * step, r, size, fill, **k) for i, r in enumerate(rows))


def box(x, y, w, h, fill=CARD, r=16, stroke="none"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>'


def draw(name, height, title, sub, body, back=FOAM, label=None):
    head = "" if not title else text(40, 58, title, 29, INK, 700) + text(40, 88, sub, 17, SOFT)
    (HERE / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" '
        f'aria-label="{escape(label or title)}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">'
        f'<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0 0L10 5L0 10z" fill="{SOFT}"/></marker>'
        f'<linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#1d8590"/><stop offset="1" stop-color="#04303c"/></linearGradient></defs>'
        f'<rect width="{W}" height="{height}" rx="22" fill="{back}"/>{head}{body}</svg>\n')


def arrow(d):
    return f'<path d="{d}" fill="none" stroke="{SOFT}" stroke-width="2.5" marker-end="url(#a)"/>'


cross = read("final/cross.json")
cost = {(c["whale"], c["predators"]): c["cost"][0] for c in cross["cells"]}
marks, test = cross["marks"], read("phase2.json")
hunted = test["sizes"][-1]["teams"][test["chosen"]]
passes = [*test["passed"].values(), *(m["passed"] for m in marks.values())]


def banner():
    wave = "".join(f'<path d="M0 {y}q60 -{a} 120 0t120 0t120 0t120 0t120 0t120 0t120 0t120 0V340H0z" fill="#fff" opacity=".05"/>'
                   for y, a in ((210, 16), (238, 20), (268, 14)))
    wave = f'<clipPath id="c"><rect width="{W}" height="340" rx="22"/></clipPath><g clip-path="url(#c)">{wave}</g>'
    b = wave + text(48, 98, "Wake", 76, "#fff", 700)
    b += text(48, 140, "Can a whale cross the market without being hunted?", 25, "#fff", 600)
    b += lines(48, 172, ["A simulated stock market where a huge trader and the predators",
                         "chasing it both learn by trial and error."], 18, "#dcf1ec", 25)
    b += ('<g transform="translate(668 -14) scale(4.2)"><path d="M56 34c0-9-9-14-20-14-10 0-17 5-23 9-3-1-5-4-6-8-3 5-2 10 1 13-2 2-3 5-2 8 '
          '4-1 6-4 8-6 5 6 12 9 22 9 12 0 20-4 20-11z" fill="#eef6f1"/><circle cx="46" cy="33" r="1.6" fill="#052f3a"/></g>')
    facts = [(f"{cost['twap', 'round 2 unseen']:.1f} → {cost['whale 2', 'round 2 unseen']:.1f} bp", "even slices vs learned whale"),
             (f"{sum(passes)} of {len(passes)}", "pre-set checks passed"), ("1,000 days", "no lost cash or bad prices"),
             ("0 packages", "needed by the simulator")]
    for i, (big, small) in enumerate(facts):
        b += box(48 + i * 220, 232, 204, 82, "#04303c", 14) + text(64 + i * 220, 268, big, 24, "#fff", 700)
        b += text(64 + i * 220, 295, small, 13.5, "#c4dfda")
    draw("banner", 340, "", "", b, "url(#sea)", "Wake: a simulated market where a whale and its predators both learn")


def how():
    b = box(40, 122, 250, 236) + box(355, 122, 250, 236, DEEP) + box(670, 122, 250, 236)
    b += f'<rect x="40" y="122" width="250" height="7" rx="3.5" fill="{GOLD}"/><rect x="670" y="122" width="250" height="7" rx="3.5" fill="{RUST}"/>'
    b += text(62, 166, "The whale", 23, INK, 700) + lines(62, 196, ["Must trade a huge block", "before the day ends.", "", "Learns how fast to go and", "how much to leave waiting.", "", "Wants: the lowest cost"], step=23)
    b += text(377, 166, "The market", 23, "#fff", 700) + lines(377, 196, ["A real order book with", "price-time priority.", "", "Market makers, investors,", "trend followers and noise.", "", "2,000 moments a day"], fill="#c4dfda", step=23)
    b += text(692, 166, "The predators", 23, INK, 700) + lines(692, 196, ["Three traders who see only", "public trades and prices.", "", "Learn to spot the whale", "and trade ahead of it.", "", "Want: the highest profit"], step=23)
    b += arrow("M292 215H351") + arrow("M353 270H296") + arrow("M668 215H609") + arrow("M607 270H664")
    b += box(40, 382, 880, 66, "#dcebe5", 14) + text(62, 411, "Rule gate", 18, INK, 700)
    b += text(62, 434, "Every whale order passes through it: own side only, never more than it has left, never pulled early. No fake orders.", 15.5, SOFT)
    draw("how-it-works", 476, "How it works", "Both sides see only what a real trader could see. Neither is told the other is there.", b)


def costs():
    names = [("immediate", "All at once"), ("panic", "Panic at the close"), ("random", "Random slices"), ("almgren", "Almgren-Chriss"),
             ("volume", "Share of volume"), ("twap", "Even slices (TWAP)"), ("vwap", "Volume curve (VWAP)"),
             ("patient", "Patient rule, no learning"), ("whale 2", "Learned whale")]
    names.sort(key=lambda n: -cost[n[0], "round 2 unseen"])
    b, left, scale = "", 262, 590 / 70
    for i, (k, label) in enumerate(names):
        v, y, mine = cost[k, "round 2 unseen"], 118 + i * 40, k == "whale 2"
        w = max(3, v * scale)
        b += text(left - 14, y + 19, label, 17, INK, 700 if mine else 400, "end")
        b += f'<path d="M{left} {y}h{w - min(4, w / 2):.1f}q{min(4, w / 2)} 0 {min(4, w / 2)} 4v18q0 4 -{min(4, w / 2)} 4H{left}z" fill="{GOLD if mine else GREY}"/>'
        b += text(left + w + 10, y + 19, f"{v:.1f}", 17, INK, 700 if mine else 500)
    b += f'<path d="M{left} 110V{118 + len(names) * 40 - 6}" stroke="{SOFT}" stroke-width="1.5"/>'
    y = 118 + len(names) * 40 + 24
    b += lines(40, y, ["Averages over 120 unseen days, facing learned predators the whale never met. 1 bp is 0.01% of the value traded.",
                       "Compare the gaps, not the levels: luck on these days moves every bar together by up to about 5 bp."], 15.5)
    draw("cost", y + 48, "Patience is what makes it cheap", "Cost of trading 20% of a day's volume, in basis points (lower is better)", b)


def learning():
    x0, y0, w, h, top = 100, 420, 700, 270, 1.0
    gens = 25
    X = lambda g: x0 + w * g / gens
    Y = lambda v: y0 - h * v / top
    b = ""
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        b += f'<path d="M{x0} {Y(v):.1f}H{x0 + w}" stroke="{SOFT if v == 0 else HAIR}" stroke-width="{1.5 if v == 0 else 1}"/>'
        b += text(x0 - 12, Y(v) + 6, f"{v:.0%}", 15.5, SOFT, anchor="end")
    b += "".join(text(X(g), y0 + 26, str(g), 15.5, SOFT, anchor="middle") for g in (1, 5, 10, 15, 20, 25))
    b += text(x0 + w / 2, y0 + 52, "Rounds of practice", 16, SOFT, anchor="middle")
    for r in (1, 2, 3):
        pts = [(X(p["generation"]), Y(-p["validation"])) for p in read(f"whales/run-{r}.json")["history"] if "validation" in p]
        b += f'<path d="M{"L".join(f"{x:.1f} {y:.1f}" for x, y in pts)}" fill="none" stroke="{GOLD}" stroke-width="2.5" stroke-linejoin="round" opacity=".9"/>'
        b += "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{GOLD}" stroke="{FOAM}" stroke-width="2"/>' for x, y in pts)
    b += text(X(1) + 14, Y(1.0) - 10, "100% is roughly the cost of even slices", 15.5, SOFT)
    b += lines(816, Y(0.24) - 6, ["Three separate", "training runs"], 15.5, INK, 21)
    draw("learning", 496, "Watching the whale learn", "Cost on practice check days, compared with even slices", b)


def training():
    steps = [("1", "Predators", "learn to hunt", "rule-based whales", RUST), ("2", "Whale", "learns against", "those predators", GOLD),
             ("3", "Predators", "learn to hunt", "the learned whales", RUST), ("4", "Whale", "learns against", "both generations", GOLD)]
    b = ""
    for i, (n, who, a, c, col) in enumerate(steps):
        x = 40 + i * 226
        b += box(x, 118, 202, 138) + f'<circle cx="{x + 32}" cy="152" r="17" fill="{col}"/>' + text(x + 32, 158, n, 17, "#fff", 700, "middle")
        b += text(x + 60, 159, who, 21, INK, 700) + lines(x + 18, 202, [a, c], 17)
        if i < 3:
            b += arrow(f"M{x + 204} 187H{x + 222}")
    b += lines(40, 292, ["Each step is trained three separate times. The third set of predators is never shown to any whale,",
                         "so the final test uses opponents it has not met."], 16)
    draw("training", 338, "How they train", "Each side takes turns learning against the other", b)


def algorithm():
    steps = [("Perturb", ["12 random directions,", "each tried both ways:", "24 policies"]), ("Simulate", ["Every policy trades", "the same 24 new days:", "576 days a round"]),
             ("Rank", ["Scores become ranks,", "so one wild day", "cannot dominate"]), ("Update", ["Move towards what", "ranked higher, with", "an Adam-style step"])]
    b = ""
    for i, (name, rows) in enumerate(steps):
        x = 40 + i * 226
        b += box(x, 118, 202, 140) + text(x + 18, 152, name, 21, INK, 700) + lines(x + 18, 184, rows, 16, step=23)
        if i < 3:
            b += arrow(f"M{x + 204} 188H{x + 222}")
    b += arrow("M819 262V292H141V264") + text(480, 316, "repeat for 15 to 30 rounds", 16, SOFT, anchor="middle")
    b += box(40, 336, 880, 62, "#dcebe5", 14) + text(62, 362, "Every 5 rounds", 17, INK, 700)
    b += text(62, 385, "The current policy is scored on 72 fixed validation days. The best-scoring version is kept, not the last one.", 15.5, SOFT)
    draw("algorithm", 426, "One round of learning", "Evolution strategies: improve a policy by trying small random changes to it", b)


def checks():
    def ci(v, unit="", d=1):
        return f"{v[0]:+,.{d}f}{unit}  [{v[1]:,.{d}f}, {v[2]:,.{d}f}]"
    m = {k: v["margin"] for k, v in marks.items()}
    helps = m["learning_helps"]["round 2 unseen"]
    rows = [("Learned predators profit from even slices", ci(hunted["profit"]["twap"], "", 0), test["passed"]["earns"]),
            ("They add at least 1 bp to its cost", ci(hunted["added"]["twap"], " bp", 2), test["passed"]["hurts"]),
            ("Randomising avoids some of that damage", ci(hunted["avoided"], " bp", 2), test["passed"]["hideable"]),
            ("They earn more than rule-based predators", ci(m["predator_earns"], "", 0), marks["predator_earns"]["passed"]),
            ("Whale is cheaper than TWAP, Almgren-Chriss", ci(m["whale_alone"]["twap"], " bp"), marks["whale_alone"]["passed"]),
            ("Cheaper than random slices when hunted", ci(m["whale_hides"]["round 2 unseen"], " bp"), marks["whale_hides"]["passed"]),
            ("Cheaper than the unlearned patient rule", ci(helps, " bp"), marks["learning_helps"]["passed"])]
    b = text(40, 126, "Question", 15, SOFT, 600) + text(480, 126, "Measured  [95% range]", 15, SOFT, 600) + text(812, 126, "Result", 15, SOFT, 600)
    for i, (q, v, ok) in enumerate(rows):
        y = 140 + i * 48
        b += box(40, y, 880, 42, CARD, 10) + text(58, y + 27, q, 17) + text(480, y + 27, v, 16.5, SOFT)
        col = "#1a7a4c" if ok else RUST
        mark = f'M{812} {y + 21}l5 6l10 -12' if ok else f'M{813} {y + 15}l12 12m0 -12l-12 12'
        b += f'<path d="{mark}" fill="none" stroke="{col}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
        b += text(836, y + 27, "Passed" if ok else "Failed", 17, col, 700)
    y = 140 + len(rows) * 48 + 24
    b += lines(40, y, ["Pass marks were written before the results. Blocks are 20% of a day's volume, on 120 days nobody trained on.",
                       "Profit is in lots × ticks a day, for three predators together. Negative bp means cheaper."], 15.5)
    draw("checks", y + 44, f"Seven checks, {['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven'][passes.count(False)]} failures", "The failures are reported, not hidden", b)


def second():
    def saving(cells):
        got = {(c["whale"], c["predators"]): c["cost"][0] for c in cells}
        return got["twap", "round 2 unseen"] - got["patient", "round 2 unseen"]

    def gap(margins):
        v = margins["learning_helps"]["margin"]["round 2 unseen"]
        return f"{abs(v[0]):.1f} bp {'dearer' if v[0] > 0 else 'cheaper'}, 95% range {v[1]:+.1f} to {v[2]:+.1f}".replace("-", "\u2212")

    old = read("v1/final/cross.json")
    b = box(40, 118, 426, 236) + box(494, 118, 426, 236)
    b += text(62, 154, "How far one order moves the price", 19, INK, 700)
    b += text(516, 154, "What patience saves over even slices", 19, INK, 700)

    def bars(x, items, scale, unit, d):
        out = ""
        for i, (label, v, col) in enumerate(items):
            y = 178 + i * 66
            out += text(x, y + 14, label, 16, SOFT)
            out += f'<path d="M{x} {y + 24}h{v * scale - 4:.1f}q4 0 4 4v14q0 4 -4 4H{x}z" fill="{col}"/>'
            out += text(x + v * scale + 10, y + 41, f"{v:.{d}f} {unit}", 17, INK, 700)
        return out
    # Measured by calibrate_waiting.py.
    b += bars(62, [("A trade of 30 lots", 0.422, GREY), ("The same 30 lots left waiting", 0.125, BLUE)], 600, "ticks", 2)
    b += bars(516, [("First version: nobody noticed waiting orders", saving(old["cells"]), GREY),
                    ("Second version: traders react to them", saving(cross["cells"]), BLUE)], 15, "bp", 1)
    b += text(62, 332, "Set from published research on real markets", 15.5, SOFT) + text(516, 332, "20% block, hunted by unseen predators", 15.5, SOFT)
    b += text(40, 388, "Did learning beat simple patience? Not in either version.", 19, INK, 700)
    b += lines(40, 416, [f"First version: the learned whale was {gap(old['marks'])}.",
                         f"Second version: it was {gap(marks)}."], 16.5, SOFT, 25)
    draw("second-version", 466, "Waiting now has a price", "What changed between the two versions", b)


if __name__ == "__main__":
    for f in (banner, how, costs, learning, training, algorithm, checks, second):
        f()
    print(*sorted(p.name for p in HERE.glob("*.svg")))
