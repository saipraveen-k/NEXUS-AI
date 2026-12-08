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
  require_two_factor: z.boolean().default(false),
});
export type OrganizationSummary = z.infer<typeof organizationSummarySchema>;

export const userMeSchema = z.object({
  id: z.uuid(),
  email: z.string(),
  full_name: z.string(),
  email_verified: z.boolean().default(false),
  mfa_enabled: z.boolean().default(false),
  created_at: z.iso.datetime({ offset: true }),
  memberships: z.array(
    z.object({ organization: organizationSummarySchema, role: membershipRoleSchema }),
  ),
});
export type UserMe = z.infer<typeof userMeSchema>;

export const authResponseSchema = z.object({ user: userMeSchema });
export type AuthResponse = z.infer<typeof authResponseSchema>;

/** POST /auth/login when two-factor sign-in is on: no session yet, a code is needed. */
export const mfaRequiredSchema = z.object({
  mfa_required: z.literal(true),
  challenge_token: z.string(),
  expires_in_seconds: z.number().int(),
});
export type MfaRequired = z.infer<typeof mfaRequiredSchema>;
export const loginResultSchema = z.union([authResponseSchema, mfaRequiredSchema]);
export type LoginResult = z.infer<typeof loginResultSchema>;

/** A 6-digit authenticator code or a recovery code like k7m2-x9qp-4rtw. */
export const secondFactorCodeSchema = z
  .string()
  .trim()
  .refine((v) => {
    const compact = v.replace(/[\s-]/g, "");
    return /^\d{6}$/.test(compact) || /^[a-z0-9]{12}$/i.test(compact);
  }, "Enter the 6-digit code from your app or a recovery code.");

export const mfaCodeFormSchema = z.object({ code: secondFactorCodeSchema });
export type MfaCodeForm = z.infer<typeof mfaCodeFormSchema>;
export const mfaManageFormSchema = z.object({
  password: z.string().min(1, "Enter your password.").max(PASSWORD_MAX_LENGTH),
  code: secondFactorCodeSchema,
});
export type MfaManageForm = z.infer<typeof mfaManageFormSchema>;
export const mfaSetupSchema = z.object({ secret: z.string(), otpauth_uri: z.string() });
export type MfaSetup = z.infer<typeof mfaSetupSchema>;
export const recoveryCodesSchema = z.object({ recovery_codes: z.array(z.string()) });

/** "JBSW Y3DP ..." groups of four, easier to type into an authenticator app. */
export function formatTotpSecret(secret: string): string {
  return secret.match(/.{1,4}/g)?.join(" ") ?? secret;
}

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

const newPassword = z
  .string()
  .min(PASSWORD_MIN_LENGTH, `Use at least ${PASSWORD_MIN_LENGTH} characters.`)
  .max(PASSWORD_MAX_LENGTH, `Use at most ${PASSWORD_MAX_LENGTH} characters.`)
  .refine((value) => value.trim().length > 0, "Password cannot be blank.");

export const forgotPasswordSchema = z.object({ email: z.email("Enter a valid email address.") });
export type ForgotPasswordInput = z.infer<typeof forgotPasswordSchema>;

export const resetPasswordSchema = z
  .object({ password: newPassword, confirm: z.string() })
  .refine((v) => v.password === v.confirm, {
    message: "The passwords don't match.",
    path: ["confirm"],
  });
export type ResetPasswordInput = z.infer<typeof resetPasswordSchema>;

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Enter your current password.").max(PASSWORD_MAX_LENGTH),
    password: newPassword,
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, {
    message: "The passwords don't match.",
    path: ["confirm"],
  });
export type ChangePasswordInput = z.infer<typeof changePasswordSchema>;

/** GET /auth/options. email_delivery "log" = development: emails go to the API log only. */
export const authOptionsSchema = z.object({
  registration_open: z.boolean(),
  email_delivery: z.enum(["smtp", "log", "off"]),
  email_verification_required: z.boolean(),
});
export type AuthOptions = z.infer<typeof authOptionsSchema>;

export const verificationSentSchema = z.object({ sent: z.boolean() });
export const changePasswordResultSchema = z.object({ other_sessions_signed_out: z.number() });

/** What to tell a user about an email we tried to send, given the server's delivery mode. */
export function emailDeliveryNote(mode: AuthOptions["email_delivery"]): string | null {
  if (mode === "log") {
    return "Email isn't configured on this development server: the link is in the API log, not your inbox.";
  }
  if (mode === "off") {
    return "Email delivery isn't configured on this server, so no email can be sent. Ask your administrator.";
  }
  return null;
}

/** A signed-in device of the caller's (mirrors SessionOut). */
export const authSessionSchema = z.object({
  id: z.uuid(),
  created_at: z.iso.datetime({ offset: true }),
  last_used_at: z.iso.datetime({ offset: true }).nullable(),
  expires_at: z.iso.datetime({ offset: true }),
  ip_address: z.string().nullable(),
  user_agent: z.string().nullable(),
  current: z.boolean(),
});
export type AuthSession = z.infer<typeof authSessionSchema>;

export const sessionsRevokedSchema = z.object({ sessions_signed_out: z.number().int() });

/** A short, human name for a browser from its user-agent string (best effort). */
export function describeUserAgent(userAgent: string | null): string {
  if (!userAgent) return "Unknown device";
  const browser = /Edg\//.test(userAgent)
    ? "Edge"
    : /OPR\//.test(userAgent)
      ? "Opera"
      : /Firefox\//.test(userAgent)
        ? "Firefox"
        : /Chrome\//.test(userAgent)
          ? "Chrome"
          : /Safari\//.test(userAgent)
            ? "Safari"
            : null;
  const os = /Windows/.test(userAgent)
    ? "Windows"
    : /iPhone|iPad/.test(userAgent)
      ? "iOS"
      : /Android/.test(userAgent)
        ? "Android"
        : /Mac OS X|Macintosh/.test(userAgent)
          ? "macOS"
          : /Linux/.test(userAgent)
            ? "Linux"
            : null;
  if (browser && os) return `${browser} on ${os}`;
  return browser ?? os ?? userAgent.slice(0, 60);
}
