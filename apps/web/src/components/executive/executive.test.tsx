import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { ExecutiveView } from "./executive-view";

const ORG_ID = "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d";
const REPORT_ID = "22222222-2222-4222-8222-222222222222";
const TASK_ID = "33333333-3333-4333-8333-333333333333";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const T = "2026-12-04T09:00:00Z";

const OVERVIEW = {
  start: "2026-12-01",
  end: "2026-12-04",
  today: "2026-12-04",
  generated_at: T,
  scopes: { risks: "Fixed rules applied to the figures above, as of 2026-12-04." },
  finance: [
    {
      currency: "USD",
      income_minor: 50_000,
      expense_minor: 80_000,
      net_minor: -30_000,
      transaction_count: 2,
    },
  ],
  receivables: {
    outstanding_count: 1,
    outstanding: [{ currency: "USD", amount_minor: 12_345 }],
    overdue_count: 1,
    overdue: [{ currency: "USD", amount_minor: 12_345 }],
  },
  pipeline: {
    stages: [],
    open_count: 1,
    open_totals: [{ currency: "USD", amount_minor: 7_000 }],
    won_count: 2,
    lost_count: 1,
    win_rate: 2 / 3,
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
  customers: { new_contacts: 1, new_customers: 1, customers_now: 4 },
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
    days: 4,
    tasks_succeeded: 0,
    tasks_failed: 0,
    success_rate_bps: null,
    approvals_pending: 0,
    workflows_failing: 0,
    critical_findings: 0,
    warning_findings: 0,
  },
  risks: [
    {
      severity: "warning",
      area: "finance",
      code: "negative_net",
      title: "Expenses exceeded income in USD",
      evidence: "Income USD 500.00, expenses USD 800.00, net USD -300.00.",
      href: "/intelligence/finance",
    },
  ],
};

const REPORT = {
  id: REPORT_ID,
  period_start: "2026-12-01",
  period_end: "2026-12-04",
  facts_hash: "a".repeat(64),
  facts_intact: true,
  task_id: TASK_ID,
  agent_name: "Executive Agent",
  status: "succeeded",
  narrative: "Net was USD -300.00.\n\nSuggestions (AI)\nRevenue could reach 9,999.99.",
  error_message: null,
  unverified_numbers: ["9,999.99"],
  requested_by: { id: USER.id, full_name: "Ada Lovelace" },
  created_at: T,
};
const DETAIL = { ...REPORT, facts: OVERVIEW, fact_sheet: "- USD: net -300.00" };

function mockApi(handler: (url: URL, init?: RequestInit) => [number, unknown]) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = new URL(String(input), "http://x");
    const [status, body] = handler(url, init);
    return Promise.resolve(Response.json(body, { status }));
  });
}

function renderInSession(ui: ReactNode, role: ActiveOrganization["role"] = "member") {
  const organization: ActiveOrganization = { id: ORG_ID, name: "Acme", slug: "acme", role };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <TooltipProvider>
        <SessionProvider value={{ user: USER, organization }}>{ui}</SessionProvider>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("ExecutiveView", () => {
  it("keeps exact figures and rule-based risks apart from the AI briefing", async () => {
    mockApi((url) => {
      if (url.pathname.endsWith("/executive/overview")) return [200, OVERVIEW];
      if (url.pathname.endsWith(`/executive/reports/${REPORT_ID}`)) return [200, DETAIL];
      if (url.pathname.endsWith("/executive/reports")) return [200, [REPORT]];
      return [404, {}];
    });
    renderInSession(<ExecutiveView />);

    const figures = (await screen.findByRole("heading", { name: "Figures" })).closest("section")!;
    expect(within(figures).getByText("From your records")).toBeInTheDocument();
    expect(within(figures).getByText(/-\$300\.00|\$-300\.00|-US\$300\.00/)).toBeInTheDocument();
    expect(within(figures).getByText(/win rate 66\.66%/)).toBeInTheDocument(); // never rounded up
    expect(within(figures).getByText("Expenses exceeded income in USD")).toBeInTheDocument();
    expect(within(figures).queryByText(/Revenue could reach/)).not.toBeInTheDocument();

    const briefings = screen.getByRole("heading", { name: "AI briefings" }).closest("section")!;
    expect(await within(briefings).findByText(/Revenue could reach/)).toBeInTheDocument();
    expect(within(briefings).getByText("AI-written — not a source of figures")).toBeInTheDocument();
    const warning = within(briefings).getByRole("alert");
    expect(warning).toHaveTextContent("unverified");
    expect(warning).toHaveTextContent("9,999.99");
    // Members can't delete; that's for admins.
    expect(within(briefings).queryByRole("button", { name: /Delete/ })).not.toBeInTheDocument();
  });

  it("explains why a briefing can't be requested", async () => {
    const fetchSpy = mockApi((url, init) => {
      if (url.pathname.endsWith("/executive/overview")) return [200, OVERVIEW];
      if (url.pathname.endsWith("/executive/reports") && init?.method === "POST") {
        return [
          409,
          {
            error: {
              code: "no_agent",
              message: "No active Executive agent. Add the Executive Agent on the Agents page.",
              request_id: "r1",
            },
          },
        ];
      }
      if (url.pathname.endsWith("/executive/reports")) return [200, []];
      return [404, {}];
    });
    renderInSession(<ExecutiveView />);
    expect(await screen.findByText(/No briefings yet/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Request briefing/ }));
    expect(await screen.findByText(/No active Executive agent/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open Agents" })).toHaveAttribute("href", "/agents");

    const post = fetchSpy.mock.calls.find(([, init]) => init?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      start: expect.stringMatching(/^\d{4}-\d{2}-01$/),
      end: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
    });
  });

  it("is read-only for viewers and asks for the chosen period", async () => {
    const fetchSpy = mockApi((url) => {
      if (url.pathname.endsWith("/executive/overview")) return [200, OVERVIEW];
      if (url.pathname.endsWith("/executive/reports")) return [200, []];
      return [404, {}];
    });
    renderInSession(<ExecutiveView />, "viewer");
    expect(await screen.findByText(/Members can request one/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Request briefing/ })).not.toBeInTheDocument();

    const from = screen.getByLabelText("From");
    await userEvent.clear(from);
    await userEvent.type(from, "2026-01-01");
    const to = screen.getByLabelText("To");
    await userEvent.clear(to);
    await userEvent.type(to, "2026-03-31");
    await userEvent.click(screen.getByRole("button", { name: "Show period" }));
    await screen.findByText(/Members can request one/);
    const urls = fetchSpy.mock.calls.map(([input]) => String(input));
    expect(urls.some((u) => u.includes("start=2026-01-01&end=2026-03-31"))).toBe(true);
  });
});
