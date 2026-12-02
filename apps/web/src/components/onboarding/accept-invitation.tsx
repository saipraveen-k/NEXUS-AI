"use client";

import { invitationAcceptedSchema, invitationPreviewSchema } from "@nexus/shared-types";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Loader2, MailWarning, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { RoleBadge } from "@/components/modules/role-badge";
import { setActiveOrganizationCookie } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { apiRequest } from "@/lib/api/client";
import { formatDate } from "@/lib/format";

export function AcceptInvitation({
  token,
  signedInEmail,
}: {
  token: string;
  signedInEmail: string;
}) {
  const router = useRouter();
  const preview = useQuery({
    queryKey: ["invitation-preview", token],
    queryFn: ({ signal }) =>
      apiRequest("/invitations/preview", {
        method: "POST",
        body: { token },
        schema: invitationPreviewSchema,
        signal,
      }),
    retry: false,
  });
  const accept = useMutation({
    mutationFn: () =>
      apiRequest("/invitations/accept", {
        method: "POST",
        body: { token },
        schema: invitationAcceptedSchema,
      }),
    onSuccess: ({ organization_id }) => {
      setActiveOrganizationCookie(organization_id);
      router.replace("/");
      router.refresh();
    },
  });

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      {preview.isPending ? (
        <div className="space-y-3" aria-label="Loading invitation">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-9" />
        </div>
      ) : preview.isError ? (
        <div className="space-y-4">
          <FormAlert>{preview.error.message}</FormAlert>
          <p className="text-[13px] text-fg-secondary">
            Ask the person who invited you to send a new link.
          </p>
          <Button asChild variant="secondary">
            <Link href="/">Go to NEXUS AI</Link>
          </Button>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="flex gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
              <Users className="size-4" strokeWidth={1.75} aria-hidden />
            </span>
            <div className="space-y-1">
              <p className="text-[15px] font-medium text-fg">{preview.data.organization_name}</p>
              <p className="flex items-center gap-2 text-[13px] text-fg-secondary">
                You&apos;re invited to join as <RoleBadge role={preview.data.role} />
              </p>
              <p className="text-xs text-fg-muted">
                For {preview.data.email} · expires {formatDate(preview.data.expires_at)}
              </p>
            </div>
          </div>

          {preview.data.email_matches ? (
            <>
              {accept.isError ? <FormAlert>{accept.error.message}</FormAlert> : null}
              <Button
                variant="primary"
                className="w-full"
                disabled={accept.isPending}
                onClick={() => accept.mutate()}
              >
                {accept.isPending ? <Loader2 className="animate-spin" /> : null}
                Accept and join
              </Button>
            </>
          ) : (
            <div className="space-y-3">
              <div className="flex gap-2 rounded-md border border-warning/40 bg-warning-subtle p-3 text-[13px] text-fg">
                <MailWarning className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden />
                <p>
                  This invitation is for <strong>{preview.data.email}</strong>, but you&apos;re
                  signed in as <strong>{signedInEmail}</strong>. Sign in with the invited address to
                  accept it.
                </p>
              </div>
              <Button asChild variant="secondary" className="w-full">
                <Link href="/">Back to my workspace</Link>
              </Button>
            </div>
          )}
          <p className="flex items-center gap-1.5 text-xs text-fg-muted">
            <ShieldCheck className="size-3.5" aria-hidden />
            Links are single use and only work for the invited email address.
          </p>
        </div>
      )}
    </div>
  );
}
