"use client";

import {
  DEFAULT_ROUTING_POLICY,
  type IntelligenceStatus,
  OPTIMIZATION_LABELS,
  PRIVACY_POLICY_LABELS,
  roleAtLeast,
} from "@nexus/shared-types";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useAgents } from "@/hooks/use-agents";
import { useRoutingMetrics, useRoutingPreview } from "@/hooks/use-intelligence";

import { CandidateTable, formatMoney, providerLabel, QueryState } from "./shared";

export function OverviewTab({ status }: { status: IntelligenceStatus }) {
  const { organization } = useSession();
  const metrics = useRoutingMetrics(30);
  const { policy } = status;

  return (
    <div className="space-y-4">
      {!status.enabled ? (
        <FormAlert>
          The operator turned adaptive routing off for this server. Every agent uses its own model.
        </FormAlert>
      ) : null}
      <QueryState query={metrics} what="the last 30 days">
        {metrics.data ? (
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4 [&>*]:min-w-0">
            <Stat
              label="Model calls"
              value={metrics.data.attempts.toLocaleString()}
              note={
                metrics.data.attempts
                  ? `${metrics.data.succeeded.toLocaleString()} succeeded`
                  : "Nothing has run yet"
              }
            />
            <Stat
              label="Estimated cost"
              value={formatMoney(metrics.data.known_cost_usd)}
              note={
                metrics.data.unknown_cost_calls
                  ? `Plus ${metrics.data.unknown_cost_calls} calls of unknown cost`
                  : "At list price, last 30 days"
              }
            />
            <Stat
              label="Escalations"
              value={metrics.data.escalations.toLocaleString()}
              note="Retried on a stronger model"
            />
            <Stat
              label="Failovers"
              value={metrics.data.failovers.toLocaleString()}
              note="Moved off a failing model"
            />
          </dl>
        ) : null}
      </QueryState>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>How models are chosen</CardTitle>
            <Badge tone={policy ? "accent" : "neutral"}>
              {policy ? `${policy.name}, version ${policy.version}` : "Built-in defaults"}
            </Badge>
          </CardHeader>
          <CardContent>
            <dl className="space-y-2 text-[13px]">
              <Row label="Adaptive agents">{status.adaptive_agents}</Row>
              <Row label="Agents with a fixed model">{status.fixed_agents}</Row>
              <Row label="Optimize for">
                {OPTIMIZATION_LABELS[policy?.optimization ?? "balanced"]}
              </Row>
              <Row label="Privacy">
                {PRIVACY_POLICY_LABELS[(policy ?? DEFAULT_ROUTING_POLICY).privacy_policy]}
              </Row>
              <Row label="Adaptive routing">
                {policy?.routing_mode === "fixed" ? "Off for this organization" : "On"}
              </Row>
            </dl>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Providers</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-[13px]">
              {status.providers.map((provider) => (
                <li key={provider.id} className="flex items-center justify-between gap-3">
                  <span className="text-fg">{providerLabel(provider.id)}</span>
                  <span className="flex items-center gap-2">
                    {provider.connected && provider.billing_tier === "free" ? (
                      <Badge>Free tier</Badge>
                    ) : null}
                    <Badge
                      tone={
                        !provider.connected ? "neutral" : provider.paused ? "warning" : "success"
                      }
                    >
                      {!provider.connected
                        ? "Not connected"
                        : provider.paused
                          ? "Paused after errors"
                          : "Connected"}
                    </Badge>
                  </span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {roleAtLeast(organization.role, "admin") ? <PreviewCard /> : null}
    </div>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface px-4 py-3">
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="mt-1 text-xl font-medium text-fg tabular-nums">{value}</dd>
      <dd className="text-xs text-fg-muted">{note}</dd>
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-fg-secondary">{label}</dt>
      <dd className="text-right text-fg">{children}</dd>
    </div>
  );
}

function PreviewCard() {
  const agents = useAgents();
  const preview = useRoutingPreview();
  const [input, setInput] = useState("");
  const [agentId, setAgentId] = useState("");

  return (
    <Card>
      <CardHeader className="flex-col items-start gap-0.5">
        <CardTitle>Try a task</CardTitle>
        <CardDescription>
          See which model would be chosen. Nothing is sent to a model, and nothing is saved.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            preview.mutate({ input, agent_id: agentId || null });
          }}
        >
          <Field id="preview-input" label="Task">
            <Textarea
              {...fieldControlProps("preview-input", undefined)}
              rows={3}
              maxLength={20_000}
              value={input}
              onChange={(event) => setInput(event.target.value)}
            />
          </Field>
          <div className="flex flex-wrap items-end gap-3">
            <Field id="preview-agent" label="Agent" className="min-w-56">
              <Select
                id="preview-agent"
                value={agentId}
                onChange={(event) => setAgentId(event.target.value)}
              >
                <option value="">No agent (no tools)</option>
                {(agents.data ?? []).map((agent) => (
                  <option key={agent.id} value={agent.id}>
                    {agent.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Button type="submit" variant="primary" disabled={!input.trim() || preview.isPending}>
              Show the choice
            </Button>
          </div>
        </form>
        {preview.isError ? <FormAlert>{preview.error.message}</FormAlert> : null}
        {preview.data ? (
          <div className="space-y-3" role="status">
            <p className="text-[13px] text-fg">{preview.data.reason}</p>
            <CandidateTable
              candidates={preview.data.candidates}
              selected={preview.data.selected_model_id}
            />
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
