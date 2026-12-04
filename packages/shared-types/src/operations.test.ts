import { describe, expect, it } from "vitest";

import { findingSchema, formatBps, formatDuration } from "./operations";

describe("operations helpers", () => {
  it("formats measured durations", () => {
    expect(formatDuration(null)).toBe("—");
    expect(formatDuration(0)).toBe("0s");
    expect(formatDuration(89)).toBe("89s");
    expect(formatDuration(600)).toBe("10 min");
    expect(formatDuration(5_400)).toBe("1.5 h");
    expect(formatDuration(3 * 86_400)).toBe("3.0 days");
  });

  it("formats basis points exactly", () => {
    expect(formatBps(6_666)).toBe("66.66%");
    expect(formatBps(10_000)).toBe("100.00%");
    expect(formatBps(0)).toBe("0.00%");
    expect(formatBps(null)).toBe("—");
  });

  it("only accepts in-app links for findings", () => {
    const base = { severity: "warning", code: "x", title: "t", evidence: "e" };
    expect(findingSchema.safeParse({ ...base, href: "/tasks" }).success).toBe(true);
    expect(findingSchema.safeParse({ ...base, href: null }).success).toBe(true);
    expect(findingSchema.safeParse({ ...base, href: "https://evil.example" }).success).toBe(false);
  });
});
