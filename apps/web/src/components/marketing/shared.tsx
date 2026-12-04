"use client";

import {
  CAMPAIGN_STATUS_LABEL,
  type CampaignStatus,
  CONTENT_STATUS_LABEL,
  type ContentStatus,
  formatClickThrough,
  type ResultTotals,
} from "@nexus/shared-types";
import type { ReactNode } from "react";

import { Badge, type BadgeProps } from "@/components/ui/badge";

import { MoneyTotals } from "../crm/shared";

export {
  formatCalendarDate,
  LoadError,
  localToday,
  MoneyTotals,
  Stat,
  TD,
  TH,
  toNull,
} from "../crm/shared";

const CAMPAIGN_TONE: Record<CampaignStatus, BadgeProps["tone"]> = {
  planned: "neutral",
  active: "info",
  completed: "success",
  archived: "neutral",
};

export function CampaignStatusBadge({ status }: { status: CampaignStatus }) {
  return <Badge tone={CAMPAIGN_TONE[status]}>{CAMPAIGN_STATUS_LABEL[status]}</Badge>;
}

const CONTENT_TONE: Record<ContentStatus, BadgeProps["tone"]> = {
  idea: "neutral",
  draft: "neutral",
  in_review: "warning",
  approved: "accent",
  scheduled: "info",
  published: "success",
  cancelled: "neutral",
};

export function ContentStatusBadge({ status }: { status: ContentStatus }) {
  return <Badge tone={CONTENT_TONE[status]}>{CONTENT_STATUS_LABEL[status]}</Badge>;
}

/** Marks text an agent wrote, so it's never mistaken for something a person wrote. */
export function AgentBadge({ name }: { name: string }) {
  return (
    <Badge tone="accent" title="Drafted by an AI agent. Review it before approving.">
      AI draft · {name}
    </Badge>
  );
}

/** A local date and time, e.g. "Dec 4, 2026, 3:30 PM". */
export function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  );
}

const pad = (n: number) => String(n).padStart(2, "0");

/** The value a <input type="datetime-local"> needs for an instant, in the browser's zone. */
export function toLocalInput(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}

/** A datetime-local value as an ISO instant with its zone, or null if it isn't one. */
export function fromLocalInput(value: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

const count = (value: number | null) => (value === null ? "—" : value.toLocaleString());

/** Recorded results. A dash means nobody recorded that measure; it is never shown as zero. */
export function ResultFigures({ totals }: { totals: ResultTotals }) {
  if (totals.entries === 0) {
    return <p className="text-[13px] text-fg-muted">No results recorded.</p>;
  }
  const rows: [string, ReactNode][] = [
    ["Impressions", count(totals.impressions)],
    ["Clicks", count(totals.clicks)],
    ["Click-through", formatClickThrough(totals.click_through_bps)],
    ["Conversions", count(totals.conversions)],
    ["Spend", <MoneyTotals key="spend" totals={totals.spend} />],
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-[13px] sm:grid-cols-5">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs text-fg-secondary">{label}</dt>
          <dd className="font-medium text-fg tabular">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
