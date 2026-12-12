"use client";

import { formatMoney, type ExecutiveOverview } from "@nexus/shared-types";
import { ArrowRight, LineChart, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { localToday } from "@/components/crm/shared";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { type Period, useExecutiveOverview } from "@/hooks/use-executive";
import { cn } from "@/lib/utils";

function monthToDate(): Period {
  const end = localToday();
  return { start: `${end.slice(0, 8)}01`, end };
}

/** Month-to-date figures computed by the API. Nothing here is estimated or generated. */
export function BusinessSnapshot() {
  const [period] = useState<Period>(monthToDate);
  const overview = useExecutiveOverview(period);

  return (
    <Card>
      <CardHeader className="items-start">
        <div className="space-y-0.5">
          <CardTitle>Business performance</CardTitle>
          <CardDescription>Month to date, from your recorded figures</CardDescription>
        </div>
        <Button variant="ghost" size="sm" asChild>
          <Link href="/intelligence/executive">
            Details
            <ArrowRight />
          </Link>
        </Button>
      </CardHeader>
      {overview.isPending ? (
        <div className="grid gap-3 px-4 pb-4 sm:grid-cols-3">
          <Skeleton className="h-20" />
          <Skeleton className="h-20" />
          <Skeleton className="h-20" />
        </div>
      ) : overview.isError ? (
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load business figures"
          description="Refresh the page to try again."
        />
      ) : (
        <SnapshotBody data={overview.data} />
      )}
    </Card>
  );
}

function SnapshotBody({ data }: { data: ExecutiveOverview }) {
  const finance = data.finance.filter((f) => f.income_minor !== 0 || f.expense_minor !== 0);
  const hasPipeline = data.pipeline.open_count > 0 || data.pipeline.won_count > 0;
  if (finance.length === 0 && !hasPipeline && data.customers.customers_now === 0) {
    return (
      <EmptyState
        icon={LineChart}
        title="No business figures this month"
        description="Record transactions in Finance Intelligence or add deals in Sales Intelligence. Charts are drawn only from your own data."
        action={
          <Button size="sm" asChild>
            <Link href="/intelligence/finance">Open Finance</Link>
          </Button>
        }
      />
    );
  }
  return (
    <div className="space-y-4 px-4 pb-4">
      {finance.map((f) => {
        const max = Math.max(f.income_minor, f.expense_minor, 1);
        return (
          <div key={f.currency} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Figure
                label={`Income (${f.currency})`}
                value={formatMoney(f.income_minor, f.currency)}
              />
              <Figure
                label={`Expenses (${f.currency})`}
                value={formatMoney(f.expense_minor, f.currency)}
              />
              <Figure
                label={`Net (${f.currency})`}
                value={formatMoney(f.net_minor, f.currency)}
                tone={f.net_minor < 0 ? "danger" : "success"}
              />
            </div>
            <figure
              className="space-y-2"
              aria-label={`Income ${formatMoney(f.income_minor, f.currency)} against expenses ${formatMoney(f.expense_minor, f.currency)}`}
            >
              <Bar label="Income" value={f.income_minor} max={max} className="bg-chart-1" />
              <Bar label="Expenses" value={f.expense_minor} max={max} className="bg-chart-2" />
            </figure>
          </div>
        );
      })}
      <dl className="grid grid-cols-2 gap-3 border-t border-border pt-4 sm:grid-cols-4">
        <Fact label="Open deals" value={data.pipeline.open_count.toLocaleString()} />
        <Fact
          label="Open pipeline"
          value={
            data.pipeline.open_totals.length
              ? data.pipeline.open_totals
                  .map((t) => formatMoney(t.amount_minor, t.currency))
                  .join(" · ")
              : "—"
          }
        />
        <Fact label="Customers" value={data.customers.customers_now.toLocaleString()} />
        <Fact
          label="Task success"
          value={
            data.operations.success_rate_bps === null
              ? "—"
              : `${(data.operations.success_rate_bps / 100).toFixed(0)}%`
          }
        />
      </dl>
    </div>
  );
}

function Figure({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "success" | "danger";
}) {
  return (
    <div className="rounded-lg border border-border bg-bg-subtle px-3 py-2.5">
      <p className="text-[11px] text-fg-muted">{label}</p>
      <p
        className={cn(
          "mt-0.5 truncate text-lg font-semibold tracking-tight tabular",
          tone === "danger" ? "text-danger" : tone === "success" ? "text-success" : "text-fg",
        )}
        title={value}
      >
        {value}
      </p>
    </div>
  );
}

function Bar({
  label,
  value,
  max,
  className,
}: {
  label: string;
  value: number;
  max: number;
  className: string;
}) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div className="flex items-center gap-3">
      <span className="w-16 shrink-0 text-[11px] text-fg-muted">{label}</span>
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-chart-track">
        <div
          className={cn("h-full rounded-full transition-[width] duration-500", className)}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] text-fg-muted">{label}</dt>
      <dd className="truncate text-sm font-medium text-fg tabular" title={value}>
        {value}
      </dd>
    </div>
  );
}

/** Rule-based checks from the same overview; labelled as rules, never as AI judgement. */
export function AttentionCard() {
  const [period] = useState<Period>(monthToDate);
  const overview = useExecutiveOverview(period);
  const risks = overview.data?.risks ?? [];
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <CardTitle>Needs attention</CardTitle>
          <Badge>Rule-based</Badge>
        </div>
      </CardHeader>
      {overview.isPending ? (
        <div className="px-4 pb-4">
          <Skeleton className="h-16" />
        </div>
      ) : risks.length === 0 ? (
        <EmptyState
          size="sm"
          icon={LineChart}
          title={overview.isError ? "Couldn't run the checks" : "Nothing needs attention"}
          description={
            overview.isError
              ? "Refresh the page to try again."
              : "Overdue invoices, stalled deals, failing workflows and similar issues show here."
          }
        />
      ) : (
        <ul className="divide-y divide-border border-t border-border">
          {risks.slice(0, 5).map((risk, index) => {
            const body = (
              <>
                <TriangleAlert
                  className={cn(
                    "mt-0.5 size-4 shrink-0",
                    risk.severity === "critical" ? "text-danger" : "text-warning",
                  )}
                  strokeWidth={1.75}
                  aria-hidden
                />
                <span className="min-w-0">
                  <span className="block text-[13px] text-fg">{risk.title}</span>
                  <span className="block text-[11px] text-fg-muted">{risk.evidence}</span>
                </span>
              </>
            );
            return (
              // Codes can repeat (one risk per currency), so the index keeps keys unique.
              <li key={`${risk.code}-${index}`}>
                {risk.href ? (
                  <Link
                    href={risk.href}
                    className="flex gap-3 px-4 py-2.5 outline-none hover:bg-surface-hover focus-visible:bg-surface-hover"
                  >
                    {body}
                  </Link>
                ) : (
                  <div className="flex gap-3 px-4 py-2.5">{body}</div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
