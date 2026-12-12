"use client";

import {
  CONNECT_ERROR_MESSAGE,
  connectStartSchema,
  disconnectResultSchema,
  IMPORT_PROVIDERS,
  type Integration,
  integrationSchema,
  roleAtLeast,
  scopeLabel,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Link2, Loader2, Power, RefreshCw, TriangleAlert } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { useConfirm } from "@/components/ui/confirm-dialog";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";
import { formatRelative } from "@/lib/format";

import { ImportRuns } from "./import-runs";

const PROVIDER_TOOLS: Record<string, string> = {
  google_workspace:
    "Agents can search and read Gmail and list calendar events. Sending email and creating events always wait for approval.",
  microsoft_365:
    "Agents can search and read Outlook mail and list calendar events. Sending email and creating events always wait for approval.",
  slack:
    "Agents can list channels and read the ones the app was added to. Every post waits for approval.",
  hubspot: "Read-only access to HubSpot contacts and deals, imported into the CRM by an admin.",
  quickbooks:
    "Read-only access to QuickBooks transactions, imported into the Finance ledger by an admin.",
};

function useIntegrationList() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: ["organizations", organization.id, "integrations"],
    queryFn: ({ signal }) =>
      apiRequest("/integrations", { schema: z.array(integrationSchema), signal, headers }),
  });
}

/** Shows the result the OAuth callback put in the URL (?connected= / ?error=). */
export function ConnectResult({ integrations }: { integrations: Integration[] }) {
  const params = useSearchParams();
  const connected = params.get("connected");
  const error = params.get("error");
  const name = (key: string | null) =>
    integrations.find((i) => i.key === key)?.name ?? "The integration";
  if (connected) {
    return (
      <p
        role="status"
        className="flex items-center gap-2 rounded-md bg-success-subtle px-3 py-2 text-[13px] text-success"
      >
        <CheckCircle2 className="size-4" aria-hidden />
        {name(connected)} is connected.
        {params.get("partial")
          ? " Some permissions weren't granted; actions that need them will say so."
          : ""}
      </p>
    );
  }
  if (error) {
    return (
      <FormAlert>
        {CONNECT_ERROR_MESSAGE[error] ?? "The connection didn't complete. Start it again."}
      </FormAlert>
    );
  }
  return null;
}

/** OAuth integrations: honest status, admin controls and (HubSpot, QuickBooks) imports. */
export function OAuthConnections() {
  const integrations = useIntegrationList();
  if (integrations.isPending) return <Skeleton className="h-40" />;
  if (integrations.isError) return <FormAlert>{integrations.error.message}</FormAlert>;
  const items = integrations.data.filter((i) => i.oauth);
  return (
    <div className="space-y-3">
      <ConnectResult integrations={integrations.data} />
      <div className="grid gap-3 lg:grid-cols-2">
        {items.map((item) => (
          <ConnectionCard key={item.key} item={item} />
        ))}
      </div>
    </div>
  );
}

const BADGE = {
  connected: { label: "Connected", tone: "success" },
  available: { label: "Not connected", tone: "info" },
  error: { label: "Needs reconnecting", tone: "danger" },
  not_configured: { label: "Not configured", tone: "warning" },
  planned: { label: "Planned", tone: "neutral" },
} as const;

function ConnectionCard({ item }: { item: Integration }) {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();

  const connect = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/${item.key}/connect`, {
        method: "POST",
        schema: connectStartSchema,
        headers,
      }),
    onSuccess: ({ authorize_url }) => window.location.assign(authorize_url),
  });
  const confirm = useConfirm();
  const disconnect = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/${item.key}`, {
        method: "DELETE",
        schema: disconnectResultSchema,
        headers,
      }),
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: ["organizations", organization.id, "integrations"],
      }),
  });
  const badge = BADGE[item.status];
  const linked = item.status === "connected" || item.status === "error";

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-2">
        <div className="space-y-1">
          <CardTitle className="flex items-center gap-2">
            <Link2 className="size-4 text-accent" aria-hidden /> {item.name}
          </CardTitle>
          <CardDescription>{PROVIDER_TOOLS[item.key] ?? item.description}</CardDescription>
        </div>
        <Badge tone={badge.tone}>{badge.label}</Badge>
      </CardHeader>
      <CardContent className="space-y-3 text-[13px]">
        {item.status === "not_configured" || item.status === "error" ? (
          <p className="flex gap-2 text-fg-secondary">
            <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden />
            <span className="min-w-0 [overflow-wrap:anywhere]">{item.detail}</span>
          </p>
        ) : null}
        {linked ? (
          <div className="space-y-1">
            <p className="text-fg">
              Account: <span className="font-medium">{item.account_name}</span>
              {item.connected_at ? (
                <span className="text-fg-muted">
                  {" "}
                  · updated {formatRelative(item.connected_at)}
                </span>
              ) : null}
            </p>
            {item.scopes.length > 0 ? (
              <ul aria-label="Granted permissions" className="flex flex-wrap gap-1">
                {item.scopes.map((scope) => (
                  <li key={scope}>
                    <Badge tone="neutral">{scopeLabel(scope)}</Badge>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
        {linked && (IMPORT_PROVIDERS as readonly string[]).includes(item.key) ? (
          <ImportRuns
            provider={item.key}
            name={item.name}
            canImport={isAdmin && item.status === "connected"}
          />
        ) : null}
        {connect.isError ? <FormAlert>{connect.error.message}</FormAlert> : null}
        {disconnect.isError ? <FormAlert>{disconnect.error.message}</FormAlert> : null}
        {disconnect.data && !disconnect.data.revoked_by_provider ? (
          <p className="text-xs text-fg-muted">
            Disconnected here. The provider didn&apos;t confirm revoking access; you can also remove
            the app in your {item.name} account settings.
          </p>
        ) : null}
        {isAdmin && item.status !== "not_configured" && item.status !== "planned" ? (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={connect.isPending} onClick={() => connect.mutate()}>
              {connect.isPending ? (
                <Loader2 className="animate-spin" />
              ) : linked ? (
                <RefreshCw />
              ) : (
                <Link2 />
              )}
              {linked ? "Reconnect" : `Connect ${item.name}`}
            </Button>
            {linked ? (
              <Button
                size="sm"
                variant="ghost"
                disabled={disconnect.isPending}
                onClick={async () => {
                  const ok = await confirm({
                    title: `Disconnect ${item.name}?`,
                    description: "Agents lose access and the stored tokens are deleted.",
                    confirmLabel: "Disconnect",
                  });
                  if (ok) disconnect.mutate();
                }}
              >
                <Power />
                Disconnect
              </Button>
            ) : null}
          </div>
        ) : !isAdmin && item.status === "available" ? (
          <p className="text-xs text-fg-muted">An admin can connect this.</p>
        ) : null}
      </CardContent>
    </Card>
  );
}
