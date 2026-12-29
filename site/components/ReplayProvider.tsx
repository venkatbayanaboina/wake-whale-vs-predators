"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { type Day, type Hunt, LAST, type Run, type Style, runKey } from "@/lib/replay";

interface Replay {
  day: number; style: Style; hunt: Hunt; playing: boolean; speed: number;
  data: Day | null; run: Run | null; failed: boolean;
  /** The current frame. A ref, so the scene can move without re-rendering React. */
  clock: React.RefObject<number>;
  set: (next: Partial<Pick<Replay, "day" | "style" | "hunt" | "speed">>) => void;
  toggle: () => void; seek: (t: number) => void; finish: () => void; retry: () => void;
}
const Context = createContext<Replay | null>(null);
export const useReplay = () => {
  const value = useContext(Context);
  if (!value) throw new Error("useReplay needs a ReplayProvider");
  return value;
};

export default function ReplayProvider({ children }: { children: React.ReactNode }) {
  const [pick, setPick] = useState({ day: 0, style: "twap" as Style, hunt: "*" as Hunt, speed: 1 });
  const [playing, setPlaying] = useState(false);
  const [data, setData] = useState<Day | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const clock = useRef(LAST * 0.42);
  const cache = useRef(new Map<number, Day>());

  // Starts by itself unless the visitor's system asks for reduced motion.
  useEffect(() => { setPlaying(!matchMedia("(prefers-reduced-motion: reduce)").matches); }, []);

  useEffect(() => {
    const known = cache.current.get(pick.day);
    if (known) { setData(known); return; }
    const stop = new AbortController();
    setFailed(false);
    fetch(`data/day-${pick.day}.json`, { signal: stop.signal })
      .then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((d: Day) => { cache.current.set(pick.day, d); setData(d); })
      .catch(e => { if (e.name !== "AbortError") setFailed(true); });
    return () => stop.abort();
  }, [pick.day, attempt]);

  const set = useCallback<Replay["set"]>(next => setPick(p => ({ ...p, ...next })), []);
  const seek = useCallback((t: number) => { clock.current = Math.max(0, Math.min(LAST, t)); }, []);
  const finish = useCallback(() => setPlaying(false), []);
  const retry = useCallback(() => setAttempt(n => n + 1), []);
  const toggle = useCallback(() => setPlaying(p => {
    if (!p && clock.current >= LAST) clock.current = 0;
    return !p;
  }), []);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.code === "Space" && e.target === document.body) { e.preventDefault(); toggle(); }
    };
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [toggle]);

  const value = useMemo<Replay>(() => ({
    ...pick, playing, data, failed, clock, set, toggle, seek, finish, retry,
    run: data?.runs[runKey(pick.style, pick.hunt)] ?? null,
  }), [pick, playing, data, failed, set, toggle, seek, finish, retry]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

