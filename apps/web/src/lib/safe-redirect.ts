/**
 * Post-sign-in destination from an untrusted `next` parameter.
 * Only same-site relative paths are allowed, which prevents open redirects
 * such as `//evil.example`, `/\evil.example` or `https://evil.example`.
 */
export function safeRedirectPath(next: string | null | undefined, fallback = "/"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) {
    return fallback;
  }
  try {
    const url = new URL(next, "http://nexus.invalid");
    if (url.origin !== "http://nexus.invalid") return fallback;
    if (url.pathname.startsWith("/sign-in") || url.pathname.startsWith("/sign-up")) return fallback;
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return fallback;
  }
}
