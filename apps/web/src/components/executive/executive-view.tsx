"use client";

import {
  type ExecutiveOverview,
  type ExecutiveReport,
  formatBps,
  formatMoney,
  formatWinRate,
  reportInProgress,
  type Risk,
  roleAtLeast,
} from "@nexus/shared-types";
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useConfirm } from "@/components/ui/confirm-dialog";
import {
  type Period,
  useDeleteReport,
  useExecutiveOverview,
  useExecutiveReport,
  useExecutiveReports,
  useRequestReport,
} from "@/hooks/use-executive";
import { useIsClient } from "@/hooks/use-is-client";
import { cn } from "@/lib/utils";

import { formatCalendarDate, LoadError, localToday, MoneyTotals, Stat } from "../crm/shared";

function monthToDate(): Period {
  const end = localToday();
  return { start: `${end.slice(0, 8)}01`, end };
}

export function ExecutiveView() {
  const [period, setPeriod] = useState<Period>(monthToDate);
  const [draft, setDraft] = useState<Period>(period);
  const overview = useExecutiveOverview(period);
  const isClient = useIsClient();
  const invalid = !draft.start || !draft.end || draft.start > draft.end;

  return (
    <div className="space-y-4">
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (!invalid) setPeriod(draft);
        }}
      >
        <label className="space-y-1 text-[13px] text-fg-secondary">
          <span className="block">From</span>
          <Input
            type="date"
            className="w-40"
            value={draft.start}
            onChange={(e) => setDraft({ ...draft, start: e.target.value })}
          />
        </label>
        <label className="space-y-1 text-[13px] text-fg-secondary">
          <span className="block">To</span>
          <Input
            type="date"
            className="w-40"
            value={draft.end}
            onChange={(e) => setDraft({ ...draft, end: e.target.value })}
          />
        </label>
        <Button type="submit" variant="secondary" disabled={invalid}>
          Show period
        </Button>
        {invalid ? (
          <p className="pb-2 text-xs text-danger">The start date must be on or before the end.</p>
        ) : null}
      </form>

      {!isClient || overview.isPending ? (
        <Skeleton className="h-96" />
      ) : overview.isError ? (
        <LoadError
          what="the overview"
          error={overview.error}
          retry={() => void overview.refetch()}
        />
      ) : (
        <>
          <Facts data={overview.data} />
          <Briefings period={period} />
        </>
      )}
    </div>
  );
}

// --- facts ------------------------------------------------------------------------

function Facts({ data }: { data: ExecutiveOverview }) {
  const { receivables, pipeline, won, referrals, customers, marketing, operations } = data;
  return (
    <section aria-labelledby="facts-heading" className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 id="facts-heading" className="text-sm font-semibold text-fg">
          Figures
        </h2>
        <Badge tone="success">From your records</Badge>
        <p className="text-xs text-fg-muted">
          {formatCalendarDate(data.start)} – {formatCalendarDate(data.end)}. Each card says which
          period it covers.
        </p>
      </div>

      <Risks risks={data.risks} scope={data.scopes.risks ?? ""} />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label="Net (income − expenses)"
          value={
            data.finance.length === 0 ? (
              "—"
            ) : (
              <MoneyTotals
                totals={data.finance.map((f) => ({
                  currency: f.currency,
                  amount_minor: f.net_minor,
                }))}
              />
            )
          }
          caption={
            data.finance.length === 0
              ? "No transactions recorded in this period"
              : data.finance
                  .map(
                    (f) =>
                      `${formatMoney(f.income_minor, f.currency)} in, ${formatMoney(f.expense_minor, f.currency)} out`,
                  )
                  .join(" · ")
          }
        />
        <Stat
          label="Won in period"
          value={<MoneyTotals totals={won.totals} empty={won.count === 0 ? "—" : "No amounts"} />}
          caption={`${won.count} deal(s) won${won.unpriced ? `, ${won.unpriced} without an amount` : ""}`}
        />
        <Stat
          label="Open pipeline (now)"
          value={<MoneyTotals totals={pipeline.open_totals} />}
          caption={`${pipeline.open_count} open deal(s) · win rate ${formatWinRate(pipeline.win_rate)} over all closed deals`}
        />
        <Stat
          label="Overdue receivables (now)"
          value={<MoneyTotals totals={receivables.overdue} empty="None" />}
          caption={`${receivables.overdue_count} overdue of ${receivables.outstanding_count} unpaid sent invoice(s)`}
        />
        <Stat
          label="New customers"
          value={customers.new_customers}
          caption={`${customers.new_contacts} new contact(s) in the period · ${customers.customers_now} customers now`}
        />
        <Stat
          label="Referrals"
          value={`${referrals.received} received`}
          caption={`${referrals.converted_received} converted · ${referrals.given} given (since ${formatCalendarDate(data.start)})`}
        />
        <Stat
          label="Marketing (now)"
          value={`${marketing.published_last_30_days} published`}
          caption={`Last 30 days · ${marketing.awaiting_review} awaiting review · ${marketing.scheduled_next_7_days} scheduled next 7 days`}
        />
        <Stat
          label="Task success rate"
          value={formatBps(operations.success_rate_bps)}
          caption={`Last ${operations.days} day(s): ${operations.tasks_succeeded} succeeded, ${operations.tasks_failed} failed · ${operations.approvals_pending} approvals pending`}
        />
      </div>
    </section>
  );
}

