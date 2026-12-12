"use client";

import { type AgentDetail, agentTestResultSchema, type ProviderStatus } from "@nexus/shared-types";
import { useMutation } from "@tanstack/react-query";
import { FlaskConical, Loader2, PlugZap, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FormAlert } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import { useOrgHeaders } from "@/hooks/use-agents";
import { formatAiCost } from "@/lib/ai-cost";
import { apiRequest } from "@/lib/api/client";

const MAX_INPUT = 8_000;

export function AgentTestPanel({
  agent,
  provider,
  canRun,
}: {
  agent: AgentDetail;
  provider: ProviderStatus;
  canRun: boolean;
}) {
  const headers = useOrgHeaders();
  const [input, setInput] = useState("");
  const run = useMutation({
    mutationFn: (text: string) =>
      apiRequest(`/agents/${agent.id}/test`, {
        method: "POST",
        body: { input: text },
        schema: agentTestResultSchema,
        headers,
      }),
  });

  if (!provider.configured) {
    return (
      <Card>
        <EmptyState
          icon={PlugZap}
          title="Connect an AI provider to run test runs"
          description="Set GEMINI_API_KEY (free tier available) or ANTHROPIC_API_KEY on the API server and restart it. Until then, agents can be configured but not run, and no fake answers are produced."
          className="min-h-64"
        />
      </Card>
    );
  }
  if (!canRun) {
    return (
      <Card>
        <EmptyState
          icon={FlaskConical}
          title="Admins only"
          description="Test runs spend the organization's model budget, so only admins and owners can start them."
          className="min-h-64"
        />
      </Card>
    );
  }

  const result = run.data;
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader className="flex-col items-start gap-0.5">
          <CardTitle>Prompt</CardTitle>
          <CardDescription>
            Runs version {agent.current_version} once against its model. Tools are not executed in
            test runs. Token usage is recorded and the run is audited.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              if (input.trim()) run.mutate(input.trim());
            }}
          >
            <label htmlFor="test-input" className="sr-only">
              Test prompt
            </label>
            <Textarea
              id="test-input"
              rows={8}
              maxLength={MAX_INPUT}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask the agent something it should be able to handle…"
            />
            <div className="flex items-center justify-between">
              <span className="text-xs text-fg-muted tabular">
                {input.length.toLocaleString()} / {MAX_INPUT.toLocaleString()}
              </span>
              <Button type="submit" variant="primary" disabled={!input.trim() || run.isPending}>
                {run.isPending ? <Loader2 className="animate-spin" /> : <FlaskConical />}
                {run.isPending ? "Running…" : "Run test"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card aria-live="polite">
        <CardHeader>
          <CardTitle>Response</CardTitle>
          {result ? (
            <div className="flex flex-wrap gap-1.5">
              <Badge tone={result.stop_reason === "end_turn" ? "success" : "warning"}>
                {result.stop_reason.replace("_", " ")}
              </Badge>
              {result.fallback_used ? <Badge tone="info">Fallback model</Badge> : null}
            </div>
          ) : null}
        </CardHeader>
        <CardContent>
          {run.isError ? (
            <FormAlert>{run.error.message}</FormAlert>
          ) : result ? (
            <div className="space-y-3">
              {result.warnings.map((warning) => (
                <p key={warning} className="flex items-center gap-1.5 text-xs text-warning">
                  <TriangleAlert className="size-3.5" aria-hidden /> {warning}
                </p>
              ))}
              {/* Plain text on purpose: model output is never rendered as HTML. */}
              <div className="max-h-[28rem] overflow-y-auto rounded-md border border-border bg-bg-subtle p-3 text-[13px] leading-relaxed whitespace-pre-wrap text-fg">
                {result.output || <span className="text-fg-muted">(no text returned)</span>}
              </div>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-4">
                <Metric label="Model" value={result.model_id} />
                <Metric
                  label="Tokens"
                  value={`${result.usage.input_tokens.toLocaleString()} in · ${result.usage.output_tokens.toLocaleString()} out`}
                />
                <Metric label="Est. cost" value={formatAiCost(result.estimated_cost_usd)} />
                <Metric label="Latency" value={`${(result.latency_ms / 1000).toFixed(1)} s`} />
              </dl>
            </div>
          ) : (
            <p className="py-10 text-center text-xs text-fg-muted">
              The agent&apos;s answer will appear here.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-fg-muted">{label}</dt>
      <dd className="truncate text-fg tabular" title={value}>
        {value}
      </dd>
    </div>
  );
}
