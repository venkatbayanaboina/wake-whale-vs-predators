"use strict";
{
const D = window.DATA, $ = id => document.getElementById(id);
const STYLES = { twap: "Even slices", random: "Random slices", panic: "Last-minute dump" };
const NAMES = { twap: "Even slices", random: "Random slices" };
const still = matchMedia("(prefers-reduced-motion:reduce)").matches;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const FOAM = "238,246,241", CORAL = css("--coral");
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const mix = (a, b, t) => a + (b - a) * t;
const LAST = D.days[0].quiet.length - 1;
const money = p => (p / 100).toFixed(2);

const S = { day: 0, style: "twap", hunt: true, t: LAST * 0.42, play: !still, speed: 1 };
const run = () => D.days[S.day].runs[S.style + (S.hunt ? "+" : "")];
const at = (a, t) => { const i = clamp(Math.floor(t), 0, LAST), j = Math.min(LAST, i + 1); return mix(a[i], a[j], t - i); };

/* cost so far includes the 0.1 tick fee, so the last value equals the recorded result */
const costs = new Map();
function costAt(r, t) {
  if (!costs.has(r)) {
    let q = 0, v = 0;
    costs.set(r, r.fills.map(([k, n, p]) => { q += n; v += n * p; return [k / D.step, 1e4 * (r.side * (v / q - r.arrival) + 0.1) / r.arrival]; }));
  }
  let out = null;
  for (const [k, c] of costs.get(r)) { if (k > t + 0.2) break; out = c; }
  return out;
}

/* ---------- drawing the animals: unit shapes, nose at x = 1, light from above ---------- */
const body = new Path2D("M1 .03C.97-.2.62-.35.16-.34C-.3-.33-.7-.15-1-.035L-1 .05C-.62.17-.3.31.18.32C.64.33 1 .2 1 .03Z");
const belly = new Path2D("M1 .06C.78.14.5.12.2.15C-.2.2-.6.13-1 .03L-1 .2L-.2.5L1 .5Z");
const fluke = new Path2D("M.06-.03C-.12-.07-.24-.2-.4-.31C-.37-.14-.33-.03-.29.01C-.33.06-.37.16-.41.27C-.24.2-.12.08.06.05Z");
const flip = new Path2D("M.02 0C.02.2-.12.4-.32.5C-.31.3-.27.12-.2 0Z");
const mouth = new Path2D("M.985.07C.86.12.72.11.58.17");
const pleats = new Path2D("M.88.17C.6.22.35.2.08.24M.76.24C.52.27.32.25.1.285");
const hunter = new Path2D("M1 0C.74-.15.36-.2.02-.17L-.9-.03L-.9.03C-.44.12.3.17 1 0Z");
const under = new Path2D("M1 .02C.5.06 0 .06-.9.01L-.9.2L1 .3Z");
const dorsal = new Path2D("M.2-.17C.08-.3-.02-.44-.12-.5C-.12-.36-.16-.24-.26-.13Z");
const tail = new Path2D("M.04 0C-.1-.12-.2-.28-.32-.42C-.29-.2-.24-.06-.2 0C-.23.08-.25.16-.29.25C-.18.17-.08.1.04.02Z");
const pec = new Path2D("M.2.09C.12.22 0 .34-.12.38C-.1.26-.06.16-.02.09Z");

function whale(c, x, y, s, time, tilt) {
  c.save(); c.translate(x, y); c.rotate(tilt); c.scale(s, s);
  c.save(); c.translate(-.97, 0); c.scale(1, .55 + .45 * Math.sin(time * 2.1)); c.fillStyle = "#b9d3cf"; c.fill(fluke); c.restore();
  c.fillStyle = "#e9f4ef"; c.fill(body);
  c.save(); c.clip(body); c.fillStyle = "#b5d0cc"; c.fill(belly); c.restore();
  c.strokeStyle = "#86aaa9"; c.lineWidth = .014; c.lineCap = "round"; c.stroke(pleats); c.stroke(mouth);
  c.fillStyle = "#0b3f4b"; c.beginPath(); c.arc(.67, .035, .027, 0, 7); c.fill();
  c.save(); c.translate(.36, .17); c.rotate(.18 * Math.sin(time * 1.3)); c.fillStyle = "#9dbfbc"; c.fill(flip); c.restore();
  c.restore();
}
function shark(c, x, y, s, time, heat, tilt) {
  const top = heat > .99 ? CORAL : heat > .5 ? "#d79a86" : "#86aeb0";
  const low = heat > .99 ? "#ffc0ae" : heat > .5 ? "#edcabe" : "#b4cfce";
  c.save(); c.translate(x, y); c.rotate(tilt); c.scale(s, s); c.fillStyle = top;
  c.save(); c.translate(-.88, 0); c.scale(.7 + .3 * Math.sin(time * 5), 1); c.fill(tail); c.restore();
  c.fill(dorsal); c.fill(hunter);
  c.save(); c.clip(hunter); c.fillStyle = low; c.fill(under); c.restore();
  c.fillStyle = top; c.fill(pec);
  c.fillStyle = "#0b2f38"; c.beginPath(); c.arc(.7, -.035, .03, 0, 7); c.fill();
  c.restore();
}

/* ---------- the scene ---------- */
const canvas = $("scene"), c = canvas.getContext("2d"), deck = document.querySelector(".deck"), titleBox = document.querySelector(".title");
let W = 0, H = 0, top0 = 0, floor0 = 0, water, sun, view = null, hover = null;
function size() {
  const r = canvas.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1);
  W = r.width; H = r.height; canvas.width = W * d; canvas.height = H * d; c.setTransform(d, 0, 0, d, 0, 0);
  const box = $("sea").getBoundingClientRect();
  top0 = titleBox.getBoundingClientRect().bottom - box.top + 34;
  floor0 = deck.getBoundingClientRect().top - box.top - 26;
  water = c.createLinearGradient(0, 0, 0, floor0);
  water.addColorStop(0, "#16798a"); water.addColorStop(.5, "#0a5a69"); water.addColorStop(1, "#063a46");
  sun = c.createLinearGradient(0, 0, 0, floor0); sun.addColorStop(0, "rgba(200,240,232,.09)"); sun.addColorStop(1, "rgba(200,240,232,0)");
  view = null; draw(performance.now());
}
const swim = [0, 0, 0];
function draw(now) {
  if (!W) return;
  const time = still && !S.play ? 1 : now / 1000, r = run(), q = D.days[S.day].quiet, t = S.t;
  const N = W > 900 ? 150 : W > 560 ? 105 : 64, px = W * (W > 700 ? .7 : .58) / N, nowX = N * px;
  const X = i => nowX - (t - i) * px, first = Math.max(0, Math.floor(t - N) - 1), last = Math.floor(t);

  let lo = 1e9, hi = -1e9;
  for (let i = Math.max(first, 0); i <= Math.min(LAST, last + 1); i++) { lo = Math.min(lo, r.mid[i], q[i]); hi = Math.max(hi, r.mid[i], q[i]); }
  const mid = (lo + hi) / 2, half = Math.max(24, (hi - lo) / 2 + 13);
  if (!view || !S.play) view = { mid, half }; else { view.mid += (mid - view.mid) * .06; view.half += (half - view.half) * .06; }
  const cy = (top0 + floor0) / 2, k = (floor0 - top0) / 2 / view.half, Y = p => cy - (p - view.mid) * k;

  c.fillStyle = water; c.fillRect(0, 0, W, H);
  for (let i = 0; i < 5; i++) {                       // sunlight
    const x = W * (.1 + i * .23) + Math.sin(time * .16 + i * 2) * 34, w = 34 + 26 * (i % 3);
    c.fillStyle = sun; c.globalAlpha = .8 + .2 * Math.sin(time * .4 + i);
    c.beginPath(); c.moveTo(x, 0); c.lineTo(x + w, 0); c.lineTo(x + w * 2.6 - 190, floor0); c.lineTo(x - 210, floor0); c.fill();
  }
  c.globalAlpha = 1;

  /* resting orders around the price: brighter means more lots waiting */
  c.save(); c.beginPath(); c.rect(0, top0 - 24, nowX, floor0 - top0 + 40); c.clip();
  for (let i = first; i <= last; i++) {
    const x = X(i), m = r.mid[i];
    for (let b = 0; b < r.bids[i].length; b++) {
      const h = D.binWidth * k;
      for (const [lots, y] of [[r.asks[i][b], Y(m + (b + 1) * D.binWidth)], [r.bids[i][b], Y(m - b * D.binWidth)]])
        if (lots) { c.fillStyle = `rgba(150,226,214,${Math.min(.3, lots / 330).toFixed(3)})`; c.fillRect(x, y, px + .6, h); }
    }
  }

  /* the wake: the gap between this day and the same day without the whale */
  const pts = []; for (let i = first; i <= last; i++) pts.push(i); pts.push(t);
  c.beginPath(); pts.forEach(i => c.lineTo(X(i), Y(at(r.mid, i)))); [...pts].reverse().forEach(i => c.lineTo(X(i), Y(at(q, i))));
  c.fillStyle = `rgba(${FOAM},.2)`; c.fill();
  c.lineJoin = "round"; c.beginPath(); pts.forEach(i => c.lineTo(X(i), Y(at(q, i))));
  c.setLineDash([2, 7]); c.lineCap = "round"; c.lineWidth = 2.2; c.strokeStyle = `rgba(${FOAM},.8)`; c.stroke(); c.setLineDash([]);
  c.beginPath(); pts.forEach(i => c.lineTo(X(i), Y(at(r.mid, i)))); c.lineWidth = 2.6; c.strokeStyle = "#fff"; c.stroke();

  /* each trade the whale makes, sized by lots */
  for (const [tick, n, p] of r.fills) {
    const i = tick / D.step; if (i < first || i > t) continue;
    const age = t - i, x = X(i), y = Y(p), rad = clamp(Math.sqrt(n) * .8, 1.6, 11);
    c.fillStyle = "rgba(255,255,255,.72)"; c.beginPath(); c.arc(x, y, rad, 0, 7); c.fill();
    if (age < 5) { c.strokeStyle = `rgba(255,255,255,${.6 * (1 - age / 5)})`; c.lineWidth = 1.5; c.beginPath(); c.arc(x, y, rad + age * 5, 0, 7); c.stroke(); }
  }
  c.restore();

  /* animals */
  const left = at(r.left, t) / r.total, L = clamp(W * .085, 44, 118) * (.42 + .58 * Math.sqrt(left));
  const y = Y(at(r.mid, t)), slope = clamp((Y(at(r.mid, t)) - Y(at(r.mid, Math.max(0, t - 6)))) / (6 * px), -.6, .6) * .45;
  const wx = nowX + L * 1.02, wy = y + Math.sin(time * 1.1) * 2.5;
  const labels = [];
  if (S.hunt) {
    const sus = r.suspicion, held = r.hunters, i = clamp(Math.round(t), 0, LAST);
    for (let n = 0; n < sus[i].length; n++) {
      const level = clamp(Math.abs(sus[i][n]) / D.enter, 0, 1), on = held[i][n] !== 0;
      swim[n] += ((on ? 1 : level * .8) - swim[n]) * (S.play ? .05 : 1);
      const away = mix(W > 700 ? 380 : 190, 78, swim[n]) + n * 34, lane = [74, -72, 122][n] * (H < 720 || W < 560 ? .78 : 1);
      const sx = wx - away, sy = clamp(y + lane + Math.sin(time * .9 + n * 2) * 7, top0 - 10, floor0 - 6);
      shark(c, sx, sy, clamp(W * .036, 25, 46), time + n, on ? 1 : level * .8, Math.sin(time * .9 + n * 2 + 1.5) * .06);
    }
  }
  whale(c, wx, wy, L, time, slope);

  /* labels */
  const F = '"Avenir Next",Avenir,"Segoe UI",system-ui,sans-serif';
  c.font = `500 14px ${F}`; c.textBaseline = "middle"; c.fillStyle = "rgba(238,246,241,.85)"; c.textAlign = "right";
  const stepP = view.half > 60 ? 40 : view.half > 30 ? 20 : 10;
  for (let p = Math.ceil((view.mid - view.half) / stepP) * stepP; p < view.mid + view.half; p += stepP) {
    const yy = Y(p); if (yy < top0 - 6 || yy > floor0 + 4 || W < 700 && (Math.abs(yy - wy) < L * .4 || Math.abs(yy - Y(at(q, t))) < 34)) continue;
    c.fillText(money(p), W - 16, yy);
  }
  const gap = Math.abs(Y(at(q, t)) - y);
  if (gap > 26) {
    const yy = Y(at(q, t)), text = W > 560 ? "Price without the whale" : "Without the whale";
    c.textAlign = "left"; c.fillStyle = "#fff"; c.font = `600 15px ${F}`;
    c.fillText(text, nowX + 10, yy + (gap < L * .45 ? Math.sign(yy - y) * (L * .45 - gap + 10) : 0));
  }
  if (hover && hover.x < nowX) {
    const i = clamp(Math.round(t - (nowX - hover.x) / px), 0, last), x = X(i);
    c.strokeStyle = "rgba(255,255,255,.55)"; c.lineWidth = 1; c.beginPath(); c.moveTo(x, top0 - 10); c.lineTo(x, floor0 + 10); c.stroke();
    tip($("tip"), x, hover.y, W, [["Price", money(r.mid[i])], ["Without the whale", money(q[i])], ["Left to trade", r.left[i].toLocaleString("en") + " lots"], ...(S.hunt ? [["Suspicion", most(r, i).toFixed(1) + " of " + D.enter]] : [])], `${Math.round(100 * i / LAST)}% through the day`);
  } else $("tip").style.opacity = 0;
}
const most = (r, i) => Math.max(...r.suspicion[i].map(Math.abs));
function tip(el, x, y, w, rows, head) {
  el.replaceChildren(Object.assign(document.createElement("div"), { textContent: head }));
  for (const [a, b] of rows) { const d = document.createElement("div"), v = document.createElement("b"); v.textContent = b; d.append(a + " ", v); el.append(d); }
  el.style.opacity = 1;
  const bw = el.offsetWidth, left = x + 14 + bw > w - 8 ? x - bw - 14 : x + 14;
  el.style.transform = `translate(${Math.max(8, left)}px,${Math.max(8, y - el.offsetHeight - 10)}px)`;
}

