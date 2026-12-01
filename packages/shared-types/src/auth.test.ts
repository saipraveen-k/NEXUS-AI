import { describe, expect, it } from "vitest";

import { roleAtLeast, signUpSchema, userMeSchema } from "./auth";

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
