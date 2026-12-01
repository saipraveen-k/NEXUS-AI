import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { PlatformStatus } from "./platform-status";

function renderWithClient(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

function mockFetch(status: number, body: unknown) {
  return vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify(body), {
      status,
      headers: { "content-type": "application/json" },
    }),
  );
}

describe("PlatformStatus", () => {
  it("shows Operational with versions when every component is healthy", async () => {
    const fetchSpy = mockFetch(200, {
      status: "ready",
      checked_at: "2026-12-01T10:00:00Z",
      components: [
        { name: "postgres", status: "ok", latency_ms: 3.2, detail: null, version: "17.6" },
        { name: "pgvector", status: "ok", latency_ms: null, detail: null, version: "0.8.1" },
        { name: "redis", status: "ok", latency_ms: 1, detail: null, version: "8.2.1" },
      ],
    });

    renderWithClient(<PlatformStatus />);

    expect(await screen.findByText("Operational")).toBeInTheDocument();
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument();
    expect(screen.getByText("v0.8.1")).toBeInTheDocument();
    expect(fetchSpy).toHaveBeenCalledWith("/api/v1/health/ready", expect.anything());
  });

  it("treats a 503 readiness payload as Degraded and shows the failing detail", async () => {
    mockFetch(503, {
      status: "not_ready",
      checked_at: "2026-12-01T10:00:00Z",
      components: [
        { name: "postgres", status: "ok", latency_ms: 3, detail: null, version: "17.6" },
        {
          name: "pgvector",
          status: "error",
          latency_ms: null,
          detail: "Extension not installed.",
          version: null,
        },
        { name: "redis", status: "ok", latency_ms: 1, detail: null, version: "8.2.1" },
      ],
    });

    renderWithClient(<PlatformStatus />);

    expect(await screen.findByText("Degraded")).toBeInTheDocument();
    expect(screen.getByText("Extension not installed.")).toBeInTheDocument();
  });

  it("shows Unreachable when the proxy cannot reach the API", async () => {
    mockFetch(502, {
      error: {
        code: "upstream_unavailable",
        message: "The NEXUS AI API is unreachable.",
        request_id: null,
        details: null,
      },
    });

    renderWithClient(<PlatformStatus />);

    expect(await screen.findByText("Unreachable")).toBeInTheDocument();
    expect(screen.getByText("API unreachable")).toBeInTheDocument();
  });

  it("rejects malformed payloads instead of rendering them", async () => {
    mockFetch(200, { status: "ready", components: "nope" });

    renderWithClient(<PlatformStatus />);

    expect(await screen.findByText("Unreachable")).toBeInTheDocument();
    expect(screen.getByText(/unexpected response/i)).toBeInTheDocument();
  });
});