/* ---------- readouts and controls ---------- */
let shown = "";
function readouts() {
  const r = run(), i = clamp(Math.round(S.t), 0, LAST), cost = costAt(r, S.t);
  const pull = r.side * (at(r.mid, S.t) - at(D.days[S.day].quiet, S.t));
  const holding = S.hunt && r.hunters[i].some(Boolean), level = S.hunt ? most(r, i) : 0;
  const state = !S.hunt ? "None today" : holding ? "Attacking" : level > D.enter * .6 ? "Suspicious" : "Searching";
  const key = [r.left[i], cost, pull.toFixed(0), state].join();
  if (key !== shown) {
    shown = key;
    $("vleft").textContent = r.left[i].toLocaleString("en") + " lots";
    $("vcost").textContent = cost === null ? "No trades yet" : cost.toFixed(1).replace("-", "−") + " bp";
    $("vwake").textContent = pull.toFixed(0).replace(/^-0$/, "0").replace("-", "−") + " bp";
    $("vpred").textContent = state; $("vpred").className = holding ? "hot" : "";
  }
  $("at").value = S.t; $("at").style.setProperty("--p", 100 * S.t / LAST + "%");
}
function label() {
  const r = run();
  $("brief").textContent = `This whale must ${r.side > 0 ? "buy" : "sell"} ${r.total.toLocaleString("en")} lots before the close, a fifth of a normal day's trading. Predators watch for its wake.`;
  $("lleft").textContent = r.side > 0 ? "Left to buy" : "Left to sell";
  $("play").textContent = S.play ? "Pause" : S.t >= LAST ? "Replay" : "Play";
  for (const b of $("style").children) b.setAttribute("aria-pressed", b.dataset.k === S.style);
}
function change() { view = null; label(); readouts(); draw(performance.now()); }
const button = (k, text, go) => { const b = document.createElement("button"); b.dataset.k = k; b.textContent = text; b.onclick = go; return b; };
$("style").append(...Object.entries(STYLES).map(([k, v]) => button(k, v, () => { S.style = k; change(); suspicion(); })));
D.days.forEach((d, i) => $("day").add(new Option(`Market day ${i + 1}`, i)));
$("day").onchange = e => { S.day = +e.target.value; change(); suspicion(); };
$("hunt").onchange = e => { S.hunt = e.target.checked; change(); };
$("speed").onchange = e => { S.speed = +e.target.value; };
$("at").max = LAST; $("at").oninput = e => { S.t = +e.target.value; change(); };
const toggle = () => { if (!S.play && S.t >= LAST) S.t = 0; S.play = !S.play; change(); };
$("play").onclick = toggle;
addEventListener("keydown", e => { if (e.code === "Space" && (e.target === document.body)) { e.preventDefault(); toggle(); } });
$("sea").addEventListener("pointermove", e => {
  const b = $("sea").getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
  hover = y > top0 - 20 && y < floor0 + 20 ? { x, y } : null; if (!S.play) draw(performance.now());
});
$("sea").addEventListener("pointerleave", () => { hover = null; if (!S.play) draw(performance.now()); });

