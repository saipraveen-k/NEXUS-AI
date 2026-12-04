import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { CustomersView } from "./customers-view";
import { SalesView } from "./sales-view";

const ORG_ID = "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const PERSON = { id: USER.id, full_name: USER.full_name };
const T = "2026-12-02T09:00:00Z";

function contact(id: string, name: string, extra: Record<string, unknown> = {}) {
  return {
    id,
    full_name: name,
    email: null,
    phone: null,
    company: null,
    job_title: null,
    stage: "lead",
    source: "manual",
    notes: "",
    next_follow_up_on: null,
    owner: null,
    last_interaction_at: null,
    open_deal_count: 0,
    created_at: T,
    updated_at: T,
    ...extra,
  };
}

const GRACE = contact("11111111-1111-4111-8111-111111111111", "Grace Hopper", {
  company: "Navy",
  stage: "customer",
  open_deal_count: 1,
  next_follow_up_on: "2026-12-01",
});
const PAT = contact("22222222-2222-4222-8222-222222222222", "Pat Partner", { stage: "partner" });

const DEAL = {
  id: "33333333-3333-4333-8333-333333333333",
  contact_id: GRACE.id,
  contact_name: "Grace Hopper",
  title: "Support contract",
  stage: "proposal",
  amount_minor: 123_450,
  currency: "USD",
  expected_close_on: null,
  closed_at: null,
  lost_reason: null,
  owner: null,
  created_at: T,
  updated_at: T,
};

const PIPELINE = {
  stages: [
    { stage: "new", count: 0, unpriced: 0, totals: [] },
    {
      stage: "proposal",
      count: 1,
      unpriced: 0,
      totals: [{ currency: "USD", amount_minor: 123_450 }],
    },
  ],
  open_count: 1,
  open_totals: [{ currency: "USD", amount_minor: 123_450 }],
  won_count: 0,
  lost_count: 0,
  win_rate: null,
};

const REFERRAL = {
  id: "44444444-4444-4444-8444-444444444444",
  direction: "received",
  partner: { id: PAT.id, full_name: PAT.full_name, company: null },
  referred: { id: GRACE.id, full_name: GRACE.full_name, company: "Navy" },
  chapter: "BNI Downtown",
  status: "converted",
  amount_minor: 50_000,
  currency: "EUR",
  referred_on: "2026-11-20",
  notes: "",
  created_by: PERSON,
  created_at: T,
  updated_at: T,
};

const DETAIL = {
  ...GRACE,
  interactions: [
    {
      id: "55555555-5555-4555-8555-555555555555",
      contact_id: GRACE.id,
      kind: "call",
      occurred_at: T,
      summary: "Called about renewal.",
      recorded_by_agent: "Seller",
      task_id: null,
      created_by: PERSON,
      created_at: T,
    },
  ],
  deals: [DEAL],
  referrals: [REFERRAL],
};

function mockApi(overrides: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = {
    "/crm/pipeline": PIPELINE,
    "/crm/deals": [DEAL],
    "/crm/contacts": { items: [GRACE, PAT], total: 2 },
    [`/crm/contacts/${GRACE.id}`]: DETAIL,
    "/crm/referrals": [REFERRAL],
    "/crm/referrals/summary": {
      given: 0,
      received: 1,
      converted_given: 0,
      converted_received: 1,
      business_from_received: [{ currency: "EUR", amount_minor: 50_000 }],
      business_from_given: [],
      partners: [
        {
          partner: { id: PAT.id, full_name: PAT.full_name, company: null },
          given: 0,
          received: 1,
          converted_received: 1,
        },
      ],
    },
    "/crm/follow-ups": [{ contact: GRACE, due_on: "2026-12-01", overdue: true }],
    ...overrides,
  };
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const path = new URL(String(input), "http://x").pathname.replace("/api/v1", "");
    if (path in routes) return Promise.resolve(Response.json(routes[path]));
    return Promise.resolve(Response.json({}, { status: 404 }));
  });
}

function renderInSession(ui: ReactNode, role: ActiveOrganization["role"] = "admin") {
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

describe("SalesView", () => {
  it("shows exact pipeline totals and an honest empty win rate", async () => {
    mockApi();
    renderInSession(<SalesView />);

    const board = await screen.findByRole("region", { name: "Proposal" });
    expect(within(board).getByText("Support contract")).toBeInTheDocument();
    expect(within(board).getAllByText("$1,234.50").length).toBeGreaterThan(0);
    expect(screen.getByText("No closed deals yet")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^deal$/i })).toBeEnabled();
  });

  it("shows referral totals per partner", async () => {
    mockApi();
    const user = userEvent.setup();
    renderInSession(<SalesView />);
    await user.click(screen.getByRole("tab", { name: /referrals/i }));

    expect(await screen.findByText("Business from referrals received")).toBeInTheDocument();
    expect(screen.getAllByText("€500.00").length).toBeGreaterThan(0);
    expect(screen.getByText("BNI Downtown")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^referral$/i })).toBeEnabled();
  });

  it("hides write controls from viewers", async () => {
    mockApi();
    renderInSession(<SalesView />, "viewer");
    await screen.findByRole("region", { name: "Proposal" });
    expect(screen.queryByRole("button", { name: /contact/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /stage of/i })).not.toBeInTheDocument();
  });

  it("explains an empty pipeline instead of showing zeros", async () => {
    mockApi({ "/crm/deals": [], "/crm/contacts": { items: [], total: 0 } });
    renderInSession(<SalesView />);
    expect(await screen.findByText("No deals yet")).toBeInTheDocument();
    expect(screen.getByText(/add a contact first/i)).toBeInTheDocument();
  });

  it("labels agent-written history in the contact detail", async () => {
    mockApi();
    const user = userEvent.setup();
    renderInSession(<SalesView />);
    await user.click(await screen.findByRole("button", { name: "Grace Hopper" }));
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText("Called about renewal.")).toBeInTheDocument();
    expect(within(dialog).getByText(/agent: seller/i)).toBeInTheDocument();
    expect(
      within(dialog).getByRole("button", { name: /delete grace hopper/i }),
    ).toBeInTheDocument();
  });
});

describe("CustomersView", () => {
  it("lists overdue follow-ups and customers", async () => {
    mockApi();
    renderInSession(<CustomersView />, "member");
    expect(await screen.findByText(/overdue/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /customer/i })).toBeInTheDocument();
  });
});
