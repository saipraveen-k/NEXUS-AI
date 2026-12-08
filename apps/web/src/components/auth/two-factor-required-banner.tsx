"use client";

import { ShieldAlert } from "lucide-react";
import Link from "next/link";

import { useSession } from "@/components/providers/session-provider";

/**
 * Shown when the active organization requires two-factor sign-in and the user hasn't turned it
 * on. The API refuses the organization's data (403 `two_factor_required`); this explains why.
 */
export function TwoFactorRequiredBanner() {
  const { user, organization } = useSession();
  if (!organization.require_two_factor || user.mfa_enabled) return null;
  return (
    <div
      role="region"
      aria-label="Two-factor sign-in required"
      className="mb-6 flex flex-wrap items-center gap-3 rounded-lg border border-warning/40 bg-warning-subtle px-4 py-3 text-[13px]"
    >
      <ShieldAlert className="size-4 shrink-0 text-warning" aria-hidden />
      <p className="min-w-0 flex-1 text-fg">
        <span className="font-medium">{organization.name}</span> requires two-factor sign-in. Its
        data stays closed to you until you turn it on.
      </p>
      <Link href="/preferences" className="font-medium text-accent hover:underline">
        Turn on two-factor sign-in
      </Link>
    </div>
  );
}
