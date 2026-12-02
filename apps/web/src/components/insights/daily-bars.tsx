"use client";

import { useState } from "react";

import { cn } from "@/lib/utils";

export interface DailyPoint {
  date: string;
  value: number;
}

/**
 * Single-series daily bar chart (one hue, no legend: the card title names the series).
 * Zero days render as a baseline tick so gaps read as "nothing recorded", not missing data.
 * Hover or focus a bar for its exact value; the parent provides a table view.
 */
export function DailyBars({
  points,
  format,
  label,
}: {
  points: DailyPoint[];
  format: (value: number) => string;
  label: string;
}) {
  const [active, setActive] = useState<number | null>(null);
  const max = Math.max(...points.map((p) => p.value), 0);
  const shown = active !== null ? points[active] : null;

  return (
    <figure className="space-y-2">
      <div className="flex h-5 items-baseline justify-between text-xs">
        <span className="text-fg-muted">{label}</span>
        <span className="text-fg-secondary tabular" aria-live="polite">
          {shown ? `${shown.date}: ${format(shown.value)}` : `Peak ${format(max)}`}
        </span>
      </div>
      <div
        className="flex h-36 items-end gap-[2px] border-b border-border"
        role="list"
        aria-label={label}
        onMouseLeave={() => setActive(null)}
      >
        {points.map((point, index) => {
          const pct = max > 0 ? (point.value / max) * 100 : 0;
          return (
            <div
              key={point.date}
              role="listitem"
              tabIndex={0}
              aria-label={`${point.date}: ${format(point.value)}`}
              className="group flex h-full min-w-0 flex-1 cursor-default items-end outline-none"
              onMouseEnter={() => setActive(index)}
              onFocus={() => setActive(index)}
              onBlur={() => setActive(null)}
            >
              <div
                className={cn(
                  "w-full rounded-t-[4px] transition-colors",
                  point.value > 0
                    ? "bg-accent/70 group-hover:bg-accent group-focus:bg-accent"
                    : "bg-border",
                  active === index && "bg-accent",
                )}
                style={{ height: point.value > 0 ? `max(${pct}%, 3px)` : "1px" }}
              />
            </div>
          );
        })}
      </div>
      <figcaption className="flex justify-between text-[11px] text-fg-muted tabular">
        <span>{points[0]?.date}</span>
        <span>{points.at(-1)?.date}</span>
      </figcaption>
    </figure>
  );
}
