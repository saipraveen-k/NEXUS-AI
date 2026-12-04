"use client";

import {
  type EntryKind,
  formatMoney,
  INVOICE_STATUS_LABEL,
  type InvoiceStatus,
} from "@nexus/shared-types";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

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

const pad = (n: number) => String(n).padStart(2, "0");

/** A local calendar date as YYYY-MM-DD. */
export function isoDate(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export type PeriodId = "month" | "last-month" | "quarter" | "year" | "last-12" | "custom";

export const PERIOD_LABEL: Record<PeriodId, string> = {
  month: "This month",
  "last-month": "Last month",
  quarter: "Quarter to date",
  year: "Year to date",
  "last-12": "Last 12 months",
  custom: "Custom",
};

/** Start and end (inclusive) of a preset period, in the browser's calendar. */
export function periodRange(id: Exclude<PeriodId, "custom">, today = new Date()): [string, string] {
  const y = today.getFullYear();
  const m = today.getMonth();
  switch (id) {
    case "month":
      return [isoDate(new Date(y, m, 1)), isoDate(today)];
    case "last-month":
      return [isoDate(new Date(y, m - 1, 1)), isoDate(new Date(y, m, 0))];
    case "quarter":
      return [isoDate(new Date(y, m - (m % 3), 1)), isoDate(today)];
    case "year":
      return [isoDate(new Date(y, 0, 1)), isoDate(today)];
    case "last-12":
      return [isoDate(new Date(y, m - 11, 1)), isoDate(today)];
  }
}

/** "November 2026" for the first day of a month (YYYY-MM-01). */
export function formatMonth(value: string): string {
  const [y, m] = value.split("-").map(Number);
  return new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" }).format(
    new Date(y ?? 1970, (m ?? 1) - 1, 1),
  );
}

/** An amount with its direction: income is +, expense is −. Exact, never rounded. */
export function SignedAmount({
  kind,
  amountMinor,
  currency,
  muted = false,
}: {
  kind: EntryKind;
  amountMinor: number;
  currency: string;
  muted?: boolean;
}) {
  return (
    <span
      className={cn(
        "whitespace-nowrap tabular",
        muted ? "text-fg-muted" : kind === "income" ? "text-success" : "text-fg",
      )}
    >
      {kind === "income" ? "+" : "−"}
      {formatMoney(amountMinor, currency)}
    </span>
  );
}

/** Net amounts keep their sign; negatives are marked, not hidden. */
export function NetAmount({ amountMinor, currency }: { amountMinor: number; currency: string }) {
  return (
    <span className={cn("whitespace-nowrap tabular", amountMinor < 0 ? "text-danger" : "text-fg")}>
      {formatMoney(amountMinor, currency)}
    </span>
  );
}

const STATUS_TONE: Record<InvoiceStatus, BadgeProps["tone"]> = {
  draft: "neutral",
  sent: "info",
  paid: "success",
  void: "neutral",
};

export function InvoiceStatusBadge({
  status,
  overdue,
}: {
  status: InvoiceStatus;
  overdue: boolean;
}) {
  if (overdue) return <Badge tone="warning">Overdue</Badge>;
  return <Badge tone={STATUS_TONE[status]}>{INVOICE_STATUS_LABEL[status]}</Badge>;
}

export const SOURCE_LABEL: Record<string, string> = {
  manual: "Entered",
  import: "CSV import",
  invoice: "Invoice payment",
};
