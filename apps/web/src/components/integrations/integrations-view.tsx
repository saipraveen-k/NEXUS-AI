"use client";

import {
  deliveryResultSchema,
  type Integration,
  integrationSchema,
  roleAtLeast,
  type Webhook,
  webhookCreatedSchema,
  webhookSchema,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Blocks,
  Check,
  Copy,
  KeyRound,
  Loader2,
  Plug,
  Plus,
  Power,
  Send,
  TriangleAlert,
  Webhook as WebhookIcon,
} from "lucide-react";
import { type FormEvent, Suspense, useState } from "react";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";
import { formatRelative } from "@/lib/format";

import { OAuthConnections } from "./oauth-connections";

function useIntegrations() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: ["organizations", organization.id, "integrations"],
    queryFn: ({ signal }) =>
      apiRequest("/integrations", { schema: z.array(integrationSchema), signal, headers }),
  });
}

function useWebhooks() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: ["organizations", organization.id, "integrations", "webhooks"],
    queryFn: ({ signal }) =>
      apiRequest("/integrations/webhooks", { schema: z.array(webhookSchema), signal, headers }),
  });
}

const STATUS_BADGE: Record<
  Integration["status"],
  { label: string; tone: "success" | "info" | "neutral" | "warning" }
> = {
  connected: { label: "Connected", tone: "success" },
  available: { label: "Available", tone: "info" },
  error: { label: "Needs reconnecting", tone: "warning" },
  not_configured: { label: "Not configured", tone: "warning" },
  planned: { label: "Planned", tone: "neutral" },
};

/** Integration Marketplace: every integration with its real, current availability. */
export function MarketplaceView() {
  const integrations = useIntegrations();
  if (integrations.isPending) return <Skeleton className="h-64" />;
  if (integrations.isError) {
    return (
      <EmptyState
        icon={TriangleAlert}
        title="Couldn't load integrations"
        description={integrations.error.message}
      />
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 [&>*]:min-w-0">
      {integrations.data.map((item) => {
        const badge = STATUS_BADGE[item.status];
        return (
          <Card key={item.key} className="flex flex-col gap-2 p-4">
            <div className="flex items-start justify-between gap-2">
              <span className="flex size-9 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
                {item.key === "webhooks" ? (
                  <WebhookIcon className="size-4" />
                ) : (
                  <Blocks className="size-4" />
                )}
              </span>
              <Badge tone={badge.tone}>{badge.label}</Badge>
            </div>
            <p className="text-[13px] font-medium text-fg">{item.name}</p>
            <p className="text-xs text-fg-muted">{item.category}</p>
            <p className="text-xs leading-relaxed text-fg-secondary">{item.description}</p>
            <p className="mt-auto text-[11px] [overflow-wrap:anywhere] text-fg-muted">
              {item.detail}
            </p>
          </Card>
        );
      })}
    </div>
  );
}

/** Connected Apps: OAuth connections (Google Workspace, Slack) and outbound webhooks. */
export function ConnectedAppsView() {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const webhooks = useWebhooks();
  const integrations = useIntegrations();
  const webhookIntegration = integrations.data?.find((i) => i.key === "webhooks");
  const [secret, setSecret] = useState<{ name: string; value: string } | null>(null);

  return (
    <div className="space-y-4">
      <Suspense fallback={<Skeleton className="h-40" />}>
        <OAuthConnections />
      </Suspense>

      {secret ? (
        <SecretOnce name={secret.name} secret={secret.value} onDone={() => setSecret(null)} />
      ) : null}

      <Card>
        <CardHeader>
          <div>
            <CardTitle className="flex items-center gap-2">
              <WebhookIcon className="size-4 text-accent" /> Outbound webhooks
            </CardTitle>
            <CardDescription>
              Agents can propose messages to these endpoints. Every send needs approval and is
              signed with the endpoint&apos;s secret (X-Nexus-Signature).
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {webhookIntegration?.status === "not_configured" ? (
            <FormAlert>{webhookIntegration.detail}</FormAlert>
          ) : null}
          {webhooks.isPending ? (
            <Skeleton className="h-20" />
          ) : webhooks.isError ? (
            <FormAlert>{webhooks.error.message}</FormAlert>
          ) : webhooks.data.length === 0 ? (
            <EmptyState
              size="sm"
              icon={Plug}
              title="No endpoints yet"
              description="Add a Slack incoming webhook, a Zapier or Make hook, or your own HTTPS endpoint."
            />
          ) : (
            <ul className="divide-y divide-border rounded-md border border-border">
              {webhooks.data.map((hook) => (
                <WebhookRow key={hook.id} hook={hook} canManage={isAdmin} onSecret={setSecret} />
              ))}
            </ul>
          )}
          {isAdmin && webhookIntegration?.status !== "not_configured" ? (
            <AddWebhookForm onCreated={(name, value) => setSecret({ name, value })} />
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}

function WebhookRow({
  hook,
  canManage,
  onSecret,
}: {
  hook: Webhook;
  canManage: boolean;
  onSecret: (s: { name: string; value: string }) => void;
}) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ["organizations", organization.id, "integrations"] });

  const test = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/webhooks/${hook.id}/test`, {
        method: "POST",
        schema: deliveryResultSchema,
        headers,
      }),
    onSuccess: refresh,
  });
  const toggle = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/webhooks/${hook.id}`, {
        method: "PATCH",
        body: { status: hook.status === "active" ? "disabled" : "active" },
        schema: webhookSchema,
        headers,
      }),
    onSuccess: refresh,
  });
  const rotate = useMutation({
    mutationFn: () =>
      apiRequest(`/integrations/webhooks/${hook.id}/rotate-secret`, {
        method: "POST",
        schema: webhookCreatedSchema,
        headers,
      }),
    onSuccess: (created) => onSecret({ name: created.name, value: created.secret }),
  });

  return (
    <li className="flex flex-col gap-2 px-3 py-3 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1">
        <p className="flex items-center gap-2 text-[13px] font-medium text-fg">
          {hook.name}
          <Badge tone={hook.status === "active" ? "success" : "neutral"}>{hook.status}</Badge>
        </p>
        <p className="truncate font-mono text-[11px] text-fg-muted" title={hook.url}>
          {hook.url}
        </p>
        <p className="text-[11px] text-fg-muted">
          {hook.last_delivery_at
            ? `Last delivery ${formatRelative(hook.last_delivery_at)} · ${hook.last_delivery_status ?? "failed"}`
            : "Never delivered"}
          {test.data ? (
            <span className={test.data.delivered ? "text-success" : "text-danger"}>
              {" "}
              · Test{" "}
              {test.data.delivered
                ? `delivered (HTTP ${test.data.status_code})`
                : `failed: ${test.data.error}`}
            </span>
          ) : null}
        </p>
      </div>
      {canManage ? (
        <div className="flex gap-1">
          <Button
            size="sm"
            variant="ghost"
            onClick={() => test.mutate()}
            disabled={test.isPending || hook.status !== "active"}
          >
            {test.isPending ? <Loader2 className="animate-spin" /> : <Send />} Test
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => rotate.mutate()}
            disabled={rotate.isPending}
          >
            <KeyRound /> Rotate secret
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => toggle.mutate()}
            disabled={toggle.isPending}
          >
            <Power /> {hook.status === "active" ? "Disable" : "Enable"}
          </Button>
        </div>
      ) : null}
    </li>
  );
}

