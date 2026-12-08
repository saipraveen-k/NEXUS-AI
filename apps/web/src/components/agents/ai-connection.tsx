"use client";

import {
  AI_PROVIDER_KEYS,
  AI_PROVIDER_LABELS,
  type ProviderStatus,
  providerStatusSchema,
  roleAtLeast,
} from "@nexus/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, PlugZap, RefreshCw } from "lucide-react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";
import { formatRelative } from "@/lib/format";

function statusBadge(status: ProviderStatus) {
  if (!status.configured) return <Badge tone="warning">Not connected</Badge>;
  if (status.reachable === true) return <Badge tone="success">Connected</Badge>;
  if (status.reachable === false) return <Badge tone="danger">Connection failed</Badge>;
  return <Badge>Not checked</Badge>;
}

function KeyName({ name }: { name: string }) {
  return <code className="rounded-sm bg-bg-subtle px-1 font-mono text-[11px] text-fg">{name}</code>;
}

/**
 * Honest status of each AI provider. Keys live on the API server, never in the browser.
 * `providers` lists every supported provider; `summary` is used when an older API sends none.
 */
export function AiConnection({
  summary,
  providers,
}: {
  summary: ProviderStatus;
  providers: ProviderStatus[];
}) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const anyConfigured = summary.configured;
  const canCheck = roleAtLeast(organization.role, "admin") && anyConfigured;
  const rows = providers.length > 0 ? providers : [summary];

  const check = useMutation({
    mutationFn: () =>
      apiRequest("/ai/provider/check", { method: "POST", schema: providerStatusSchema, headers }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["ai", "catalog"] }),
  });

  return (
    <Card className="flex flex-col gap-3 p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
            <PlugZap className="size-4" strokeWidth={1.75} />
          </span>
          <div className="space-y-0.5">
            <p className="text-sm font-medium text-fg">AI providers</p>
            <p className="text-xs text-fg-muted">
              {anyConfigured
                ? "Each agent runs on the provider of the model it is set to use."
                : "Agents can be configured now. To run them, connect at least one provider below. Keys never reach the browser."}
            </p>
          </div>
        </div>
        {canCheck ? (
          <Button size="sm" onClick={() => check.mutate()} disabled={check.isPending}>
            {check.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />}
            Check connections
          </Button>
        ) : null}
      </div>
      <ul className="divide-y divide-border rounded-lg border border-border">
        {rows.map((status) => (
          <li key={status.provider} className="space-y-0.5 px-3 py-2">
            <p className="flex flex-wrap items-center gap-2 text-sm text-fg">
              {AI_PROVIDER_LABELS[status.provider] ?? status.provider} {statusBadge(status)}
            </p>
            <p className="text-xs text-fg-muted">
              {status.configured ? (
                <>
                  {status.detail}
                  {status.checked_at ? ` Checked ${formatRelative(status.checked_at)}.` : null}
                </>
              ) : AI_PROVIDER_KEYS[status.provider] ? (
                <>
                  Set <KeyName name={AI_PROVIDER_KEYS[status.provider]!} /> on the API server and
                  worker, then restart them.
                </>
              ) : (
                status.detail
              )}
            </p>
          </li>
        ))}
      </ul>
      {check.isError ? <p className="text-xs text-danger">{check.error.message}</p> : null}
    </Card>
  );
}
