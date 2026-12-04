import { describe, expect, it } from "vitest";

import { executiveReportSchema, formatWinRate, reportInProgress, riskSchema } from "./executive";

describe("executive helpers", () => {
  it("formats the win rate without rounding up", () => {
    expect(formatWinRate(null)).toBe("—");
    expect(formatWinRate(2 / 3)).toBe("66.66%");
    expect(formatWinRate(1)).toBe("100.00%");
    expect(formatWinRate(0)).toBe("0.00%");
  });

  it("knows when a briefing can still change", () => {
    expect(reportInProgress("queued")).toBe(true);
    expect(reportInProgress("running")).toBe(true);
    expect(reportInProgress("succeeded")).toBe(false);
    expect(reportInProgress("unavailable")).toBe(false);
  });

  it("rejects external links and malformed hashes", () => {
    const risk = { severity: "warning", area: "finance", code: "x", title: "t", evidence: "e" };
    expect(riskSchema.safeParse({ ...risk, href: "/intelligence/finance" }).success).toBe(true);
    expect(riskSchema.safeParse({ ...risk, href: "https://evil.example" }).success).toBe(false);
    const report = {
      id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
      period_start: "2026-12-01",
      period_end: "2026-12-04",
      facts_hash: "not-a-hash",
      facts_intact: true,
      task_id: null,
      agent_name: null,
      status: "queued",
      narrative: null,
      error_message: null,
      unverified_numbers: [],
      requested_by: null,
      created_at: "2026-12-04T09:00:00Z",
    };
    expect(executiveReportSchema.safeParse(report).success).toBe(false);
    expect(executiveReportSchema.safeParse({ ...report, facts_hash: "a".repeat(64) }).success).toBe(
      true,
    );
  });
});