function AddWebhookForm({ onCreated }: { onCreated: (name: string, secret: string) => void }) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const create = useMutation({
    mutationFn: () =>
      apiRequest("/integrations/webhooks", {
        method: "POST",
        body: { name: name.trim(), url: url.trim() },
        schema: webhookCreatedSchema,
        headers,
      }),
    onSuccess: (created) => {
      setName("");
      setUrl("");
      onCreated(created.name, created.secret);
      void queryClient.invalidateQueries({
        queryKey: ["organizations", organization.id, "integrations"],
      });
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (name.trim().length >= 2 && url.trim()) create.mutate();
  };
  return (
    <form
      onSubmit={submit}
      className="grid gap-3 rounded-md border border-dashed border-border p-3 sm:grid-cols-[12rem_1fr_auto] sm:items-end"
    >
      <Field id="hook-name" label="Name">
        <Input
          id="hook-name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="team-updates"
          maxLength={60}
        />
      </Field>
      <Field id="hook-url" label="HTTPS URL">
        <Input
          id="hook-url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://hooks.slack.com/services/…"
        />
      </Field>
      <Button type="submit" variant="primary" disabled={create.isPending}>
        {create.isPending ? <Loader2 className="animate-spin" /> : <Plus />} Add endpoint
      </Button>
      {create.isError ? (
        <div className="sm:col-span-3">
          <FormAlert>{create.error.message}</FormAlert>
        </div>
      ) : null}
    </form>
  );
}

function SecretOnce({
  name,
  secret,
  onDone,
}: {
  name: string;
  secret: string;
  onDone: () => void;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <Card className="border-warning/40 p-4" role="alert">
      <p className="text-[13px] font-medium text-fg">Signing secret for “{name}”</p>
      <p className="mt-1 text-xs text-fg-secondary">
        Copy it now and store it with the receiver. It will not be shown again.
      </p>
      <div className="mt-3 flex items-center gap-2">
        <code className="flex-1 truncate rounded-md border border-border bg-bg-subtle px-3 py-2 font-mono text-xs text-fg">
          {secret}
        </code>
        <Button
          size="sm"
          onClick={() => void navigator.clipboard.writeText(secret).then(() => setCopied(true))}
          aria-label="Copy secret"
        >
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone}>
          Done
        </Button>
      </div>
    </Card>
  );
}
