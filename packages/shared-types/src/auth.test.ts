import { describe, expect, it } from "vitest";

import {
  changePasswordSchema,
  describeUserAgent,
  emailDeliveryNote,
  formatTotpSecret,
  loginResultSchema,
  mfaCodeFormSchema,
  resetPasswordSchema,
  roleAtLeast,
  signUpSchema,
  userMeSchema,
} from "./auth";

describe("signUpSchema", () => {
  it("enforces the API's password length policy", () => {
    const base = { full_name: "Ada", email: "ada@example.com" };
    expect(signUpSchema.safeParse({ ...base, password: "short" }).success).toBe(false);
    expect(signUpSchema.safeParse({ ...base, password: "            " }).success).toBe(false);
    expect(signUpSchema.safeParse({ ...base, password: "twelve chars" }).success).toBe(true);
  });
});

describe("roleAtLeast", () => {
  it("ranks owner > admin > member > viewer", () => {
    expect(roleAtLeast("owner", "admin")).toBe(true);
    expect(roleAtLeast("admin", "admin")).toBe(true);
    expect(roleAtLeast("member", "admin")).toBe(false);
    expect(roleAtLeast("viewer", "member")).toBe(false);
  });
});

describe("userMeSchema", () => {
  it("parses the /users/me payload", () => {
    const parsed = userMeSchema.parse({
      id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
      email: "ada@example.com",
      full_name: "Ada",
      created_at: "2026-12-02T09:00:00.123456Z",
      memberships: [
        {
          organization: {
            id: "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d",
            name: "Acme",
            slug: "acme",
          },
          role: "owner",
        },
      ],
    });
    expect(parsed.memberships[0]?.role).toBe("owner");
  });
});

describe("password forms", () => {
  it("require matching, policy-compliant passwords", () => {
    const ok = "a long passphrase";
    expect(resetPasswordSchema.safeParse({ password: ok, confirm: ok }).success).toBe(true);
    expect(resetPasswordSchema.safeParse({ password: ok, confirm: "other" }).success).toBe(false);
    expect(resetPasswordSchema.safeParse({ password: "short", confirm: "short" }).success).toBe(
      false,
    );
    expect(
      changePasswordSchema.safeParse({ current_password: "", password: ok, confirm: ok }).success,
    ).toBe(false);
  });

  it("is honest about email delivery", () => {
    expect(emailDeliveryNote("smtp")).toBeNull();
    expect(emailDeliveryNote("log")).toMatch(/API log/);
    expect(emailDeliveryNote("off")).toMatch(/no email can be sent/);
  });
});

describe("two-factor sign-in", () => {
  it("tells a finished sign-in from one that needs a code", () => {
    const needsCode = loginResultSchema.parse({
      mfa_required: true,
      challenge_token: "abc",
      expires_in_seconds: 300,
    });
    expect("mfa_required" in needsCode).toBe(true);
  });

  it("accepts authenticator and recovery codes only", () => {
    const ok = (code: string) => mfaCodeFormSchema.safeParse({ code }).success;
    expect(ok("123456")).toBe(true);
    expect(ok("123 456")).toBe(true);
    expect(ok("k7m2-x9qp-4rtw")).toBe(true);
    expect(ok("12345")).toBe(false);
    expect(ok("hello")).toBe(false);
  });

  it("groups the setup key for typing", () => {
    expect(formatTotpSecret("JBSWY3DPEHPK3PXP")).toBe("JBSW Y3DP EHPK 3PXP");
  });
});

describe("describeUserAgent", () => {
  it("names common browsers and systems", () => {
    expect(
      describeUserAgent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0",
      ),
    ).toBe("Edge on Windows");
    expect(
      describeUserAgent(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
      ),
    ).toBe("Safari on iOS");
    expect(describeUserAgent(null)).toBe("Unknown device");
    expect(describeUserAgent("curl/8.5")).toBe("curl/8.5");
  });
});