const SEVERITY = {
  critical: { icon: AlertOctagon, tone: "danger", label: "Critical", color: "text-danger" },
  warning: { icon: AlertTriangle, tone: "warning", label: "Warning", color: "text-warning" },
} as const;

function Risks({ risks, scope }: { risks: Risk[]; scope: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Risks</CardTitle>
        <CardDescription>
          {scope} Each comes with the numbers behind it; these are rule-based, not AI guesses.
        </CardDescription>
      </CardHeader>
      {risks.length === 0 ? (
        <p className="flex items-center gap-2 border-t border-border px-4 py-3 text-[13px] text-fg-secondary">
          <CheckCircle2 className="size-4 text-success" aria-hidden />
          No risk rules were triggered.
        </p>
      ) : (
        <ul className="divide-y divide-border border-t border-border">
          {risks.map((r, index) => {
            const s = SEVERITY[r.severity];
            const Icon = s.icon;
            return (
              <li key={`${r.code}-${index}`} className="flex gap-3 px-4 py-3 text-[13px]">
                <Icon className={cn("mt-0.5 size-4 shrink-0", s.color)} aria-hidden />
                <div className="min-w-0 flex-1 space-y-0.5">
                  <p className="flex flex-wrap items-center gap-2 font-medium text-fg">
                    <Badge tone={s.tone}>{s.label}</Badge>
                    <span className="text-xs font-normal text-fg-muted capitalize">{r.area}</span>
                    {r.title}
                  </p>
                  <p className="text-fg-secondary">{r.evidence}</p>
                </div>
                {r.href ? (
                  <Link
                    href={r.href}
                    className="shrink-0 self-center text-accent hover:underline"
                    aria-label={`Open: ${r.title}`}
                  >
                    <ArrowRight className="size-4" aria-hidden />
                  </Link>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

// --- AI briefings -----------------------------------------------------------------

const STATUS: Record<ExecutiveReport["status"], { label: string; tone: BadgeProps["tone"] }> = {
  queued: { label: "Queued", tone: "neutral" },
  running: { label: "Writing", tone: "info" },
  succeeded: { label: "Ready", tone: "success" },
  failed: { label: "Failed", tone: "danger" },
  cancelled: { label: "Cancelled", tone: "neutral" },
  unavailable: { label: "Task deleted", tone: "neutral" },
};

function Briefings({ period }: { period: Period }) {
  const { organization } = useSession();
  const canRequest = roleAtLeast(organization.role, "member");
  const reports = useExecutiveReports();
  const request = useRequestReport();
  const [selected, setSelected] = useState<string | null>(null);
  const current = selected ?? reports.data?.[0]?.id ?? null;

  return (
    <section aria-labelledby="briefings-heading" className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 id="briefings-heading" className="text-sm font-semibold text-fg">
          AI briefings
        </h2>
        <Badge tone="accent">
          <Sparkles />
          AI-written
        </Badge>
        <p className="text-xs text-fg-muted">
          The Executive Agent writes from a saved snapshot of the figures. Check figures above.
        </p>
        {canRequest ? (
          <Button
            size="sm"
            className="ml-auto"
            disabled={request.isPending}
            onClick={() =>
              request.mutate(
                { start: period.start, end: period.end },
                { onSuccess: (report) => setSelected(report.id) },
              )
            }
          >
            {request.isPending ? <Loader2 className="animate-spin" /> : <Sparkles />}
            Request briefing for this period
          </Button>
        ) : null}
      </div>
      {request.isError ? (
        <p role="alert" className="text-[13px] text-danger">
          {request.error.message}{" "}
          {"code" in request.error && request.error.code === "no_agent" ? (
            <Link href="/agents" className="text-accent hover:underline">
              Open Agents
            </Link>
          ) : null}
        </p>
      ) : null}

      {reports.isPending ? (
        <Skeleton className="h-40" />
      ) : reports.isError ? (
        <LoadError what="briefings" error={reports.error} retry={() => void reports.refetch()} />
      ) : reports.data.length === 0 ? (
        <Card className="px-4 py-6 text-center text-[13px] text-fg-secondary">
          No briefings yet.{" "}
          {canRequest
            ? "Request one to have the Executive Agent summarise the figures for a period."
            : "Members can request one."}
        </Card>
      ) : (
        <div className="grid gap-3 lg:grid-cols-[16rem_1fr]">
          <Card className="p-1">
            <ul aria-label="Briefings">
              {reports.data.map((r) => (
                <li key={r.id}>
                  <button
                    type="button"
                    onClick={() => setSelected(r.id)}
                    aria-current={r.id === current ? "true" : undefined}
                    className={cn(
                      "w-full rounded-md px-3 py-2 text-left text-[13px] hover:bg-bg-subtle",
                      r.id === current && "bg-bg-subtle",
                    )}
                  >
                    <span className="block font-medium text-fg">
                      {formatCalendarDate(r.period_start)} – {formatCalendarDate(r.period_end)}
                    </span>
                    <span className="flex items-center gap-2 text-xs text-fg-muted">
                      <Badge tone={STATUS[r.status].tone}>{STATUS[r.status].label}</Badge>
                      {new Date(r.created_at).toLocaleString()}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          {current ? <BriefingDetail id={current} onDeleted={() => setSelected(null)} /> : null}
        </div>
      )}
    </section>
  );
}

function BriefingDetail({ id, onDeleted }: { id: string; onDeleted: () => void }) {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const report = useExecutiveReport(id);
  const confirm = useConfirm();
  const remove = useDeleteReport();

  if (report.isPending) return <Skeleton className="h-60" />;
  if (report.isError) {
    return (
      <LoadError what="the briefing" error={report.error} retry={() => void report.refetch()} />
    );
  }
  const r = report.data;
  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <CardTitle>
            Briefing · {formatCalendarDate(r.period_start)} – {formatCalendarDate(r.period_end)}
          </CardTitle>
          <CardDescription>
            Written by {r.agent_name ?? "an agent"}
            {r.requested_by ? `, requested by ${r.requested_by.full_name}` : ""}. Snapshot{" "}
            <span className="font-mono">{r.facts_hash.slice(0, 12)}</span>
          </CardDescription>
        </div>
        {isAdmin ? (
          <Button
            size="sm"
            variant="ghost"
            disabled={remove.isPending}
            onClick={async () => {
              const ok = await confirm({
                title: "Delete this briefing?",
                description: "Its snapshot of the figures is deleted too.",
                confirmLabel: "Delete briefing",
              });
              if (ok) remove.mutate(id, { onSuccess: onDeleted });
            }}
          >
            <Trash2 />
            Delete
          </Button>
        ) : null}
      </CardHeader>

      <div className="space-y-3 border-t border-border px-4 py-3 text-[13px]">
        {!r.facts_intact ? (
          <p role="alert" className="flex gap-2 text-danger">
            <ShieldAlert className="size-4 shrink-0" aria-hidden />
            The stored figures no longer match their snapshot hash. Don&apos;t rely on this
            briefing.
          </p>
        ) : null}
        {reportInProgress(r.status) ? (
          <p className="flex items-center gap-2 text-fg-secondary">
            <Loader2 className="size-4 animate-spin" aria-hidden />
            {r.status === "queued"
              ? "Waiting for a worker to start the Executive Agent…"
              : "The Executive Agent is writing…"}
          </p>
        ) : r.status === "succeeded" && r.narrative ? (
          <>
            {r.unverified_numbers.length > 0 ? (
              <p
                role="alert"
                className="flex gap-2 rounded-md bg-warning-subtle px-3 py-2 text-warning"
              >
                <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
                <span>
                  These numbers are not in the figures the agent was given, so they are unverified:{" "}
                  <strong className="font-mono">{r.unverified_numbers.join(", ")}</strong>
                </span>
              </p>
            ) : null}
            <div className="rounded-md border border-accent/30 bg-accent-subtle/40 p-3">
              <p className="mb-2 flex items-center gap-1 text-xs font-medium text-accent">
                <Sparkles className="size-3.5" aria-hidden />
                AI-written — not a source of figures
              </p>
              <div className="whitespace-pre-wrap text-fg">{r.narrative}</div>
            </div>
          </>
        ) : r.status === "failed" ? (
          <p className="text-danger">The agent run failed: {r.error_message ?? "unknown error"}.</p>
        ) : r.status === "unavailable" ? (
          <p className="text-fg-secondary">The task that wrote this briefing was deleted.</p>
        ) : (
          <p className="text-fg-secondary">The agent run was cancelled; no briefing was written.</p>
        )}
        {r.task_id ? (
          <p className="text-xs text-fg-muted">
            The agent run is recorded under{" "}
            <Link href="/tasks" className="text-accent hover:underline">
              Tasks
            </Link>{" "}
            with every step and tool call.
          </p>
        ) : null}
        <details className="text-xs text-fg-secondary">
          <summary className="cursor-pointer">Figures the agent was given</summary>
          <pre className="mt-2 max-h-80 overflow-auto rounded-md bg-bg-subtle p-3 whitespace-pre-wrap">
            {r.fact_sheet}
          </pre>
        </details>
      </div>
    </Card>
  );
}
