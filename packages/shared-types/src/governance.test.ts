import { describe, expect, it } from "vitest";

import {
  connectStartSchema,
  integrationSchema,
  scopeLabel,
  syncRunSchema,
  syncStatLines,
} from "./governance";

describe("integration connections", () => {
  it("only sends the browser to known provider hosts over https", () => {
    const ok = "https://accounts.google.com/o/oauth2/v2/auth?state=x";
    expect(connectStartSchema.safeParse({ authorize_url: ok }).success).toBe(true);
    expect(
      connectStartSchema.safeParse({ authorize_url: "https://slack.com/oauth/v2/authorize" })
        .success,
    ).toBe(true);
    for (const host of [
      "login.microsoftonline.com/common/oauth2/v2.0/authorize",
      "app.hubspot.com/oauth/authorize",
      "appcenter.intuit.com/connect/oauth2",
    ]) {
      expect(connectStartSchema.safeParse({ authorize_url: `https://${host}` }).success).toBe(true);
    }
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

  it("describes an import run with only the counters that happened", () => {
    const run = syncRunSchema.parse({
      id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
      provider: "quickbooks",
      status: "succeeded",
      params: { start: "2026-11-01", end: "2026-11-30" },
      stats: {
        imported: 3,
        already_imported: 0,
        skipped_refunds: 1,
        truncated: false,
        by_type: {},
      },
      error: null,
      started_by: "Ada",
      started_at: "2026-12-04T09:00:00Z",
      finished_at: "2026-12-04T09:00:02Z",
      duration_seconds: 2,
    });
    expect(syncStatLines(run.stats)).toEqual([
      { label: "Transactions added", value: 3 },
      { label: "Refunds and credits skipped", value: 1 },
    ]);
    expect(scopeLabel("crm.objects.deals.read")).toBe("Read HubSpot deals");
    expect(scopeLabel("Mail.Send")).toBe("Send Outlook mail (approval required)");
  });
});