let before = 0, visible = true;
function loop(now) {
  requestAnimationFrame(loop);
  const dt = Math.min(.1, (now - before) / 1000); before = now;
  if (!visible) return;
  if (S.play) {
    S.t = Math.min(LAST, S.t + dt * 8 * S.speed);
    if (S.t >= LAST) { S.play = false; label(); }
    readouts();
  }
  if (!still || S.play) draw(now);
}

/* ---------- results ---------- */
let chosen = D.results.sizes.length - 1;
const pct = x => Math.round(x * 100) + "%", bp = x => x.toFixed(1) + " bp";
function results() {
  const R = D.results.sizes[chosen], a = R.strategies.twap, b = R.strategies.random;
  for (const e of $("size").children) e.setAttribute("aria-pressed", +e.dataset.k === chosen);
  $("story").textContent = `When the block is ${pct(R.size)} of a normal day, predators attack an evenly sliced order on ${Math.round(a.spotted[0])}% of days, yet that adds only ${a.added[0].toFixed(2)} bp to its cost. Random slices are attacked on ${Math.round(b.spotted[0])}% of days, but cost ${R.hiding[0].toFixed(1)} bp more to trade.`;
  $("why").textContent = "The likely reason: random slicing sometimes sends a very large order, which eats deeper into the waiting orders.";
  const rows = [["Even slices, no predators", a.alone[0], 0, "--even"], ["Even slices, hunted", a.alone[0], a.added[0], "--even"], ["Random slices, hunted", b.alone[0], b.added[0], "--random"]];
  const max = Math.max(...D.results.sizes.flatMap(s => Object.values(s.strategies).map(v => v.hunted[0])));
  if (!$("bars").children.length) $("bars").innerHTML = rows.map(() => '<div class="bar"><div><span></span><strong class="num"></strong></div><div class="track"><i></i><i style="--c:var(--rust)"></i></div></div>').join("");
  rows.forEach(([name, base, add, col], i) => {
    const el = $("bars").children[i], [x, y] = el.querySelectorAll("i");
    el.querySelector("span").textContent = name; el.querySelector("strong").textContent = bp(base + add);
    x.style.setProperty("--c", `var(${col})`); x.style.width = 100 * base / max + "%";
    y.style.width = add >= .005 ? `max(3px,${100 * add / max}%)` : "0"; y.title = `Added by predators: ${add.toFixed(2)} bp`;
  });
  $("facts").replaceChildren(...[[Math.round(a.spotted[0]) + "%", "of days, predators attacked the even slices"], [Math.round(b.spotted[0]) + "%", "of days, they attacked the random slices"], [Math.round(R.idle_spotted[0]) + "%", "of days, they attacked when there was no whale at all"]].map(([n, text]) => {
    const d = document.createElement("div"), s = document.createElement("strong"), p = document.createElement("p"); s.className = "num"; s.textContent = n; p.textContent = text; d.append(s, p); return d;
  }));
}
$("size").append(...D.results.sizes.map((s, i) => button(i, `${pct(s.size)} of volume`, () => { chosen = i; results(); })));
{
  const cell = v => `<td class="num">${v[0].toFixed(2)}<br><span class="note">${v[1].toFixed(2)} to ${v[2].toFixed(2)}</span></td>`;
  $("table").innerHTML = "<thead><tr><th>Block and style</th><th>Cost alone, bp</th><th>Cost hunted, bp</th><th>Added by predators, bp</th><th>Days attacked, %</th></tr></thead><tbody>" +
    D.results.sizes.flatMap(s => Object.entries(s.strategies).map(([k, v]) => `<tr><td>${pct(s.size)}, ${NAMES[k].toLowerCase()}</td>${cell(v.alone)}${cell(v.hunted)}${cell(v.added)}${cell(v.spotted)}</tr>`)).join("") + "</tbody>";
  const p = document.createElement("p"); p.className = "note"; p.style.marginTop = "14px";
  p.textContent = `Averages over ${D.results.sessions} simulated days not used for tuning; small figures are 95% intervals. Total costs swing with each day's luck, so compare styles by their differences, which use the same days.`;
  $("table").parentNode.after(p);
}

