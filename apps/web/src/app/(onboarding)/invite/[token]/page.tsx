import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AcceptInvitation } from "@/components/onboarding/accept-invitation";
import { AuthFrame } from "@/components/auth/auth-frame";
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
    <AuthFrame width="md">
      <div>
        <div className="mb-8 flex items-center gap-3">
          <div>
            <p className="text-xs text-fg-muted">Invitation</p>
            <h1 className="text-lg font-semibold tracking-tight text-fg">Join an organization</h1>
          </div>
        </div>
        <AcceptInvitation token={token} signedInEmail={user.email} />
      </div>
    </AuthFrame>
  );
}
