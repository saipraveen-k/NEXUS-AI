import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SessionProvider } from "@/components/providers/session-provider";

import { ImportRuns } from "./import-runs";

const ORG_ID = "0b6f5e1c-2a3d-4c5e-8f9a-1b2c3d4e5f60";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Admin",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

function renderRuns(canImport = true) {
  return render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <SessionProvider
        value={{
          user: USER,
          organization: { id: ORG_ID, name: "Acme", slug: "acme", role: "admin" },
        }}
      >
        <ImportRuns provider="hubspot" name="HubSpot" canImport={canImport} />
      </SessionProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("Import schedule", () => {
  it("schedules a daily import that runs as the admin", async () => {
    let body: unknown = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/schedule") && init?.method === "PUT") {
        body = JSON.parse(String(init.body));
        return Response.json({
          provider: "hubspot",
          enabled: true,
          interval_hours: 168,
          lookback_days: 7,
          next_run_at: new Date(Date.now() + 7 * 86_400_000).toISOString(),
          last_run_at: null,
          last_error: null,
          run_as: "Ada Admin",
        });
      }
      if (url.endsWith("/schedule")) return Response.json(null);
      return Response.json([]);
    });
    const user = userEvent.setup();
    renderRuns();

    expect(await screen.findByText(/Not scheduled/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("How often"), "168");
    await user.click(screen.getByRole("button", { name: "Schedule" }));

    expect(await screen.findByRole("button", { name: "Update schedule" })).toBeInTheDocument();
    expect(screen.getByText(/runs as Ada Admin/)).toBeInTheDocument();
    expect(body).toEqual({ enabled: true, interval_hours: 168, lookback_days: 7 });
  });

  it("shows why a schedule stopped, without controls for members", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
      String(input).endsWith("/schedule")
        ? Response.json({
            provider: "hubspot",
            enabled: false,
            interval_hours: 24,
            lookback_days: 7,
            next_run_at: "2026-12-05T09:00:00Z",
            last_run_at: "2026-12-04T09:00:00Z",
            last_error: "The admin who set this schedule is no longer an admin here.",
            run_as: "Ada Admin",
          })
        : Response.json([]),
    );
    renderRuns(false);

    expect(await screen.findByText("Scheduled import is off.")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("no longer an admin");
    expect(screen.queryByLabelText("How often")).not.toBeInTheDocument();
  });
});
