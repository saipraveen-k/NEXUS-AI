import type { LucideIcon } from "lucide-react";

import { Card } from "@/components/ui/card";

/**
 * KPI tile. `value` is null until a real data source exists; the tile then
 * shows an em dash and an explanation instead of a fabricated number.
 */
export function MetricTile({
  label,
  icon: Icon,
  value,
  caption,
}: {
  label: string;
  icon: LucideIcon;
  value: number | null;
  caption: string;
}) {
  return (
    <Card className="flex flex-col gap-3 p-4 transition-shadow hover:shadow-card-hover">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[13px] leading-snug text-fg-secondary">{label}</p>
        <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-accent-subtle text-accent">
          <Icon className="size-3.5" strokeWidth={1.9} aria-hidden />
        </span>
      </div>
      <div className="space-y-1">
        <p
          className="text-[1.625rem] leading-none font-semibold tracking-tight text-fg tabular"
          aria-label={value === null ? `${label}: not yet tracked` : undefined}
        >
          {value === null ? <span className="text-fg-muted">—</span> : value.toLocaleString()}
        </p>
        <p className="text-xs text-fg-muted">{caption}</p>
      </div>
    </Card>
  );
}
