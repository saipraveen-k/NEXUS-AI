"use client";

import { authSessionSchema, describeUserAgent, sessionsRevokedSchema } from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Laptop, Loader2 } from "lucide-react";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { apiRequest } from "@/lib/api/client";
import { formatDateTime, formatRelative } from "@/lib/format";

const QUERY_KEY = ["auth", "sessions"];

/** The caller's signed-in devices, with sign-out for any of the others. */
export function SignedInDevices() {
  const queryClient = useQueryClient();
  const sessions = useQuery({
    queryKey: QUERY_KEY,
    queryFn: ({ signal }) =>
      apiRequest("/auth/sessions", { schema: z.array(authSessionSchema), signal }),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: QUERY_KEY });
  const revoke = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/auth/sessions/${id}`, { method: "DELETE", schema: z.undefined() }),
    onSettled: refresh,
  });
  const revokeOthers = useMutation({
    mutationFn: () =>
      apiRequest("/auth/sessions/revoke-others", {
        method: "POST",
        schema: sessionsRevokedSchema,
      }),
    onSettled: refresh,
  });

  if (sessions.isPending) return <Skeleton className="h-24" />;
  if (sessions.isError) return <FormAlert>{sessions.error.message}</FormAlert>;
  const others = sessions.data.filter((s) => !s.current);
  const error = revoke.error ?? revokeOthers.error;

  return (
    <div className="space-y-3">
      {error ? <FormAlert>{error.message}</FormAlert> : null}
      <ul className="divide-y divide-border rounded-md border border-border">
        {sessions.data.map((session) => (
          <li key={session.id} className="flex flex-wrap items-center gap-3 px-3 py-2.5">
            <Laptop className="size-4 shrink-0 text-fg-muted" aria-hidden />
            <div className="min-w-0 flex-1 text-[13px]">
              <p className="flex items-center gap-2 text-fg">
                {describeUserAgent(session.user_agent)}
                {session.current ? <Badge tone="success">This device</Badge> : null}
              </p>
              <p className="text-xs text-fg-muted">
                {session.ip_address ?? "Unknown address"} · signed in{" "}
                <time dateTime={session.created_at} title={formatDateTime(session.created_at)}>
                  {formatRelative(session.created_at)}
                </time>
                {session.last_used_at ? (
                  <>
                    {" "}
                    · last active{" "}
                    <time dateTime={session.last_used_at}>
                      {formatRelative(session.last_used_at)}
                    </time>
                  </>
                ) : null}
              </p>
            </div>
            {session.current ? null : (
              <Button
                size="sm"
                variant="ghost"
                disabled={revoke.isPending && revoke.variables === session.id}
                onClick={() => revoke.mutate(session.id)}
                aria-label={`Sign out ${describeUserAgent(session.user_agent)}`}
              >
                Sign out
              </Button>
            )}
          </li>
        ))}
      </ul>
      {others.length > 1 ? (
        <Button
          variant="secondary"
          size="sm"
          disabled={revokeOthers.isPending}
          onClick={() => revokeOthers.mutate()}
        >
          {revokeOthers.isPending ? <Loader2 className="animate-spin" /> : null}
          Sign out all other devices
        </Button>
      ) : null}
    </div>
  );
}
