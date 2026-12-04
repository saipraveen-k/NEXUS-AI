import { describe, expect, it } from "vitest";

import { contentSchema, formatClickThrough, parseCount } from "./marketing";

describe("marketing helpers", () => {
  it("formats click-through from basis points without float noise", () => {
    expect(formatClickThrough(370)).toBe("3.70%");
    expect(formatClickThrough(5)).toBe("0.05%");
    expect(formatClickThrough(10_000)).toBe("100.00%");
    expect(formatClickThrough(null)).toBe("—");
  });

  it("parses counts strictly", () => {
    expect(parseCount("12,500")).toBe(12_500);
    expect(parseCount(" 0 ")).toBe(0);
    expect(parseCount("")).toBeNull();
    for (const bad of ["-1", "1.5", "abc", "1e3", "9999999999999999"]) {
      expect(parseCount(bad)).toBeUndefined();
    }
  });

  it("requires a real content hash", () => {
    const base = {
      id: "6f1c7a2e-1b9d-4a9f-8a51-0d7f4b2c9e11",
      campaign: null,
      channel: "linkedin",
      title: "Post",
      body: "Hi",
      status: "approved",
      content_hash: "a".repeat(64),
      approved_by: null,
      approved_at: "2026-12-01T00:00:00Z",
      approval_outdated: false,
      review_note: null,
      scheduled_for: null,
      published_at: null,
      published_url: null,
      agent_name: null,
      created_by: null,
      created_at: "2026-12-01T00:00:00Z",
      updated_at: "2026-12-01T00:00:00Z",
    };
    expect(contentSchema.safeParse(base).success).toBe(true);
    expect(contentSchema.safeParse({ ...base, content_hash: "abc" }).success).toBe(false);
    expect(contentSchema.safeParse({ ...base, channel: "tiktok" }).success).toBe(false);
  });
});
