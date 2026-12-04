"use client";

import {
  CONTACT_STAGE_LABEL,
  type ContactStage,
  DEAL_STAGE_LABEL,
  type DealStage,
  formatMoney,
  type MoneyTotal,
  REFERRAL_STATUS_LABEL,
  type ReferralStatus,
} from "@nexus/shared-types";
import { TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

/** Blank form strings become null for the API. */
export function toNull(value: string | null | undefined): string | null {
  const trimmed = (value ?? "").trim();
  return trimmed === "" ? null : trimmed;
}

/** Today's date in the browser's time zone, as YYYY-MM-DD. */
export function localToday(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** A calendar date (YYYY-MM-DD) shown without time-zone shifts. */
export function formatCalendarDate(value: string): string {
  const [y, m, d] = value.split("-").map(Number);
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
    new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1),
  );
}

export function Stat({
  label,
  value,
  caption,
}: {
  label: string;
  value: ReactNode;
  caption: ReactNode;
}) {
  return (
    <Card className="space-y-1 p-4">
      <p className="text-[13px] text-fg-secondary">{label}</p>
      <div className="text-2xl font-semibold tracking-tight text-fg tabular">{value}</div>
      <p className="text-xs text-fg-muted">{caption}</p>
    </Card>
  );
}

/** Exact totals, one line per currency. Never converted or summed across currencies. */
export function MoneyTotals({
  totals,
  empty = "—",
  className,
}: {
  totals: MoneyTotal[];
  empty?: string;
  className?: string;
}) {
  if (totals.length === 0) return <span className="text-fg-muted">{empty}</span>;
  return (
    <span className={className}>
      {totals.map((t, index) => (
        <span key={t.currency} className="block">
          {formatMoney(t.amount_minor, t.currency)}
          {index < totals.length - 1 ? <span className="sr-only">, </span> : null}
        </span>
      ))}
    </span>
  );
}

const CONTACT_TONE: Record<ContactStage, BadgeProps["tone"]> = {
  lead: "neutral",
  prospect: "info",
  customer: "success",
  former_customer: "neutral",
  partner: "accent",
};

export function ContactStageBadge({ stage }: { stage: ContactStage }) {
  return <Badge tone={CONTACT_TONE[stage]}>{CONTACT_STAGE_LABEL[stage]}</Badge>;
}

const DEAL_TONE: Record<DealStage, BadgeProps["tone"]> = {
  new: "neutral",
  qualified: "info",
  proposal: "info",
  negotiation: "warning",
  won: "success",
  lost: "danger",
};

export function DealStageBadge({ stage }: { stage: DealStage }) {
  return <Badge tone={DEAL_TONE[stage]}>{DEAL_STAGE_LABEL[stage]}</Badge>;
}

const REFERRAL_TONE: Record<ReferralStatus, BadgeProps["tone"]> = {
  open: "neutral",
  contacted: "info",
  converted: "success",
  closed_lost: "danger",
};

export function ReferralStatusBadge({ status }: { status: ReferralStatus }) {
  return <Badge tone={REFERRAL_TONE[status]}>{REFERRAL_STATUS_LABEL[status]}</Badge>;
}

export function LoadError({
  what,
  error,
  retry,
}: {
  what: string;
  error: Error;
  retry: () => void;
}) {
  return (
    <EmptyState
      size="sm"
      icon={TriangleAlert}
      title={`Couldn't load ${what}`}
      description={error.message}
      action={
        <Button size="sm" onClick={retry}>
          Try again
        </Button>
      }
    />
  );
}

export const TH = "px-4 py-2 font-medium";
export const TD = "px-4 py-2.5";
