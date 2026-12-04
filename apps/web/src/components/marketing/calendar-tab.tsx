"use client";

import { CHANNEL_LABEL, type Content } from "@nexus/shared-types";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useContentList } from "@/hooks/use-marketing";
import { cn } from "@/lib/utils";

import { ContentDialog, type ContentDialogState } from "./content-tab";
import { LoadError } from "./shared";

const pad = (n: number) => String(n).padStart(2, "0");
const dayKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** Monday-first weeks covering the month, in the browser's calendar. */
export function monthGrid(year: number, month: number): Date[] {
  const first = new Date(year, month, 1);
  const offset = (first.getDay() + 6) % 7;
  const last = new Date(year, month + 1, 0);
  const cells = Math.ceil((offset + last.getDate()) / 7) * 7;
  return Array.from({ length: cells }, (_, i) => new Date(year, month, 1 - offset + i));
}

/** When content lands on the calendar: its publication, else its planned time. */
export function calendarInstant(item: Content): string | null {
  return item.published_at ?? item.scheduled_for;
}

export function CalendarTab({ canWrite, isAdmin }: { canWrite: boolean; isAdmin: boolean }) {
  const today = new Date();
  const [cursor, setCursor] = useState({ year: today.getFullYear(), month: today.getMonth() });
  const days = monthGrid(cursor.year, cursor.month);
  const start = days[0]!;
  const end = new Date(days[days.length - 1]!.getTime());
  end.setDate(end.getDate() + 1);
  const content = useContentList({ start: start.toISOString(), end: end.toISOString() });
  const [dialog, setDialog] = useState<ContentDialogState>({ kind: "closed" });

  const byDay = new Map<string, Content[]>();
  for (const item of content.data ?? []) {
    const instant = calendarInstant(item);
    if (!instant || item.status === "cancelled") continue;
    const key = dayKey(new Date(instant));
    byDay.set(key, [...(byDay.get(key) ?? []), item]);
  }
  const label = new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" }).format(
    new Date(cursor.year, cursor.month, 1),
  );
  const weekdays = days
    .slice(0, 7)
    .map((d) => new Intl.DateTimeFormat(undefined, { weekday: "short" }).format(d));
  const move = (delta: number) => {
    const d = new Date(cursor.year, cursor.month + delta, 1);
    setCursor({ year: d.getFullYear(), month: d.getMonth() });
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button
            size="icon-sm"
            variant="ghost"
            aria-label="Previous month"
            onClick={() => move(-1)}
          >
            <ChevronLeft />
          </Button>
          <h2 className="min-w-40 text-center text-[15px] font-semibold text-fg">{label}</h2>
          <Button size="icon-sm" variant="ghost" aria-label="Next month" onClick={() => move(1)}>
            <ChevronRight />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setCursor({ year: today.getFullYear(), month: today.getMonth() })}
          >
            Today
          </Button>
        </div>
        <p className="flex items-center gap-3 text-xs text-fg-secondary">
          <span className="flex items-center gap-1.5">
            <span className="size-2 rounded-full bg-info" aria-hidden /> Scheduled (planned)
          </span>
          <span className="flex items-center gap-1.5">
            <span className="size-2 rounded-full bg-success" aria-hidden /> Published
          </span>
        </p>
      </div>

      {content.isError ? (
        <LoadError what="the calendar" error={content.error} retry={() => void content.refetch()} />
      ) : content.isPending ? (
        <Skeleton className="h-96" />
      ) : (
        <Card className="overflow-x-auto">
          <div
            className="grid min-w-[42rem] grid-cols-7 text-[12px]"
            role="table"
            aria-label={label}
          >
            {weekdays.map((w) => (
              <div
                key={w}
                role="columnheader"
                className="border-b border-border bg-bg-subtle px-2 py-1.5 font-medium text-fg-secondary"
              >
                {w}
              </div>
            ))}
            {days.map((d) => {
              const key = dayKey(d);
              const items = byDay.get(key) ?? [];
              const inMonth = d.getMonth() === cursor.month;
              return (
                <div
                  key={key}
                  role="cell"
                  className={cn(
                    "min-h-24 space-y-1 border-r border-b border-border p-1.5",
                    !inMonth && "bg-bg-subtle/60",
                  )}
                >
                  <div
                    className={cn(
                      "text-right tabular",
                      inMonth ? "text-fg-secondary" : "text-fg-muted",
                      key === dayKey(today) && "font-semibold text-accent",
                    )}
                  >
                    {d.getDate()}
                  </div>
                  {items.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setDialog({ kind: "detail", id: item.id })}
                      className={cn(
                        "block w-full truncate rounded-sm px-1.5 py-0.5 text-left hover:underline",
                        item.status === "published"
                          ? "bg-success-subtle text-success"
                          : "bg-info-subtle text-info",
                      )}
                      title={`${item.title} · ${CHANNEL_LABEL[item.channel]} · ${
                        item.status === "published" ? "published" : "scheduled"
                      } ${new Date(calendarInstant(item)!).toLocaleTimeString([], {
                        hour: "numeric",
                        minute: "2-digit",
                      })}`}
                    >
                      {item.title}
                    </button>
                  ))}
                </div>
              );
            })}
          </div>
        </Card>
      )}
      <p className="text-xs text-fg-muted">
        Times are in your browser&apos;s time zone. Scheduled items are plans; NEXUS doesn&apos;t
        post them. Unscheduled drafts appear in the Content tab.
      </p>

      <ContentDialog state={dialog} onChange={setDialog} canWrite={canWrite} isAdmin={isAdmin} />
    </div>
  );
}
