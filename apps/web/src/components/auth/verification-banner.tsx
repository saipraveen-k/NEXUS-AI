"use client";

import { emailDeliveryNote, verificationSentSchema } from "@nexus/shared-types";
import { useMutation } from "@tanstack/react-query";
import { Loader2, MailWarning } from "lucide-react";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";

import { useAuthOptions } from "./use-auth-options";
import { apiRequest } from "@/lib/api/client";

/** Shown until the signed-in user has verified their email address. */
export function VerificationBanner() {
  const { user } = useSession();
  const options = useAuthOptions();
  const resend = useMutation({
    mutationFn: () =>
      apiRequest("/auth/verify-email/resend", { method: "POST", schema: verificationSentSchema }),
  });
  if (user.email_verified) return null;
  const note = options.data ? emailDeliveryNote(options.data.email_delivery) : null;
  const required = options.data?.email_verification_required;

  return (
    <div
      role="region"
      aria-label="Email verification"
      className="mb-6 flex flex-wrap items-center gap-3 rounded-lg border border-warning/40 bg-warning-subtle px-4 py-3 text-[13px]"
    >
      <MailWarning className="size-4 shrink-0 text-warning" aria-hidden />
      <p className="min-w-0 flex-1 text-fg">
        Verify <span className="font-medium">{user.email}</span>
        {required ? " to accept invitations." : " to secure your account."}
        {resend.data?.sent ? " A new link is on its way." : ""}
        {resend.data && !resend.data.sent && note ? ` ${note}` : ""}
        {resend.isError ? ` ${resend.error.message}` : ""}
      </p>
      <Button
        size="sm"
        variant="secondary"
        disabled={resend.isPending || resend.isSuccess}
        onClick={() => resend.mutate()}
      >
        {resend.isPending ? <Loader2 className="animate-spin" /> : null}
        {resend.isSuccess ? "Link requested" : "Resend link"}
      </Button>
    </div>
  );
}
