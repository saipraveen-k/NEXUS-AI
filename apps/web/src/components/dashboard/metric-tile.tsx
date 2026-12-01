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
    <Card className="flex flex-col gap-3 p-4">
      <div className="flex items-center justify-between">
        <p className="text-[13px] text-fg-secondary">{label}</p>
        <Icon className="size-4 text-fg-muted" strokeWidth={1.75} aria-hidden />
      </div>
      <div className="space-y-1">
        <p
          className="text-2xl font-semibold tracking-tight text-fg tabular"
          aria-label={value === null ? `${label}: not yet tracked` : undefined}
        >
          {value === null ? <span className="text-fg-muted">—</span> : value.toLocaleString()}
        </p>
        <p className="text-xs text-fg-muted">{caption}</p>
      </div>
    </Card>
  );
}
