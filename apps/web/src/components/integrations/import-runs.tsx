"use client";

import {
  SYNC_INTERVALS,
  type SyncRun,
  syncRunSchema,
  syncScheduleSchema,
  syncStatLines,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, Loader2, XCircle } from "lucide-react";
import { useState } from "react";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Field, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";
import { formatRelative } from "@/lib/format";

const WHAT: Record<string, string> = {
  hubspot:
    "Imports contacts and deals into the CRM. It adds new records and fills empty fields; values already in NEXUS are never overwritten.",
  quickbooks:
    "Imports payments and sales receipts as income and purchases as expenses into the Finance ledger. Each transaction is imported once; later changes in QuickBooks are reported, not applied.",
};

function localDate(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** Admin-started imports for an OAuth integration, with the recent run history. */
export function ImportRuns({
  provider,
  name,
  canImport,
}: {
  provider: string;
  name: string;
  canImport: boolean;
}) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const today = new Date();
  const [start, setStart] = useState(() =>
    localDate(new Date(today.getFullYear(), today.getMonth() - 1, 1)),
  );
  const [end, setEnd] = useState(() => localDate(today));
  const key = ["organizations", organization.id, "integrations", provider, "syncs"];

  const runs = useQuery({
    queryKey: key,
    queryFn: ({ signal }) =>
      apiRequest(`/integrations/${provider}/syncs`, {
        schema: z.array(syncRunSchema),
        signal,
        headers,
      }),
  });
  const runImport = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/${provider}/sync`, {
        method: "POST",
        schema: syncRunSchema,
        headers,
        body: provider === "quickbooks" ? { start, end } : undefined,
      }),
    // Imported records show up across CRM and Finance; refresh this organization's data.
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: ["organizations", organization.id] }),
  });

  return (
    <section aria-label={`${name} imports`} className="space-y-2 border-t border-border pt-3">
      <p className="text-fg-secondary">{WHAT[provider]}</p>
      {canImport ? (
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            runImport.mutate();
          }}
        >
          {provider === "quickbooks" ? (
            <>
              <Field id={`${provider}-start`} label="From">
                <Input
                  id={`${provider}-start`}
                  type="date"
                  required
                  value={start}
                  max={end}
                  onChange={(e) => setStart(e.target.value)}
                />
              </Field>
              <Field id={`${provider}-end`} label="To">
                <Input
                  id={`${provider}-end`}
                  type="date"
                  required
                  value={end}
                  min={start}
                  max={localDate(today)}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </Field>
            </>
          ) : null}
          <Button size="sm" type="submit" disabled={runImport.isPending}>
            {runImport.isPending ? <Loader2 className="animate-spin" /> : <Download />}
            {runImport.isPending ? "Importing…" : `Import from ${name}`}
          </Button>
        </form>
      ) : null}
      {runImport.isError ? <FormAlert>{runImport.error.message}</FormAlert> : null}
      <ImportSchedule provider={provider} canEdit={canImport} />
      {runs.isError ? <FormAlert>{runs.error.message}</FormAlert> : null}
      {runs.data && runs.data.length > 0 ? (
        <ol aria-label="Recent imports" className="space-y-2">
          {runs.data.slice(0, 3).map((run) => (
            <RunItem key={run.id} run={run} />
          ))}
        </ol>
      ) : runs.data ? (
        <p className="text-xs text-fg-muted">No imports yet.</p>
      ) : null}
    </section>
  );
}

function RunItem({ run }: { run: SyncRun }) {
  const lines = syncStatLines(run.stats);
  const period =
    typeof run.params.start === "string" && typeof run.params.end === "string"
      ? ` · ${run.params.start} to ${run.params.end}`
      : "";
  return (
    <li className="rounded-md border border-border px-3 py-2">
      <p className="flex items-center gap-1.5 text-fg">
        {run.status === "succeeded" ? (
          <CheckCircle2 className="size-4 text-success" aria-hidden />
        ) : (
          <XCircle className="size-4 text-danger" aria-hidden />
        )}
        <span className="font-medium">
          {run.status === "succeeded" ? "Imported" : "Import failed"}
        </span>
        <span className="text-fg-muted">
          {formatRelative(run.finished_at)}
          {run.started_by ? ` by ${run.started_by}` : ""}
          {period}
        </span>
      </p>
      {run.error ? (
        <p className="mt-1 text-xs text-fg-secondary">
          {run.error} Nothing from this run was saved.
        </p>
      ) : null}
      {run.status === "succeeded" ? (
        lines.length > 0 ? (
          <ul className="mt-1 grid gap-x-4 text-xs text-fg-secondary sm:grid-cols-2">
            {lines.map((line) => (
              <li key={line.label} className="flex justify-between gap-2">
                <span>{line.label}</span>
                <span className="text-fg tabular-nums">{line.value}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-xs text-fg-muted">Nothing to import.</p>
        )
      ) : null}
      {run.stats.truncated === true ? (
        <p className="mt-1 text-xs text-warning">
          Stopped at the per-run limit (2,000 records of each type), so some records were not
          imported.
        </p>
      ) : null}
    </li>
  );
}

/** Run this import on a timer, as the admin who saves the schedule. */
function ImportSchedule({ provider, canEdit }: { provider: string; canEdit: boolean }) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const key = ["organizations", organization.id, "integrations", provider, "schedule"];
  const schedule = useQuery({
    queryKey: key,
    queryFn: ({ signal }) =>
      apiRequest(`/integrations/${provider}/schedule`, {
        schema: syncScheduleSchema.nullable(),
        signal,
        headers,
      }),
  });
  const [chosen, setChosen] = useState<number | null>(null);
  const hours = chosen ?? schedule.data?.interval_hours ?? 24;
  const save = useMutation({
    mutationFn: (enabled: boolean) =>
      apiRequest(`/integrations/${provider}/schedule`, {
        method: "PUT",
        schema: syncScheduleSchema,
        headers,
        body: { enabled, interval_hours: hours, lookback_days: 7 },
      }),
    onSuccess: (data) => queryClient.setQueryData(key, data),
  });
  const remove = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/${provider}/schedule`, {
        method: "DELETE",
        schema: z.undefined(),
        headers,
      }),
    onSuccess: () => queryClient.setQueryData(key, null),
  });

  if (schedule.isPending) return null;
  if (schedule.isError) return <FormAlert>{schedule.error.message}</FormAlert>;
  const current = schedule.data;
  const label = (h: number) =>
    SYNC_INTERVALS.find((i) => i.hours === h)?.label ?? `Every ${h} hours`;

  return (
    <div className="space-y-1.5 rounded-md border border-border px-3 py-2" aria-label="Schedule">
      <p className="text-fg">
        {current?.enabled ? (
          <>
            <span className="font-medium">{label(current.interval_hours)}</span>
            <span className="text-fg-muted">
              {" "}
              · next {formatRelative(current.next_run_at)}
              {current.run_as ? ` · runs as ${current.run_as}` : ""}
              {provider === "quickbooks" ? ` · last ${current.lookback_days} days each time` : ""}
            </span>
          </>
        ) : current ? (
          <span className="text-fg-secondary">Scheduled import is off.</span>
        ) : (
          <span className="text-fg-secondary">Not scheduled: imports run only when started.</span>
        )}
      </p>
      {current?.last_error ? (
        <p role="alert" className="text-xs text-danger">
          {current.last_error}
        </p>
      ) : null}
      {canEdit ? (
        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="How often"
            className="w-40"
            value={String(hours)}
            onChange={(e) => setChosen(Number(e.target.value))}
          >
            {SYNC_INTERVALS.map((i) => (
              <option key={i.hours} value={i.hours}>
                {i.label}
              </option>
            ))}
          </Select>
          <Button
            size="sm"
            variant="secondary"
            disabled={save.isPending}
            onClick={() => save.mutate(true)}
          >
            {current?.enabled ? "Update schedule" : "Schedule"}
          </Button>
          {current ? (
            <Button
              size="sm"
              variant="ghost"
              disabled={remove.isPending}
              onClick={() => remove.mutate()}
            >
              Stop
            </Button>
          ) : null}
        </div>
      ) : null}
      {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
      {remove.isError ? <FormAlert>{remove.error.message}</FormAlert> : null}
    </div>
  );
}
