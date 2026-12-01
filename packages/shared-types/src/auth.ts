import { z } from "zod";

/** Cookie and header contract. Mirrors apps/api/app/core/cookies.py and app/api/deps.py. */
export const AUTH_COOKIES = {
  access: "nexus_access",
  refresh: "nexus_refresh",
} as const;

/** Non-sensitive UI preference: which organization is active. Validated by the API on every call. */
export const ACTIVE_ORG_COOKIE = "nexus_org";
export const ORG_HEADER = "X-Organization-ID";

/** Mirrors apps/api/app/core/security.py. */
export const PASSWORD_MIN_LENGTH = 12;
export const PASSWORD_MAX_LENGTH = 128;

export const membershipRoleSchema = z.enum(["owner", "admin", "member", "viewer"]);
export type MembershipRole = z.infer<typeof membershipRoleSchema>;

const ROLE_RANK: Record<MembershipRole, number> = { owner: 4, admin: 3, member: 2, viewer: 1 };

export function roleAtLeast(role: MembershipRole, minimum: MembershipRole): boolean {
  return ROLE_RANK[role] >= ROLE_RANK[minimum];
}

export const organizationSummarySchema = z.object({
  id: z.uuid(),
  name: z.string(),
  slug: z.string(),
});
export type OrganizationSummary = z.infer<typeof organizationSummarySchema>;

export const userMeSchema = z.object({
  id: z.uuid(),
  email: z.string(),
  full_name: z.string(),
  created_at: z.iso.datetime({ offset: true }),
  memberships: z.array(
    z.object({ organization: organizationSummarySchema, role: membershipRoleSchema }),
  ),
});
export type UserMe = z.infer<typeof userMeSchema>;

export const authResponseSchema = z.object({ user: userMeSchema });
export type AuthResponse = z.infer<typeof authResponseSchema>;

/** Client-side form validation; the API re-validates everything. */
export const signInSchema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password.").max(PASSWORD_MAX_LENGTH),
});
export type SignInInput = z.infer<typeof signInSchema>;

export const signUpSchema = z.object({
  full_name: z.string().trim().min(1, "Enter your name.").max(200),
  email: z.email("Enter a valid email address."),
  password: z
    .string()
    .min(PASSWORD_MIN_LENGTH, `Use at least ${PASSWORD_MIN_LENGTH} characters.`)
    .max(PASSWORD_MAX_LENGTH, `Use at most ${PASSWORD_MAX_LENGTH} characters.`)
    .refine((value) => value.trim().length > 0, "Password cannot be blank."),
});
export type SignUpInput = z.infer<typeof signUpSchema>;
