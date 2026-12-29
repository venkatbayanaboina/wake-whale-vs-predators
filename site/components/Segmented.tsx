"use client";
import { motion } from "motion/react";

interface Props<T extends string | number> {
  id: string; label: string; value: T; options: { value: T; text: string; name?: string }[]; onChange: (value: T) => void; className?: string;
}
/** A row of choices with a highlight that glides to the chosen one. */
export default function Segmented<T extends string | number>({ id, label, value, options, onChange, className = "" }: Props<T>) {
  return <div className={`seg ${className}`} role="group" aria-label={label}>
    {options.map(o => <button key={o.value} type="button" aria-pressed={o.value === value} aria-label={o.name} onClick={() => onChange(o.value)}>
      {o.value === value && <motion.i layoutId={id} className="pill" transition={{ type: "spring", stiffness: 480, damping: 38 }} />}
      <span>{o.text}</span>
    </button>)}
  </div>;
}
