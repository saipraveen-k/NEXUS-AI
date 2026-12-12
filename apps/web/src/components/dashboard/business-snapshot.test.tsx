import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";

import { AttentionCard, BusinessSnapshot } from "./business-snapshot";

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const ORG: ActiveOrganization = {
  id: "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d",
  name: "Bean Street",
  slug: "bean-street",
  role: "owner",
};

function overview(overrides: Record<string, unknown> = {}) {
  return {
    start: "2026-12-01",
    end: "2026-12-12",
    today: "2026-12-12",
    generated_at: "2026-12-12T09:00:00Z",
    scopes: {},
    finance: [],
    receivables: { outstanding_count: 0, outstanding: [], overdue_count: 0, overdue: [] },
    pipeline: {
      stages: [],
      open_count: 0,
      open_totals: [],
      won_count: 0,
      lost_count: 0,
      win_rate: null,
    },
    won: { count: 0, unpriced: 0, totals: [] },
    referrals: {
      given: 0,
      received: 0,
      converted_given: 0,
      converted_received: 0,
      business_from_received: [],
      business_from_given: [],
      partners: [],
    },
    customers: { new_contacts: 0, new_customers: 0, customers_now: 0 },
    marketing: {
      campaigns_by_status: {},
      content_by_status: {},
      awaiting_review: 0,
      scheduled_next_7_days: 0,
      published_last_30_days: 0,
      results: {
        entries: 0,
        impressions: null,
        clicks: null,
        conversions: null,
        click_through_bps: null,
        spend: [],
      },
    },
    operations: {
      days: 12,
      tasks_succeeded: 0,
      tasks_failed: 0,
      success_rate_bps: null,
      approvals_pending: 0,
      workflows_failing: 0,
      critical_findings: 0,
      warning_findings: 0,
    },
    risks: [],
    ...overrides,
  };
}

function renderWith(ui: ReactNode, body: unknown) {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "content-type": "application/json" },
    }),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SessionProvider value={{ user: USER, organization: ORG }}>{ui}</SessionProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("BusinessSnapshot", () => {
  it("shows the exact month-to-date figures from the API", async () => {
    const body = overview({
      finance: [
        {
          currency: "INR",
          income_minor: 5_590_050,
          expense_minor: 2_025_225,
          net_minor: 3_564_825,
          transaction_count: 5,
        },
      ],
    });
    renderWith(<BusinessSnapshot />, body);
    expect(await screen.findByText("Income (INR)")).toBeInTheDocument();
    expect(screen.getByText("₹55,900.50")).toBeInTheDocument();
    expect(screen.getByText("₹35,648.25")).toBeInTheDocument();
  });

  it("explains the empty state instead of drawing a chart without data", async () => {
    renderWith(<BusinessSnapshot />, overview());
    expect(await screen.findByText("No business figures this month")).toBeInTheDocument();
  });
});

describe("AttentionCard", () => {
  it("labels its items as rule-based and links to the evidence", async () => {
    renderWith(
      <AttentionCard />,
      overview({
        risks: [
          {
            severity: "warning",
            area: "finance",
            code: "invoices_overdue",
            title: "2 invoices are overdue",
            evidence: "₹5,900.00 outstanding",
            href: "/intelligence/finance",
          },
        ],
      }),
    );
    expect(await screen.findByText("2 invoices are overdue")).toBeInTheDocument();
    expect(screen.getByText("Rule-based")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /2 invoices are overdue/ })).toHaveAttribute(
      "href",
      "/intelligence/finance",
    );
  });
});
