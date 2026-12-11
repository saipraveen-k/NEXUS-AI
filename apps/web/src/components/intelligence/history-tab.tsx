"use client";

import {
  type RegistryModel,
  ROUTING_TRIGGER_LABELS,
  type RoutingDecision,
  type RoutingDecisionDetail,
  type RoutingTrigger,
} from "@nexus/shared-types";
import { History } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { useRoutingDecision, useRoutingDecisions } from "@/hooks/use-intelligence";

import {
  CandidateTable,
  formatLatency,
  formatMoney,
  humanize,
  QueryState,
  Table,
  tableHead,
  Td,
  Th,
} from "./shared";

const when = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" });

function outcome(decision: RoutingDecision) {
  if (decision.selected_model_id === null) return <Badge tone="danger">No model</Badge>;
  if (decision.outcome === null) return <Badge>Not run</Badge>;
  const tone = { succeeded: "success", failed: "danger", cancelled: "neutral" } as const;
  return <Badge tone={tone[decision.outcome]}>{humanize(decision.outcome)}</Badge>;
}

export function HistoryTab({ models }: { models: RegistryModel[] }) {
  const [trigger, setTrigger] = useState<RoutingTrigger | "">("");
  const [modelId, setModelId] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const history = useRoutingDecisions({
    ...(trigger ? { trigger } : {}),
    ...(modelId ? { modelId } : {}),
  });
  const items = history.data?.pages.flatMap((page) => page.items) ?? [];
  const nameOf = (id: string | null) =>
    id === null ? "None" : (models.find((model) => model.id === id)?.display_name ?? id);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-3">
        <Select
          aria-label="Reason"
          className="w-44"
          value={trigger}
          onChange={(event) => setTrigger(event.target.value as RoutingTrigger | "")}
        >
          <option value="">Every reason</option>
          {Object.entries(ROUTING_TRIGGER_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Model"
          className="w-52"
          value={modelId}
          onChange={(event) => setModelId(event.target.value)}
        >
          <option value="">Every model</option>
          {models.map((model) => (
            <option key={model.id} value={model.id}>
              {model.display_name}
            </option>
          ))}
        </Select>
      </div>
      <QueryState query={history} what="routing history">
        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Routing history</CardTitle>
            <CardDescription>
              Every choice, newest first. Entries hold scores and reasons, never the task&apos;s
              text, and can&apos;t be edited.
            </CardDescription>
          </CardHeader>
          {items.length === 0 ? (
            <EmptyState
              icon={History}
              title={trigger || modelId ? "Nothing matches" : "No decisions yet"}
              description={
                trigger || modelId
                  ? "Try another filter."
                  : "Each time an agent runs, the choice of model is recorded here."
              }
            />
          ) : (
            <Table label="Routing history">
              <thead className={tableHead}>
                <tr>
                  <Th>When</Th>
                  <Th>Agent</Th>
                  <Th>Model</Th>
                  <Th>Reason</Th>
                  <Th>Difficulty</Th>
                  <Th>Result</Th>
                  <Th>
                    <span className="sr-only">Details</span>
                  </Th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {items.map((decision) => (
                  <tr key={decision.id}>
                    <Td className="whitespace-nowrap">
                      {when.format(new Date(decision.created_at))}
                    </Td>
                    <Td className="text-fg">
                      {decision.agent_name}
                      {decision.task_id === null ? (
                        <span className="block text-xs text-fg-muted">Test run</span>
                      ) : null}
                    </Td>
                    <Td className="text-fg">{nameOf(decision.selected_model_id)}</Td>
                    <Td>
                      {decision.routing_mode === "fixed"
                        ? "Fixed model"
                        : ROUTING_TRIGGER_LABELS[decision.trigger]}
                    </Td>
                    <Td>
                      {humanize(decision.complexity_class)} ({decision.complexity_score.toFixed(0)})
                    </Td>
                    <Td>{outcome(decision)}</Td>
                    <Td className="text-right">
                      <Button size="sm" variant="ghost" onClick={() => setOpen(decision.id)}>
                        Details
                      </Button>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Card>
        {history.hasNextPage ? (
          <div className="flex justify-center">
            <Button
              disabled={history.isFetchingNextPage}
              onClick={() => void history.fetchNextPage()}
            >
              {history.isFetchingNextPage ? "Loading…" : "Show older"}
            </Button>
          </div>
        ) : null}
      </QueryState>
      <DecisionDialog id={open} onOpen={setOpen} nameOf={nameOf} />
    </div>
  );
}

function DecisionDialog({
  id,
  onOpen,
  nameOf,
}: {
  id: string | null;
  onOpen: (id: string | null) => void;
  nameOf: (id: string | null) => string;
}) {
  const decision = useRoutingDecision(id);
  return (
    <Dialog open={id !== null} onOpenChange={(open) => (open ? null : onOpen(null))}>
      <DialogContent className="top-[6vh] max-h-[88vh] max-w-3xl overflow-y-auto">
        <div className="space-y-5 p-5">
          <div className="space-y-1 pr-8">
            <DialogTitle className="text-sm font-medium text-fg">Why this model?</DialogTitle>
            <DialogDescription className="text-[13px] text-fg-secondary">
              {decision.data?.decision_reason ?? "Loading the decision."}
            </DialogDescription>
          </div>
          <QueryState query={decision} what="this decision">
            {decision.data ? (
              <DecisionBody decision={decision.data} onOpen={onOpen} nameOf={nameOf} />
            ) : null}
          </QueryState>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function DecisionBody({
  decision,
  onOpen,
  nameOf,
}: {
  decision: RoutingDecisionDetail;
  onOpen: (id: string) => void;
  nameOf: (id: string | null) => string;
}) {
  const breakdown = Object.entries(
    (decision.analysis.breakdown as Record<string, number> | undefined) ?? {},
  );
  return (
    <>
      <section className="space-y-2">
        <h3 className="text-[13px] font-medium text-fg">How the task was read</h3>
        <p className="text-[13px] text-fg-secondary">
          {humanize(decision.complexity_class)} {humanize(decision.category).toLowerCase()} task,
          complexity {decision.complexity_score.toFixed(0)} of 100. Privacy:{" "}
          {String(decision.analysis.privacy_class)}. Policy version {decision.policy_version}.
        </p>
        <p className="text-xs text-fg-muted">
          {breakdown.map(([name, score]) => `${humanize(name)} ${Math.round(score)}`).join(" · ")}
        </p>
      </section>
      <section className="space-y-2">
        <h3 className="text-[13px] font-medium text-fg">Models considered</h3>
        <CandidateTable candidates={decision.candidates} selected={decision.selected_model_id} />
      </section>
      <section className="space-y-2">
        <h3 className="text-[13px] font-medium text-fg">Calls made</h3>
        {decision.execution.length === 0 ? (
          <p className="text-[13px] text-fg-secondary">No call was made for this decision.</p>
        ) : (
          <Table label="Calls made">
            <thead className={tableHead}>
              <tr>
                <Th>Call</Th>
                <Th>Result</Th>
                <Th className="text-right">Time</Th>
                <Th className="text-right">Tokens</Th>
                <Th className="text-right">Est. cost</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {decision.execution.map((attempt) => (
                <tr key={attempt.id}>
                  <Td>{attempt.attempt_number}</Td>
                  <Td>
                    {humanize(attempt.status)}
                    {(attempt.failure_code ?? attempt.evaluation_reason) ? (
                      <span className="block text-xs text-fg-muted">
                        {humanize(attempt.failure_code ?? attempt.evaluation_reason ?? "")}
                      </span>
                    ) : null}
                  </Td>
                  <Td className="text-right tabular-nums">{formatLatency(attempt.latency_ms)}</Td>
                  <Td className="text-right tabular-nums">
                    {attempt.input_tokens === null
                      ? "Not reported"
                      : `${attempt.input_tokens.toLocaleString()} in, ${(attempt.output_tokens ?? 0).toLocaleString()} out`}
                  </Td>
                  <Td className="text-right tabular-nums">
                    {attempt.cost_status === "free_tier"
                      ? "Free tier"
                      : formatMoney(attempt.estimated_cost_usd)}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </section>
      {decision.related.length > 1 ? (
        <section className="space-y-2">
          <h3 className="text-[13px] font-medium text-fg">All choices in this run</h3>
          <ol className="space-y-1 text-[13px]">
            {decision.related.map((item) => (
              <li key={item.id} className="flex items-center gap-2">
                <span className="text-fg-secondary">{ROUTING_TRIGGER_LABELS[item.trigger]}:</span>
                {item.id === decision.id ? (
                  <span className="text-fg">{nameOf(item.selected_model_id)} (this one)</span>
                ) : (
                  <Button size="sm" variant="ghost" onClick={() => onOpen(item.id)}>
                    {nameOf(item.selected_model_id)}
                  </Button>
                )}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
    </>
  );
}
