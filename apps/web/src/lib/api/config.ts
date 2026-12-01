/** Server-side API address. Never import this from client components. */
export function apiBaseUrl(): string {
  return (process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
}
