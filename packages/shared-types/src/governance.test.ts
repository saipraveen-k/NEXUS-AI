import { describe, expect, it } from "vitest";

import { connectStartSchema, integrationSchema, scopeLabel } from "./governance";

describe("integration connections", () => {
  it("only sends the browser to known provider hosts over https", () => {
    const ok = "https://accounts.google.com/o/oauth2/v2/auth?state=x";
    expect(connectStartSchema.safeParse({ authorize_url: ok }).success).toBe(true);
    expect(
      connectStartSchema.safeParse({ authorize_url: "https://slack.com/oauth/v2/authorize" })
        .success,
    ).toBe(true);
    expect(
      connectStartSchema.safeParse({ authorize_url: "https://evil.example/auth" }).success,
    ).toBe(false);
    expect(
      connectStartSchema.safeParse({ authorize_url: "http://accounts.google.com/x" }).success,
    ).toBe(false);
  });

  it("names scopes in plain words and accepts older payloads", () => {
    expect(scopeLabel("chat:write")).toBe("Post messages (approval required)");
    expect(scopeLabel("unknown:scope")).toBe("unknown:scope");
    const parsed = integrationSchema.parse({
      key: "webhooks",
      name: "Outbound webhooks",
      category: "Automation",
      description: "",
      status: "available",
      detail: "",
      connected_count: 0,
    });
    expect(parsed.oauth).toBe(false);
    expect(parsed.scopes).toEqual([]);
  });
});
