import { apiErrorResponseSchema } from "@nexus/shared-types";
import type { z } from "zod";

/**
 * Browser-side API client. Requests go to the same-origin `/api/v1` proxy
 * (see `app/api/v1/[...path]/route.ts`), so the API address and any secrets
 * stay on the server.
 */

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly requestId: string | null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface RequestOptions<T> {
  schema: z.ZodType<T>;
  /** HTTP statuses whose body is still a valid `schema` payload (e.g. 503 readiness). */
  acceptStatuses?: number[];
  signal?: AbortSignal;
  init?: RequestInit;
}

export async function apiRequest<T>(path: string, options: RequestOptions<T>): Promise<T> {
  const { schema, acceptStatuses = [], signal, init } = options;
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...init,
      signal: signal ?? null,
      headers: { Accept: "application/json", ...init?.headers },
      cache: "no-store",
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError("Could not reach the NEXUS AI API.", 0, "network_error", null);
  }

  const body: unknown = await response.json().catch(() => null);

  if (response.ok || acceptStatuses.includes(response.status)) {
    const parsed = schema.safeParse(body);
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

  const envelope = apiErrorResponseSchema.safeParse(body);
  if (envelope.success) {
    const { message, code, request_id } = envelope.data.error;
    throw new ApiError(message, response.status, code, request_id);
  }
  throw new ApiError(
    `Request failed with status ${response.status}.`,
    response.status,
    "http_error",
    response.headers.get("x-request-id"),
  );
}
