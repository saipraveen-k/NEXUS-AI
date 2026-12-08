import { describe, expect, it } from "vitest";

import { planUsageSchema, usageShare } from "./plans";

describe("plans", () => {
  it("clamps the share of a limit", () => {
    expect(usageShare(5, 10)).toBe(0.5);
    expect(usageShare(12, 10)).toBe(1);
    expect(usageShare(0, 0)).toBe(1);
  });

  it("parses the usage response", () => {
    const counts = { members: 1, agents: 2, workflows: 0, documents: 3, monthly_tokens: 150 };
    const parsed = planUsageSchema.parse({
      plan: "free",
      label: "Free",
      limits: counts,
      used: counts,
      period_start: "2026-12-01T00:00:00Z",
      period_end: "2027-01-01T00:00:00Z",
      billing_connected: false,
    });
    expect(parsed.used.monthly_tokens).toBe(150);
  });
});
