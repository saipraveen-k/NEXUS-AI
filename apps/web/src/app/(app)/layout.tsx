import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { SessionProvider } from "@/components/providers/session-provider";
import { AppShell } from "@/components/shell/app-shell";
import { SIDEBAR_COOKIE } from "@/components/shell/sidebar-cookie";
import { getSession, resolveActiveOrganization } from "@/lib/api/server";

/**
 * Authoritative gate for the product: the API validates the session on every render.
 * No session → sign-in; signed in without an organization → onboarding.
 */
export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await getSession();
  if (!user) redirect("/sign-in");
  const organization = await resolveActiveOrganization(user);
  if (!organization) redirect("/onboarding");

  const initialCollapsed = (await cookies()).get(SIDEBAR_COOKIE)?.value === "collapsed";
  return (
    <SessionProvider value={{ user, organization }}>
      <AppShell initialCollapsed={initialCollapsed}>{children}</AppShell>
    </SessionProvider>
  );
}
