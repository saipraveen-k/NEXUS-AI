import { AUTH_COOKIES } from "@nexus/shared-types";
import { type NextRequest, NextResponse } from "next/server";

import { apiBaseUrl } from "@/lib/api/config";

/**
 * Runs before page requests (not API or static assets).
 *
 * 1. Optimistic gate: with no session cookies at all, protected pages redirect to
 *    sign-in. The authoritative check is the API call in the (app) layout.
 * 2. Silent refresh: the access cookie lives 15 minutes. If it is gone but a refresh
 *    cookie exists, rotate it here so server components render with a valid session.
 */

const PUBLIC_PATHS = [
  "/sign-in",
  "/sign-up",
  "/forgot-password",
  "/reset-password",
  "/verify-email",
];

function isPublic(pathname: string): boolean {
  return PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

export async function proxy(request: NextRequest) {
  const access = request.cookies.get(AUTH_COOKIES.access)?.value;
  const refresh = request.cookies.get(AUTH_COOKIES.refresh)?.value;
  const { pathname, search } = request.nextUrl;

  if (!access && refresh) {
    const refreshed = await refreshSession(request, refresh);
    if (refreshed) return refreshed;
  }

  if (!access && !refresh && !isPublic(pathname)) {
    const signIn = new URL("/sign-in", request.url);
    if (pathname !== "/") signIn.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(signIn);
  }
  return NextResponse.next();
}

async function refreshSession(request: NextRequest, refresh: string): Promise<NextResponse | null> {
  let upstream: Response;
  try {
    upstream = await fetch(`${apiBaseUrl()}/api/v1/auth/refresh`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        cookie: `${AUTH_COOKIES.refresh}=${refresh}`,
        // The API's CSRF check requires a trusted Origin on cookie-authenticated writes.
        origin: request.nextUrl.origin,
        "user-agent": request.headers.get("user-agent") ?? "nexus-web",
      },
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    return null; // API unreachable: let the page render and report it.
  }

  if (upstream.status === 401) {
    // Dead session: drop stale cookies and send the user to sign in.
    const target = isPublic(request.nextUrl.pathname)
      ? NextResponse.next()
      : NextResponse.redirect(new URL("/sign-in", request.url));
    target.cookies.delete(AUTH_COOKIES.access);
    target.cookies.delete(AUTH_COOKIES.refresh);
    return target;
  }
  if (!upstream.ok) return null;

  // Make the new cookies visible to this render *and* persist them in the browser.
  const setCookies = upstream.headers.getSetCookie();
  const requestHeaders = new Headers(request.headers);
  const jar = new Map(request.cookies.getAll().map((c) => [c.name, c.value]));
  for (const raw of setCookies) {
    const [pair] = raw.split(";");
    const index = pair?.indexOf("=") ?? -1;
    if (pair && index > 0) jar.set(pair.slice(0, index).trim(), pair.slice(index + 1).trim());
  }
  requestHeaders.set("cookie", [...jar].map(([name, value]) => `${name}=${value}`).join("; "));
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  for (const raw of setCookies) response.headers.append("set-cookie", raw);
  return response;
}

export const config = {
  // Pages only: skip the API proxy, Next internals and files with an extension.
  matcher: ["/((?!api/|_next/|.*\\..*).*)"],
};
