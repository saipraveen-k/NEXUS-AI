"use client";

import { AI_PROVIDER_LABELS, type RoutingCandidate } from "@nexus/shared-types";
import { TriangleAlert } from "lucide-react";
import type * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import type { SavePolicy } from "@/hooks/use-intelligence";
import { cn } from "@/lib/utils";

/** Dollars from a decimal string. Small amounts keep the digits that matter. */
export function formatMoney(value: string | null): string {
  if (value === null) return "Unknown";
  const amount = Number(value);
  if (amount === 0) return "$0.00";
  if (amount < 0.000001) return "<$0.000001";
  return `$${amount < 0.01 ? amount.toFixed(6).replace(/0+$/, "") : amount.toFixed(2)}`;
}

export const formatLatency = (ms: number | null) =>
  ms === null ? "–" : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`;

export const providerLabel = (id: string) => AI_PROVIDER_LABELS[id] ?? id;

export const humanize = (code: string) =>
  code.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

interface QueryLike {
  isPending: boolean;
  isError: boolean;
  error: Error | null;
  refetch: () => unknown;
}

/** Loading and error states shared by every tab. */
export function QueryState({
  query,
  what,
  children,
}: {
  query: QueryLike;
  what: string;
  children: React.ReactNode;
}) {
  if (query.isPending) return <Skeleton className="h-48" aria-label={`Loading ${what}`} />;
  if (query.isError) {
    return (
      <EmptyState
        icon={TriangleAlert}
        title={`Couldn't load ${what}`}
        description={query.error?.message}
        action={
          <Button size="sm" onClick={() => void query.refetch()}>
            Try again
          </Button>
        }
      />
    );
  }
  return children;
}

/** What happened to the last save. Shown after the form restarts from the saved version. */
export function SaveState({ save }: { save: SavePolicy }) {
  if (save.isError) return <FormAlert>{save.error.message}</FormAlert>;
  if (!save.isSuccess) return null;
  return (
    <p role="status" className="text-xs text-success">
      Saved as version {save.data.version}.
    </p>
  );
}

export function Th({ className, ...props }: React.ComponentProps<"th">) {
  return <th scope="col" className={cn("px-4 py-2 font-medium", className)} {...props} />;
}

export function Td({ className, ...props }: React.ComponentProps<"td">) {
  return <td className={cn("px-4 py-2.5 text-fg-secondary", className)} {...props} />;
}

export function Table({ children, label }: { children: React.ReactNode; label: string }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[13px]" aria-label={label}>
        {children}
      </table>
    </div>
  );
}

export const tableHead = "border-y border-border bg-bg-subtle text-xs text-fg-muted";

/** Every model that was considered, best first, with its scores or why it was ruled out. */
export function CandidateTable({
  candidates,
  selected,
}: {
  candidates: RoutingCandidate[];
  selected: string | null;
}) {
  return (
    <Table label="Models considered">
      <thead className={tableHead}>
        <tr>
          <Th>Model</Th>
          <Th className="text-right">Score</Th>
          <Th className="text-right">Est. cost</Th>
          <Th>Why</Th>
        </tr>
      </thead>
      <tbody className="divide-y divide-border">
        {candidates.map((candidate) => (
          <tr key={candidate.model_id}>
            <Td className="text-fg">
              <span className="flex flex-wrap items-center gap-2">
                {candidate.display_name}
                {candidate.model_id === selected ? <Badge tone="accent">Chosen</Badge> : null}
              </span>
            </Td>
            <Td className="text-right tabular-nums">
              {candidate.total === null ? "–" : candidate.total.toFixed(1)}
            </Td>
            <Td className="text-right tabular-nums">{formatMoney(candidate.estimated_cost_usd)}</Td>
            <Td className="text-xs">
              {candidate.eligible
                ? Object.entries(candidate.scores)
                    .map(([name, score]) => `${name} ${Math.round(score)}`)
                    .join(" · ")
                : `Ruled out: ${candidate.reasons.join("; ")}`}
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}
