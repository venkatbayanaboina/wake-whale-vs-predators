"use client";
import { MotionConfig } from "motion/react";
import dynamic from "next/dynamic";
import { Component, type ReactNode, useEffect, useRef, useState } from "react";
import { HUNTS, type Hunt, LAST, META, STYLES, type Style, at, clamp, costAt, mood, signed } from "@/lib/replay";
import { useReplay } from "./ReplayProvider";
import Segmented from "./Segmented";

const Scene = dynamic(() => import("./Scene"), { ssr: false });

/** If 3D is unavailable the numbers, controls and charts still work. */
class Safe extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() { return { broken: true }; }
  render() {
    return this.state.broken ? <p className="notice">This browser could not start the 3D view. The numbers and charts still work.</p> : this.props.children;
  }
}

function Readouts() {
  const { run, data, clock } = useReplay(), [t, setT] = useState(clock.current);
  useEffect(() => {
    let id = 0, last = 0;
    const loop = (now: number) => { if (now - last > 90) { last = now; setT(clock.current); } id = requestAnimationFrame(loop); };
    id = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(id);
  }, [clock]);
  const i = clamp(Math.round(t), 0, LAST), cost = run && costAt(run, t), state = run ? mood(run, t) : "Searching";
  const cells: [string, string, string?][] = run && data ? [
    [run.side > 0 ? "Left to buy" : "Left to sell", `${run.left[i].toLocaleString("en")} lots`],
    ["Cost so far", cost === null ? "None yet" : `${signed(cost, 1)} bp`],
    ["Whale moved price", `${signed(run.side * (at(run.mid, t) - at(data.quiet, t)))} bp`],
    ["Predators", state, state === "Attacking" ? "hot" : ""],
  ] : ["Left to trade", "Cost so far", "Whale moved price", "Predators"].map(x => [x, "\u2013"]);
  return <dl className="read">{cells.map(([name, value, tone]) => <div key={name}><dt>{name}</dt><dd className={tone}>{value}</dd></div>)}</dl>;
}

function Scrubber() {
  const { clock, seek } = useReplay(), ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    let id = 0;
    const loop = () => {
      if (ref.current) { ref.current.value = String(clock.current); ref.current.style.setProperty("--p", `${(100 * clock.current) / LAST}%`); }
      id = requestAnimationFrame(loop);
    };
    loop();
    return () => cancelAnimationFrame(id);
  }, [clock]);
  return <input ref={ref} id="time" className="time" type="range" min={0} max={LAST} step="any" defaultValue={clock.current}
    aria-label="Time of day" onChange={e => seek(+e.target.value)} />;
}

export default function Hero() {
  const { day, style, hunt, speed, playing, run, failed, clock, set, toggle, retry } = useReplay();
  const header = useRef<HTMLElement>(null), label = useRef<HTMLDivElement>(null), tip = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  useEffect(() => {
    if (!header.current) return;
    const watch = new IntersectionObserver(([e]) => setVisible(e.isIntersecting));
    watch.observe(header.current);
    return () => watch.disconnect();
  }, []);
  const ended = !playing && clock.current >= LAST;
  return <MotionConfig reducedMotion="user"><header id="sea" ref={header}>
    <div className="scene" role="img" aria-label="Animated 3D replay: a whale swims along the market price while predators follow it">
      <Safe><Scene visible={visible} label={label} tip={tip} /></Safe>
    </div>
    <div ref={label} className="float" aria-hidden>Price without the whale</div>
    <nav><b>Wake</b><a href="#result">Result</a><a href="#senses">What predators see</a><a href="#next">What&rsquo;s next</a></nav>
    <div className="title">
      <h1>Can a whale trade without being hunted?</h1>
      <p>This whale must {run ? (run.side > 0 ? "buy" : "sell") : "trade"} {run ? run.total.toLocaleString("en") : "2,680"} lots before the close, a fifth of a normal day&rsquo;s trading. Predators watch for its wake.</p>
    </div>
    <div className="gap" />
    {failed && <p className="notice" role="alert">This market day didn&rsquo;t load. <button type="button" onClick={retry}>Try again</button></p>}
    <div className="dock" data-panel>
      <Readouts />
      <div className="ctl">
        <button type="button" className="play" onClick={toggle}>{playing ? "Pause" : ended ? "Replay" : "Play"}</button>
        <div className="pair whale">
          <span>Whale</span>
          <Segmented id="style" label="How the whale trades" value={style} onChange={v => set({ style: v })}
            options={(Object.keys(STYLES) as Style[]).map(k => ({ value: k, text: STYLES[k] }))} />
        </div>
        <div className="pair">
          <span id="daylabel">Day</span>
          <Segmented id="day" label="Market day" value={day} onChange={v => set({ day: v })}
            options={Array.from({ length: META.days }, (_, i) => ({ value: i, text: String(i + 1), name: `Market day ${i + 1}` }))} />
        </div>
        <div className="pair hunt">
          <span>Predators</span>
          <Segmented id="hunt" label="Predators" value={hunt} onChange={v => set({ hunt: v })}
            options={(Object.keys(HUNTS) as Hunt[]).map(k => ({ value: k, text: HUNTS[k] }))} />
        </div>
        <button type="button" className="speed" aria-label={`Speed ${speed} times. Change speed`} onClick={() => set({ speed: speed === 4 ? 1 : speed * 2 })}>{speed}×</button>
        <Scrubber />
      </div>
    </div>
    <div ref={tip} className="tip" />
  </header></MotionConfig>;
}
