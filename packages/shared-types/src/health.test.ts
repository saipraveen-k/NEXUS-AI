import { describe, expect, it } from "vitest";

import { apiErrorResponseSchema } from "./errors";
import { readinessResponseSchema } from "./health";

describe("readinessResponseSchema", () => {
  it("accepts the payload shape produced by the API", () => {
    const parsed = readinessResponseSchema.parse({
      status: "not_ready",
      checked_at: "2026-12-01T10:00:00.123456Z",
      components: [
        { name: "postgres", status: "ok", latency_ms: 2.1, detail: null, version: "17.6" },
        { name: "redis", status: "error", latency_ms: null, detail: "Unavailable", version: null },
      ],
    });
    expect(parsed.components).toHaveLength(2);
  });

  it("rejects unknown component statuses", () => {
    const result = readinessResponseSchema.safeParse({
      status: "ready",
      checked_at: "2026-12-01T10:00:00Z",
      components: [
        { name: "x", status: "degraded", latency_ms: null, detail: null, version: null },
      ],
    });
    expect(result.success).toBe(false);
  });
});

describe("apiErrorResponseSchema", () => {
  it("parses the error envelope", () => {
    const parsed = apiErrorResponseSchema.parse({
      error: { code: "not_found", message: "Not Found", request_id: "abc", details: null },
    });
    expect(parsed.error.code).toBe("not_found");
  });
});
