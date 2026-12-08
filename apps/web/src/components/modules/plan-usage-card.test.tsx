import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SessionProvider } from "@/components/providers/session-provider";

import { PlanUsageCard } from "./plan-usage-card";

const ORG_ID = "0b6f5e1c-2a3d-4c5e-8f9a-1b2c3d4e5f60";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

afterEach(() => vi.restoreAllMocks());

describe("PlanUsageCard", () => {
  it("shows counted usage against the plan's limits", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      Response.json({
        plan: "free",
        label: "Free",
        limits: { members: 5, agents: 10, workflows: 10, documents: 100, monthly_tokens: 1000000 },
        used: { members: 5, agents: 2, workflows: 0, documents: 7, monthly_tokens: 125000 },
        period_start: "2026-12-01T00:00:00Z",
        period_end: "2027-01-01T00:00:00Z",
        billing_connected: false,
      }),
    );
    render(
      <QueryClientProvider client={new QueryClient()}>
        <SessionProvider
          value={{
            user: USER,
            organization: { id: ORG_ID, name: "Acme", slug: "acme", role: "owner" },
          }}
        >
          <PlanUsageCard />
        </SessionProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText("125,000 of 1,000,000")).toBeVisible();
    expect(String(fetchSpy.mock.calls[0]?.[0])).toContain(`/organizations/${ORG_ID}/usage`);
    expect(screen.getByText("Free")).toBeVisible();
    // Members are at the limit; agents aren't.
    expect(screen.getAllByText("Limit reached")).toHaveLength(1);
    expect(screen.getByRole("progressbar", { name: "Agents" })).toHaveAttribute(
      "aria-valuenow",
      "2",
    );
    expect(screen.getByText(/ask your NEXUS AI operator/)).toBeVisible();
  });
});
