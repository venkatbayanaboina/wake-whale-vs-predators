"use client";
import { MotionConfig, motion } from "motion/react";
import { useState } from "react";
import { type Interval, META, signed } from "@/lib/replay";
import Segmented from "./Segmented";

const { cross } = META.final, { marks } = cross;
const TEAMS = { none: "None", scripted: "Rule-based", "round 2 unseen": "Learned" } as const;
type Team = keyof typeof TEAMS;
const STYLES = [
  ["random", "Random slices"], ["almgren", "Front-loaded"], ["twap", "Even slices"],
  ["patient", "Patient, not learned"], ["whale 2", "Learned"],
] as const;
const cell = (whale: string, team: Team) => cross.cells.find(c => c.whale === whale && c.predators === team)!;
const longest = Math.max(...STYLES.flatMap(([k]) => (Object.keys(TEAMS) as Team[]).map(t => cell(k, t).cost[0])));
const glide = { type: "spring", stiffness: 120, damping: 22 } as const;
const span = (v: Interval, digits = 1) => `${signed(v[1], digits)} to ${signed(v[2], digits)}`;

const alone = marks.whale_alone.margin.twap, earns = marks.predator_earns.margin, hides = marks.whale_hides.margin["round 2 unseen"], helps = marks.learning_helps.margin["round 2 unseen"];
const CHECKS: [boolean, string, string][] = [
  [marks.whale_alone.passed, "The learned whale trades more cheaply than even or front-loaded slices", `${(-alone[0]).toFixed(1)} bp cheaper than even slices, with no predators`],
  [marks.whale_hides.passed, "It beats random slices against predators it never met", `${(-hides[0]).toFixed(1)} bp cheaper`],
  [marks.predator_earns.passed, "Learned predators earn more than rule-based ones", `Hunting even slices, on days neither had seen. The gap in daily profit could be luck (${span(earns, 0)})`],
  [META.hurts[1] > 1, "Learned predators add at least 1 bp to the cost of even slices", `They added ${META.hurts[0].toFixed(2)} bp`],
  [marks.learning_helps.passed, "Learning beats plain patience", `${Math.abs(helps[0]).toFixed(1)} bp ${helps[0] < 0 ? "cheaper" : "dearer"} on average, which could be luck (${span(helps)})`],
];

export default function Results() {
  const [team, setTeam] = useState<Team>("round 2 unseen"), whale = cell("whale 2", "round 2 unseen").cost[0];
  return <MotionConfig reducedMotion="user"><section className="band" id="result"><div className="in">
    <div className="lead">
      <div>
        <h2>The whale learned to be patient.</h2>
        <p>It taught itself to rest its orders and let others come to it. That cut the cost of a block worth a fifth of the day&rsquo;s trading from {cell("twap", "round 2 unseen").cost[0].toFixed(1)} bp to {whale.toFixed(1)} bp, and predators made nothing from it.</p>
        <p>But a simple whale with the same habit and no learning does about as well, at {cell("patient", "round 2 unseen").cost[0].toFixed(1)} bp.</p>
        <p className="note">Expect far less in a real market. Traders here do react to a large order left waiting, but only in one simple way taken from a published study.</p>
      </div>
      <div>
        <div className="pick"><span>Predators</span>
          <Segmented id="team" className="light" label="Predators" value={team} onChange={setTeam}
            options={(Object.keys(TEAMS) as Team[]).map(k => ({ value: k, text: TEAMS[k] }))} /></div>
        <div className="bars">{STYLES.map(([k, name]) => {
          const cost = cell(k, team).cost[0];
          return <div key={k}>
            <p><span>{name}</span><strong>{signed(cost, 1)} bp</strong></p>
            <div className="track"><motion.i style={{ background: k === "whale 2" ? "var(--learned)" : "var(--even)" }} initial={false}
              animate={{ width: `${Math.max(0, (100 * cost) / longest)}%` }} transition={glide} /></div>
          </div>;
        })}</div>
        <p className="note">Average cost in basis points (1 bp = 0.01%) against the price when the order began, over {cross.days} days nobody trained on. Lower is better; below zero beats the starting price.</p>
      </div>
    </div>
    <h3 className="checks">Checks written down before the results</h3>
    <ul className="marks">{CHECKS.map(([ok, title, detail]) => <li key={title}>
      <span className={ok ? "ok" : "no"}>{ok ? "✓ Passed" : "✕ Failed"}</span><div><b>{title}</b><p>{detail}</p></div>
    </li>)}</ul>
    <details><summary>See every number</summary>
      <div className="scroll"><table>
        <thead><tr><th>Whale</th><th>Predators</th><th>Cost, bp</th><th>Added by predators, bp</th><th>Predators&rsquo; profit a day</th></tr></thead>
        <tbody>{STYLES.flatMap(([k, name]) => (Object.keys(TEAMS) as Team[]).map(t => {
          const c = cell(k, t), added = cross.added.find(a => a.whale === k && a.predators === t)?.added;
          return <tr key={k + t}><td>{name}</td><td>{TEAMS[t]}</td><td>{signed(c.cost[0], 2)}<small>{span(c.cost)}</small></td>
            <td>{added ? <>{signed(added[0], 2)}<small>{span(added, 2)}</small></> : "\u2013"}</td>
            <td>{t === "none" ? "\u2013" : <>{signed(c.profit[0])}<small>{span(c.profit, 0)}</small></>}</td></tr>;
        }))}</tbody>
      </table></div>
      <p className="note">Small figures are 95% intervals. Total costs swing with each day&rsquo;s luck, so the checks compare styles on the same days. Profit is in lots times ticks, for all three predators together.</p>
    </details>
  </div></section></MotionConfig>;
}
