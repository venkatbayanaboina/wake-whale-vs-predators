"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { LAST, META, clamp, peak } from "@/lib/replay";
import { useReplay } from "./ReplayProvider";

const SERIES = [["twap", "Even slices", "var(--even)"], ["whale", "Learned whale", "var(--learned)"]] as const;
const spotted = META.final.early.cells.find(c => c.whale === "whale 2" && c.size === 0.2)!.auc[0];

export default function Senses() {
  const { data, day, hunt, clock, seek } = useReplay(), team = hunt || "*", rules = team === "+", svg = useRef<SVGSVGElement>(null), head = useRef<SVGGElement>(null);
  const [box, setBox] = useState({ w: 0, h: 0 }), [aim, setAim] = useState<number | null>(null);
  useEffect(() => {
    if (!svg.current) return;
    const watch = new ResizeObserver(([e]) => setBox({ w: e.contentRect.width, h: e.contentRect.height }));
    watch.observe(svg.current);
    return () => watch.disconnect();
  }, []);
  const lines = useMemo(() => SERIES.map(([key, name, color]) => ({ name, color, values: data?.runs[key + team].suspicion?.map(v => (100 * peak(v)) / data.runs[key + team].scale) ?? [] })), [data, team]);
  const top = Math.max(rules ? 140 : 100, ...lines.flatMap(l => l.values)), wide = box.w > 620;
  const L = 48, R = wide ? 128 : 8, T = 10, B = 34, inner = Math.max(1, box.w - L - R);
  const x = (i: number) => L + (inner * i) / LAST, y = (v: number) => T + (box.h - B - T) * (1 - v / top);

  // The playhead follows the 3D replay.
  useEffect(() => {
    let id = 0;
    const loop = () => { head.current?.setAttribute("transform", `translate(${L + (inner * clock.current) / LAST} 0)`); id = requestAnimationFrame(loop); };
    loop();
    return () => cancelAnimationFrame(id);
  }, [clock, inner]);

  const frame = (e: React.PointerEvent) => clamp(Math.round(((e.clientX - svg.current!.getBoundingClientRect().left - L) / inner) * LAST), 0, LAST);
  const ends = lines.map(l => y(l.values[LAST] ?? 0));
  if (Math.abs(ends[0] - ends[1]) < 22) { const m = (ends[0] + ends[1]) / 2, s = ends[0] <= ends[1] ? -11 : 11; ends[0] = m + s; ends[1] = m - s; }
  const ready = box.w > 0 && lines.every(l => l.values.length);
  return <section className="band senses" id="senses"><div className="in">
    <div className="top"><h2>What gives the whale away</h2>
      <p>Predators see only public trades, prices and waiting orders. Even slices give themselves away by repeating the same order size all day. The learned whale waits for others to trade with it, so when it sells, the public record looks like buying.</p></div>
    <div className="plot">
      <svg ref={svg} role="img" aria-label="Predator suspicion through the day for even slices and the learned whale. Click to move the replay."
        onPointerMove={e => setAim(frame(e))} onPointerLeave={() => setAim(null)} onClick={e => seek(frame(e as unknown as React.PointerEvent))}>
        {ready && <>
          {rules && <rect x={L} y={y(top)} width={inner} height={y(100) - y(top)} fill="#ff6a4d" opacity={0.15} />}
          {[0, 25, 50, 75, 100].map(v => <g key={v}><line x1={L} x2={L + inner} y1={y(v)} y2={y(v)} stroke="#07323c" strokeOpacity={v ? 0.12 : 0.4} /><text x={L - 10} y={y(v) + 5} textAnchor="end">{v}%</text></g>)}
          {rules && <><line x1={L} x2={L + inner} y1={y(100)} y2={y(100)} stroke="var(--rust)" strokeWidth={2} />
            <text className="name" x={L + 10} y={y(100) - 10}>Attack line</text></>}
          <text x={L} y={box.h - 6}>Open</text><text x={L + inner} y={box.h - 6} textAnchor="end">Close</text>
          <g ref={head}><line y1={T} y2={box.h - B} stroke="#07323c" strokeWidth={1.5} strokeDasharray="2 5" strokeLinecap="round" /></g>
          {lines.map((l, i) => <g key={l.name}>
            <path d={l.values.map((v, k) => `${k ? "L" : "M"}${x(k).toFixed(1)} ${y(v).toFixed(1)}`).join("")} fill="none" stroke={l.color} strokeWidth={2.6} strokeLinejoin="round" />
            {wide && <text className="name" x={L + inner + 12} y={ends[i] + 5}>{l.name}</text>}
            {aim !== null && <circle cx={x(aim)} cy={y(l.values[aim])} r={5.5} fill={l.color} stroke="#d3e7e1" strokeWidth={2} />}
          </g>)}
          {aim !== null && <line x1={x(aim)} x2={x(aim)} y1={T} y2={box.h - B} stroke="#07323c" strokeOpacity={0.4} />}
        </>}
      </svg>
      {ready && aim !== null && <div className="tip on" style={{ left: clamp(x(aim) + 14, 0, box.w - 200), top: T }}>
        {lines.map(l => <div key={l.name}>{l.name}<b>{Math.round(l.values[aim])}%</b></div>)}
      </div>}
    </div>
    <p className="note">Market day {day + 1}, the most suspicious of the three {rules ? "rule-based" : "learned"} predators.{!wide && " Blue is even slices, amber is the learned whale."} {rules ? "At 100% they start to attack." : "At 100% they would trade their full limit."} The dotted line is the replay above; click the chart to move it.</p>
    <div className="aside"><h3>Unhunted is not unseen</h3><p>A detector trained to spot this whale tells its days from quiet ones {Math.round(100 * spotted)}% of the time, using only the first {Math.round((100 * META.final.early.times[0]) / META.ticks)}% of the day. The predators simply found no profit in chasing it.</p></div>
  </div></section>;
}
