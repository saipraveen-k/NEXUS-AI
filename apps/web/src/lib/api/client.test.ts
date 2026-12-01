import { afterEach, beforeEach, describe, expect, it, type Mock, vi } from "vitest";
import { z } from "zod";

import { ApiError, apiRequest, fieldErrors, onSessionExpired } from "./client";

const okSchema = z.object({ ok: z.boolean() });

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const unauthorized = () =>
  json(401, { error: { code: "unauthorized", message: "expired", request_id: null } });

describe("apiRequest", () => {
  let expired: Mock<() => void>;

  beforeEach(() => {
    expired = vi.fn<() => void>();
    onSessionExpired(expired);
  });
  afterEach(() => vi.restoreAllMocks());

  it("refreshes once on 401 and retries the original request", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(unauthorized())
      .mockResolvedValueOnce(json(200, { user: {} })) // refresh
      .mockResolvedValueOnce(json(200, { ok: true })); // retry

    await expect(apiRequest("/users/me", { schema: okSchema })).resolves.toEqual({ ok: true });
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      "/api/v1/users/me",
      "/api/v1/auth/refresh",
      "/api/v1/users/me",
    ]);
    expect(expired).not.toHaveBeenCalled();
  });

  it("shares one refresh between concurrent 401s", async () => {
    let refreshCalls = 0;
    let firstCalls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        refreshCalls += 1;
        await new Promise((resolve) => setTimeout(resolve, 10));
        return json(200, {});
      }
      firstCalls += 1;
      return firstCalls <= 2 ? unauthorized() : json(200, { ok: true });
    });

    await Promise.all([
      apiRequest("/a", { schema: okSchema }),
      apiRequest("/b", { schema: okSchema }),
    ]);
    expect(refreshCalls).toBe(1);
  });

  it("signals session expiry when refresh fails", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(unauthorized())
      .mockResolvedValueOnce(unauthorized()); // refresh rejected

    await expect(apiRequest("/users/me", { schema: okSchema })).rejects.toBeInstanceOf(ApiError);
    expect(expired).toHaveBeenCalledOnce();
  });

  it("does not refresh for auth endpoints that opt out", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(unauthorized());
    await expect(
      apiRequest("/auth/login", {
        schema: okSchema,
        method: "POST",
        body: {},
        skipAuthRefresh: true,
      }),
    ).rejects.toMatchObject({ status: 401, message: "expired" });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("sends JSON bodies with a content type", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(json(200, { ok: true }));
    await apiRequest("/organizations", { schema: okSchema, method: "POST", body: { name: "A" } });
    const init = fetchMock.mock.calls[0]?.[1];
    expect(init?.method).toBe("POST");
    expect(init?.body).toBe('{"name":"A"}');
    expect((init?.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });
});

describe("fieldErrors", () => {
  it("maps 422 details to field names", () => {
    const error = new ApiError("invalid", 422, "validation_error", null, [
      { loc: ["body", "password"], msg: "Value error, Password must be at least 12 characters." },
      { loc: ["body", "email"], msg: "value is not a valid email address" },
    ]);
    expect(fieldErrors(error)).toEqual({
      password: "Password must be at least 12 characters.",
      email: "value is not a valid email address",
    });
  });

  it("ignores non-validation errors", () => {
    expect(fieldErrors(new ApiError("x", 409, "conflict", null))).toEqual({});
  });
});
