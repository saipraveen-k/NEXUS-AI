import { describe, expect, it } from "vitest";

import { safeRedirectPath } from "./safe-redirect";

describe("safeRedirectPath", () => {
  it.each([
    ["/settings/members", "/settings/members"],
    ["/audit-logs?cursor=abc#top", "/audit-logs?cursor=abc#top"],
  ])("keeps same-site path %s", (input, expected) => {
    expect(safeRedirectPath(input)).toBe(expected);
  });

  it.each([
    null,
    "",
    "https://evil.example/phish",
    "//evil.example",
    "/\\evil.example",
    "javascript:alert(1)",
    "settings",
    "/sign-in?next=/sign-in",
    "/sign-up",
  ])("rejects %s", (input) => {
    expect(safeRedirectPath(input)).toBe("/");
  });
});
