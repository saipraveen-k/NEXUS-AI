import { ACTIVE_ORG_COOKIE, AUTH_COOKIES, ORG_HEADER } from "@nexus/shared-types";
import type { NextRequest } from "next/server";

import { apiBaseUrl } from "@/lib/api/config";

/**
 * Same-origin proxy: /api/v1/* → ${API_INTERNAL_URL}/api/v1/*
 *
 * - The API address is read at request time on the server, never shipped to the browser.
 * - Only allowlisted headers cross in each direction; only NEXUS auth cookies are forwarded.
 * - The active organization (a UI preference cookie) becomes the X-Organization-ID header
 *   unless the caller set one. The API re-validates membership on every request.
 * - Upstream failures are reported in the API's standard error envelope.
 */

export const dynamic = "force-dynamic";

const UPSTREAM_TIMEOUT_MS = 15_000;
const FORWARD_REQUEST_HEADERS = [
  "accept",
  "authorization",
  "content-type",
  "origin",
  "user-agent",
  "x-request-id",
  "x-forwarded-for",
  ORG_HEADER.toLowerCase(),
];
const FORWARD_RESPONSE_HEADERS = [
  "content-type",
  "cache-control",
  "x-request-id",
  "retry-after",
  "content-disposition",
  "x-export-truncated",
];
const FORWARDED_COOKIES = new Set<string>([AUTH_COOKIES.access, AUTH_COOKIES.refresh]);
const SAFE_SEGMENT = /^[A-Za-z0-9._~-]+$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function errorResponse(status: number, code: string, message: string): Response {
  return Response.json({ error: { code, message, request_id: null, details: null } }, { status });
}

function forwardedCookieHeader(request: NextRequest): string | null {
  const pairs = request.cookies
    .getAll()
    .filter((cookie) => FORWARDED_COOKIES.has(cookie.name))
    .map((cookie) => `${cookie.name}=${cookie.value}`);
  return pairs.length > 0 ? pairs.join("; ") : null;
}

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<Response> {
  const { path } = await context.params;
  // Reject traversal or encoded separators before building the upstream URL.
  if (path.some((segment) => segment === ".." || segment === "." || !SAFE_SEGMENT.test(segment))) {
    return errorResponse(400, "bad_request", "Invalid API path.");
  }

  const upstream = new URL(`${apiBaseUrl()}/api/v1/${path.join("/")}`);
  upstream.search = request.nextUrl.search;

  const headers = new Headers();
  for (const name of FORWARD_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const cookie = forwardedCookieHeader(request);
  if (cookie) headers.set("cookie", cookie);
  const activeOrg = request.cookies.get(ACTIVE_ORG_COOKIE)?.value;
  if (!headers.has(ORG_HEADER) && activeOrg && UUID.test(activeOrg)) {
    headers.set(ORG_HEADER, activeOrg);
  }

  const hasBody = !["GET", "HEAD"].includes(request.method);
  try {
    const response = await fetch(upstream, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : null,
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });

    const responseHeaders = new Headers();
    for (const name of FORWARD_RESPONSE_HEADERS) {
      const value = response.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    for (const setCookie of response.headers.getSetCookie()) {
      responseHeaders.append("set-cookie", setCookie);
    }
    return new Response(response.body, { status: response.status, headers: responseHeaders });
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === "TimeoutError";
    console.error("[api-proxy] upstream request failed", {
      path: upstream.pathname,
      reason: timedOut ? "timeout" : error instanceof Error ? error.name : "unknown",
    });
    return timedOut
      ? errorResponse(504, "upstream_timeout", "The NEXUS AI API did not respond in time.")
      : errorResponse(502, "upstream_unavailable", "The NEXUS AI API is unreachable.");
  }
}

export {
  proxy as DELETE,
  proxy as GET,
  proxy as HEAD,
  proxy as PATCH,
  proxy as POST,
  proxy as PUT,
};
