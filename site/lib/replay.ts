import raw from "./results.json";

export type Style = "twap" | "random" | "patient" | "whale";
export type Hunt = "" | "+" | "*";
export type Interval = [mean: number, low: number, high: number];
export interface Run {
  mid: number[]; bids: number[][]; asks: number[][]; left: number[];
  hunters?: number[][]; suspicion?: number[][];
  fills: [tick: number, lots: number, price: number][];
  side: 1 | -1; total: number; arrival: number; cost: number;
  /** The suspicion level that counts as certain, and the share traded by resting orders. */
  scale: number; rested: number;
}
export interface Day { seed: number; quiet: number[]; runs: Record<string, Run> }
export interface Cell { whale: string; predators: string; cost: Interval; profit: Interval; worst5: number; swept: number }
export interface Mark<T> { passed: boolean; margin: T }
export interface Final {
  cross: {
    days: number; cells: Cell[]; added: { whale: string; predators: string; added: Interval }[];
    marks: {
      whale_alone: Mark<Record<string, Interval>>; predator_earns: Mark<Interval>;
      whale_hides: Mark<Record<string, Interval>>; learning_helps: Mark<Record<string, Interval>>;
    };
  };
  early: { days: number; times: number[]; cells: { whale: string; size: number; auc: number[] }[] };
}

export const META = raw as unknown as {
  ticks: number; step: number; binWidth: number; size: number; enter: number; days: number;
  final: Final; hurts: Interval;
};
export const LAST = META.ticks / META.step - 1;
export const STYLES: Record<Style, string> = {
  twap: "Even", random: "Random", patient: "Patient", whale: "Learned",
};
export const HUNTS: Record<Hunt, string> = { "": "None", "+": "Rule-based", "*": "Learned" };

export const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
export const runKey = (style: Style, hunt: Hunt) => style + hunt;
export const peak = (values: number[]) => Math.max(...values.map(Math.abs));
export const signed = (x: number, digits = 0) =>
  x.toFixed(digits).replace(/^-(0(\.0+)?)$/, "$1").replace("-", "\u2212");

/** Value between recorded frames. */
export function at(a: number[], t: number) {
  const i = clamp(Math.floor(t), 0, LAST), j = Math.min(LAST, i + 1);
  return mix(a[i], a[j], t - i);
}

const costs = new WeakMap<Run, [number, number][]>();
/** Average cost so far in basis points, with the 0.1 tick fee. Stored fill
 *  prices are rounded, so the last value is the exact recorded result. */
export function costAt(run: Run, t: number): number | null {
  let list = costs.get(run);
  if (!list) {
    let lots = 0, value = 0;
    list = run.fills.map(([tick, n, price]) => {
      lots += n; value += n * price;
      return [tick / META.step, (1e4 * (run.side * (value / lots - run.arrival) + 0.1)) / run.arrival];
    });
    list[list.length - 1][1] = run.cost;
    costs.set(run, list);
  }
  let out: number | null = null;
  for (const [k, c] of list) { if (k > t + 0.2) break; out = c; }
  return out;
}

/** A predator is committed once it holds this many of its 60 lots. */
export const COMMITTED = 10;
export type Mood = "None today" | "Searching" | "Suspicious" | "Attacking" | "Fooled";
export function mood(run: Run, t: number): Mood {
  if (!run.hunters || !run.suspicion) return "None today";
  const i = clamp(Math.round(t), 0, LAST), held = run.hunters[i];
  if (held.some(h => Math.abs(h) >= COMMITTED))
    return run.side * held.reduce((a, b) => a + b, 0) >= 0 ? "Attacking" : "Fooled";
  return peak(run.suspicion[i]) > run.scale * 0.6 ? "Suspicious" : "Searching";
}
