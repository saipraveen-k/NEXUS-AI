import {
  ACTIVE_ORG_COOKIE,
  AUTH_COOKIES,
  type MembershipRole,
  type OrganizationSummary,
  type UserMe,
  userMeSchema,
} from "@nexus/shared-types";
import { cookies } from "next/headers";
import { cache } from "react";

import { apiBaseUrl } from "./config";

/**
 * The signed-in user, validated by the API on every server render.
 * Returns null when not signed in or the session is no longer valid.
 * Throws when the API is unreachable, so the error boundary explains it honestly.
 */
export const getSession = cache(async (): Promise<UserMe | null> => {
  const store = await cookies();
  const access = store.get(AUTH_COOKIES.access)?.value;
  if (!access) return null;

  const response = await fetch(`${apiBaseUrl()}/api/v1/users/me`, {
    headers: { Accept: "application/json", cookie: `${AUTH_COOKIES.access}=${access}` },
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
  if (response.status === 401) return null;
  if (!response.ok) {
    throw new Error(`Session lookup failed with status ${response.status}.`);
  }
  return userMeSchema.parse(await response.json());
});

export interface ActiveOrganization extends OrganizationSummary {
  role: MembershipRole;
}

/** The organization chosen via the preference cookie, if the user still belongs to it. */
export async function resolveActiveOrganization(user: UserMe): Promise<ActiveOrganization | null> {
  const preferred = (await cookies()).get(ACTIVE_ORG_COOKIE)?.value;
  const membership =
    user.memberships.find((m) => m.organization.id === preferred) ?? user.memberships[0];
  return membership ? { ...membership.organization, role: membership.role } : null;
}