/* ---------- suspicion chart ---------- */
const svg = $("sus"); let geo = null;
function suspicion() {
  const w = svg.clientWidth, h = svg.clientHeight; if (!w) return;
  const runs = D.days[S.day].runs, series = ["twap", "random"].map(k => [k, runs[k + "+"].suspicion.map(s => Math.max(...s.map(Math.abs)))]);
  const top = Math.max(8, ...series.flatMap(s => s[1])) , R = w > 620 ? 124 : 8, L = 26, B = 32;
  const x = i => L + (w - L - R) * i / LAST, y = v => 10 + (h - B - 10) * (1 - v / top);
  geo = { x, y, w, h, L, R, B, series };
  const path = a => a.map((v, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1)).join("");
  let ends = series.map(s => y(s[1][LAST])); if (Math.abs(ends[0] - ends[1]) < 22) { const m = (ends[0] + ends[1]) / 2, up = ends[0] <= ends[1]; ends = up ? [m - 11, m + 11] : [m + 11, m - 11]; }
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.innerHTML = [0, 2, 4, 6, 8].filter(v => v <= top).map(v => `<line x1="${L}" x2="${w - R}" y1="${y(v)}" y2="${y(v)}" stroke="#07323c" stroke-opacity="${v ? .12 : .4}"/><text x="${L - 10}" y="${y(v) + 5}" text-anchor="end">${v}</text>`).join("") +
    `<rect x="${L}" y="${y(top)}" width="${w - L - R}" height="${y(D.enter) - y(top)}" fill="#ff6a4d" opacity=".16"/><line x1="${L}" x2="${w - R}" y1="${y(D.enter)}" y2="${y(D.enter)}" stroke="#b8361a" stroke-width="2"/><text class="name" x="${L + 10}" y="${y(D.enter) - 10}">Attack line</text>` +
    `<text x="${L}" y="${h - 6}">Open</text><text x="${w - R}" y="${h - 6}" text-anchor="end">Close</text>` +
    series.map(([k, a], i) => `<path d="${path(a)}" fill="none" stroke="var(--${k === "twap" ? "even" : "random"})" stroke-width="2.4" stroke-linejoin="round"/>` + (R > 20 ? `<text class="name" x="${w - R + 12}" y="${ends[i] + 5}">${NAMES[k]}</text>` : "")).join("") + '<g id="cross"></g>';
  const peak = series.map(s => Math.max(...s[1]).toFixed(1));
  $("susnote").textContent = `Market day ${S.day + 1}, highest suspicion of the three predators. Peak: even slices ${peak[0]}, random slices ${peak[1]}.` + (R > 20 ? "" : " Blue is even slices, amber is random slices.");
}
const cross = e => {
  if (!geo) return; const b = svg.getBoundingClientRect(), i = clamp(Math.round((e.clientX - b.left - geo.L) / (geo.w - geo.L - geo.R) * LAST), 0, LAST);
  $("cross").innerHTML = `<line x1="${geo.x(i)}" x2="${geo.x(i)}" y1="10" y2="${geo.h - geo.B}" stroke="#07323c" stroke-opacity=".5"/>` + geo.series.map(([k, a]) => `<circle cx="${geo.x(i)}" cy="${geo.y(a[i])}" r="5" fill="var(--${k === "twap" ? "even" : "random"})" stroke="#d3e7e1" stroke-width="2"/>`).join("");
  tip($("tip2"), geo.x(i), e.clientY - b.top, geo.w, geo.series.map(([k, a]) => [NAMES[k], a[i].toFixed(1)]), `${Math.round(100 * i / LAST)}% through the day`);
};
svg.addEventListener("pointermove", cross); svg.addEventListener("pointerdown", cross);
svg.addEventListener("pointerleave", () => { $("tip2").style.opacity = 0; $("cross").replaceChildren(); });

/* the page must agree with the recorded results */
for (const d of D.days) for (const [k, r] of Object.entries(d.runs)) {
  const mine = costAt(r, 1e9); if (Math.abs(mine - r.cost) > .06) console.error("cost mismatch", d.seed, k, mine, r.cost);
}
label(); results(); readouts();
const seaSize = new ResizeObserver(size); seaSize.observe($("sea")); seaSize.observe(titleBox);
const susSize = new ResizeObserver(suspicion); susSize.observe(svg);
const seen = new IntersectionObserver(e => { visible = e[0].isIntersecting; }); seen.observe(canvas);
requestAnimationFrame(loop);
}
