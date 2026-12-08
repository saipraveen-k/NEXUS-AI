"use client";

import { ACTIVE_ORG_COOKIE, type MembershipRole, type UserMe } from "@nexus/shared-types";
import { createContext, type ReactNode, use } from "react";

export interface ActiveOrganization {
  id: string;
  name: string;
  slug: string;
  role: MembershipRole;
  /** The organization requires members to use two-factor sign-in. */
  require_two_factor?: boolean;
}

interface SessionValue {
  user: UserMe;
  organization: ActiveOrganization;
}

const SessionContext = createContext<SessionValue | null>(null);

/** Session resolved on the server by the (app) layout, which guarantees both values exist. */
export function SessionProvider({ value, children }: { value: SessionValue; children: ReactNode }) {
  return <SessionContext value={value}>{children}</SessionContext>;
}

export function useSession(): SessionValue {
  const value = use(SessionContext);
  if (!value) throw new Error("useSession must be used inside <SessionProvider>.");
  return value;
}

const ONE_YEAR_SECONDS = 60 * 60 * 24 * 365;

/** Remember the active organization (a UI preference; the API verifies membership per request). */
export function setActiveOrganizationCookie(organizationId: string): void {
  const secure = window.location.protocol === "https:" ? "; secure" : "";
  document.cookie = `${ACTIVE_ORG_COOKIE}=${encodeURIComponent(organizationId)}; path=/; max-age=${ONE_YEAR_SECONDS}; samesite=lax${secure}`;
}
