import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AcceptInvitation } from "@/components/onboarding/accept-invitation";
import { BrandMark } from "@/components/shell/brand";
import { getSession } from "@/lib/api/server";

export const metadata: Metadata = {
  title: "Join an organization",
  // The token is in the URL: never leak it to other sites through the Referer header.
  referrer: "no-referrer",
};

export default async function InvitePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const user = await getSession();
  if (!user) redirect(`/sign-in?next=${encodeURIComponent(`/invite/${token}`)}`);

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center bg-bg px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-8 flex items-center gap-3">
          <BrandMark className="size-8" />
          <div>
            <p className="text-xs text-fg-muted">Invitation</p>
            <h1 className="text-lg font-semibold tracking-tight text-fg">Join an organization</h1>
          </div>
        </div>
        <AcceptInvitation token={token} signedInEmail={user.email} />
      </div>
    </div>
  );
}
