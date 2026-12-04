import { apiErrorResponseSchema } from "@nexus/shared-types";
import type { z } from "zod";

/**
 * Browser-side API client. Requests go to the same-origin `/api/v1` proxy
 * (see `app/api/v1/[...path]/route.ts`); auth travels in httpOnly cookies that
 * scripts cannot read.
 *
 * On a 401 the client refreshes the session once (single-flight across
 * concurrent requests) and retries. If refresh fails, `onSessionExpired` runs.
 */

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly requestId: string | null,
    readonly details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface RequestOptions<T> {
  schema: z.ZodType<T>;
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  /** Send bytes as-is (file uploads) instead of a JSON body. */
  rawBody?: { data: Blob | ArrayBuffer; contentType: string };
  headers?: Record<string, string>;
  /** HTTP statuses whose body is still a valid `schema` payload (e.g. 503 readiness). */
  acceptStatuses?: number[];
  signal?: AbortSignal;
  /** Skip the refresh-and-retry flow (used by the auth endpoints themselves). */
  skipAuthRefresh?: boolean;
}

let refreshInFlight: Promise<boolean> | null = null;
let sessionExpiredHandler: () => void = () => {
  if (typeof window !== "undefined") {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    // Deliberately a full page load: it discards every bit of client state (query
    // caches included) belonging to the expired session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/sign-in?next=${next}`);
  }
};

export function onSessionExpired(handler: () => void): void {
  sessionExpiredHandler = handler;
}

/** Refresh the session cookies. Concurrent callers share one request. */
export function refreshSession(): Promise<boolean> {
  refreshInFlight ??= fetch("/api/v1/auth/refresh", {
    method: "POST",
    headers: { Accept: "application/json" },
    cache: "no-store",
  })
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

async function send(path: string, options: RequestOptions<unknown>): Promise<Response> {
  const { method = "GET", body, rawBody, headers, signal } = options;
  try {
    return await fetch(`/api/v1${path}`, {
      method,
      signal: signal ?? null,
      cache: "no-store",
      headers: {
        Accept: "application/json",
        ...(rawBody
          ? { "Content-Type": rawBody.contentType }
          : body !== undefined
            ? { "Content-Type": "application/json" }
            : {}),
        ...headers,
      },
      body: rawBody ? rawBody.data : body !== undefined ? JSON.stringify(body) : null,
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError("Could not reach the NEXUS AI API.", 0, "network_error", null);
  }
}

export async function apiRequest<T>(path: string, options: RequestOptions<T>): Promise<T> {
  const { schema, acceptStatuses = [], skipAuthRefresh = false } = options;

  let response = await send(path, options);
  if (response.status === 401 && !skipAuthRefresh) {
    if (await refreshSession()) {
      response = await send(path, options);
    }
    if (response.status === 401) sessionExpiredHandler();
  }

  if (response.status === 204) return schema.parse(undefined);

  const payload: unknown = await response.json().catch(() => null);

  if (response.ok || acceptStatuses.includes(response.status)) {
    const parsed = schema.safeParse(payload);
    if (!parsed.success) {
      throw new ApiError(
        "The API returned an unexpected response.",
        response.status,
        "invalid_response",
        response.headers.get("x-request-id"),
      );
    }
    return parsed.data;
  }

  const envelope = apiErrorResponseSchema.safeParse(payload);
  if (envelope.success) {
    const { message, code, request_id, details } = envelope.data.error;
    throw new ApiError(message, response.status, code, request_id, details ?? null);
  }
  throw new ApiError(
    `Request failed with status ${response.status}.`,
    response.status,
    "http_error",
    response.headers.get("x-request-id"),
  );
}

/** Field-level messages from a 422 validation error, keyed by field name. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || error.code !== "validation_error") return {};
  const result: Record<string, string> = {};
  if (Array.isArray(error.details)) {
    for (const item of error.details as Array<{ loc?: unknown[]; msg?: string }>) {
      const field = item.loc?.[item.loc.length - 1];
      if (typeof field === "string" && item.msg && !result[field]) {
        result[field] = item.msg.replace(/^Value error, /, "");
      }
    }
  }
  return result;
}
