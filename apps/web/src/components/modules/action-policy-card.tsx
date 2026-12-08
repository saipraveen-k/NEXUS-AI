"use client";

import { organizationSchema, roleAtLeast } from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Loader2 } from "lucide-react";

import { useSession } from "@/components/providers/session-provider";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FormAlert } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { apiRequest } from "@/lib/api/client";

const TTL_OPTIONS = [1, 4, 8, 24, 48, 72, 168];

/** Organization-wide policy: Level 1 auto-run, two-factor requirement, approval expiry. */
export function ActionPolicyCard() {
  const { organization } = useSession();
  const canEdit = roleAtLeast(organization.role, "admin");
  const queryClient = useQueryClient();
  const queryKey = ["organizations", organization.id];
  const org = useQuery({
    queryKey,
    queryFn: ({ signal }) =>
      apiRequest(`/organizations/${organization.id}`, { schema: organizationSchema, signal }),
  });
  const update = useMutation({
    mutationFn: (body: {
      auto_execute_level_1?: boolean;
      approval_ttl_hours?: number;
      require_two_factor?: boolean;
    }) =>
      apiRequest(`/organizations/${organization.id}/settings`, {
        method: "PATCH",
        body,
        schema: organizationSchema,
      }),
    onSuccess: (updated) => queryClient.setQueryData(queryKey, updated),
  });

  const policy = org.data?.settings;
  return (
    <Card>
      <CardHeader className="flex-col items-start gap-0.5">
        <CardTitle>Agent action policy</CardTitle>
        <CardDescription>
          Level 0 (read) actions run automatically when an agent is allowed the tool. Level 2
          (external or sensitive) actions always wait for approval. You decide Level 1.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!policy ? (
          <Skeleton className="h-20" />
        ) : (
          <>
            <label className="flex items-start gap-3 rounded-md border border-border p-3">
              <input
                type="checkbox"
                className="mt-0.5 size-4 accent-[var(--accent)]"
                checked={policy.auto_execute_level_1}
                disabled={!canEdit || update.isPending}
                onChange={(e) => update.mutate({ auto_execute_level_1: e.target.checked })}
              />
              <span>
                <span className="block text-[13px] font-medium text-fg">
                  Let agents perform internal, reversible actions without approval
                </span>
                <span className="block text-xs text-fg-muted">
                  Level 1, e.g. saving drafts. When off, each one goes to the Approvals inbox.
                </span>
              </span>
            </label>
            <label className="flex items-start gap-3 rounded-md border border-border p-3">
              <input
                type="checkbox"
                className="mt-0.5 size-4 accent-[var(--accent)]"
                checked={policy.require_two_factor}
                disabled={!canEdit || update.isPending}
                onChange={(e) => update.mutate({ require_two_factor: e.target.checked })}
              />
              <span>
                <span className="block text-[13px] font-medium text-fg">
                  Require two-factor sign-in for every member
                </span>
                <span className="block text-xs text-fg-muted">
                  Members without it can&apos;t open this organization until they turn it on in
                  Preferences. You need it on yourself first.
                </span>
              </span>
            </label>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <label htmlFor="approval-ttl" className="text-[13px] text-fg">
                Approval requests expire after
              </label>
              <Select
                id="approval-ttl"
                className="w-40"
                value={String(policy.approval_ttl_hours)}
                disabled={!canEdit || update.isPending}
                onChange={(e) => update.mutate({ approval_ttl_hours: Number(e.target.value) })}
              >
                {TTL_OPTIONS.map((h) => (
                  <option key={h} value={h}>
                    {h < 24 ? `${h} hour${h > 1 ? "s" : ""}` : `${h / 24} day${h > 24 ? "s" : ""}`}
                  </option>
                ))}
              </Select>
            </div>
            {update.isPending ? (
              <p className="flex items-center gap-1.5 text-xs text-fg-muted">
                <Loader2 className="size-3.5 animate-spin" /> Saving…
              </p>
            ) : update.isSuccess ? (
              <p role="status" className="flex items-center gap-1.5 text-xs text-success">
                <Check className="size-3.5" /> Saved and recorded in the audit log.
              </p>
            ) : null}
            {update.isError ? <FormAlert>{update.error.message}</FormAlert> : null}
            {!canEdit ? (
              <p className="text-xs text-fg-muted">
                Only admins and owners can change this policy.
              </p>
            ) : null}
          </>
        )}
      </CardContent>
    </Card>
  );
}
