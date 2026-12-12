import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { FinanceView } from "./finance-view";
import { periodRange } from "./shared";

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
const GRACE = { id: "11111111-1111-4111-8111-111111111111", full_name: "Grace Hopper" };

const SUMMARY = {
  start: "2026-12-01",
  end: "2026-12-04",
  currencies: [
    {
      currency: "USD",
      income_minor: 25_050,
      expense_minor: 91_284,
      net_minor: -66_234,
      transaction_count: 3,
    },
    {
      currency: "JPY",
      income_minor: 1_500,
      expense_minor: 0,
      net_minor: 1_500,
      transaction_count: 1,
    },
  ],
  categories: [
    {
      kind: "income",
      category: "Sales",
      currency: "USD",
      amount_minor: 25_050,
      transaction_count: 1,
    },
    {
      kind: "expense",
      category: "Rent",
      currency: "USD",
      amount_minor: 90_000,
      transaction_count: 1,
    },
  ],
  months: [
    {
      month: "2026-12-01",
      currency: "USD",
      income_minor: 25_050,
      expense_minor: 91_284,
      net_minor: -66_234,
    },
  ],
  voided_excluded: 2,
};

function tx(id: string, extra: Record<string, unknown>) {
  return {
    id,
    kind: "expense",
    occurred_on: "2026-12-02",
    description: "Rent",
    category: "Rent",
    counterparty: null,
    amount_minor: 90_000,
    currency: "USD",
    source: "manual",
    import_id: null,
    invoice_id: null,
    created_by: PERSON,
    created_at: T,
    voided_at: null,
    voided_by: null,
    void_reason: null,
    ...extra,
  };
}

const RENT = tx("22222222-2222-4222-8222-222222222222", {});
const DUPLICATE = tx("33333333-3333-4333-8333-333333333333", {
  description: "Rent twice",
  voided_at: T,
  voided_by: PERSON,
  void_reason: "Duplicate entry",
});

const INVOICE = {
  id: "44444444-4444-4444-8444-444444444444",
  number: "INV-001",
  contact: { ...GRACE, company: "Navy" },
  status: "sent",
  issue_date: "2026-11-01",
  due_date: "2026-11-15",
  currency: "USD",
  lines: [{ description: "Consulting", quantity: 3, unit_amount_minor: 333, amount_minor: 999 }],
  subtotal_minor: 999,
  tax_rate_bps: 825,
  tax_minor: 82,
  total_minor: 1_081,
  notes: "",
  sent_at: T,
  paid_on: null,
  overdue: true,
  payment_transaction_id: null,
  created_by: PERSON,
  created_at: T,
  updated_at: T,
};

const RECEIVABLES = {
  outstanding_count: 1,
  outstanding: [{ currency: "USD", amount_minor: 1_081 }],
  overdue_count: 1,
  overdue: [{ currency: "USD", amount_minor: 1_081 }],
};

type Handler = (url: URL, init?: RequestInit) => unknown;

function mockApi(overrides: Record<string, unknown | Handler> = {}) {
  const routes: Record<string, unknown | Handler> = {
    "/finance/summary": SUMMARY,
    "/finance/receivables": RECEIVABLES,
    "/finance/transactions": { items: [RENT], total: 1 },
    "/finance/categories": ["Rent", "Sales"],
    "/finance/imports": [],
    "/finance/budgets": {
      month: "2026-12-01",
      lines: [
        {
          id: "55555555-5555-4555-8555-555555555555",
          category: "Rent",
          currency: "USD",
          budget_minor: 80_000,
          actual_minor: 90_000,
          remaining_minor: -10_000,
          used_bps: 11_250,
        },
        {
          id: null,
          category: "Software",
          currency: "USD",
          budget_minor: null,
          actual_minor: 1_284,
          remaining_minor: null,
          used_bps: null,
        },
      ],
    },
    "/finance/invoices": [INVOICE],
    "/finance/exchange-rates": [],
    "/crm/contacts": {
      items: [
        {
          ...GRACE,
          email: null,
          phone: null,
          company: "Navy",
          job_title: null,
          stage: "customer",
          source: "manual",
          notes: "",
          next_follow_up_on: null,
          owner: null,
          last_interaction_at: null,
          open_deal_count: 0,
          created_at: T,
          updated_at: T,
        },
      ],
      total: 1,
    },
    ...overrides,
  };
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = new URL(String(input), "http://x");
    const path = url.pathname.replace("/api/v1", "");
    if (path in routes) {
      const route = routes[path];
      const body = typeof route === "function" ? (route as Handler)(url, init) : route;
      if (body instanceof Response) return Promise.resolve(body);
      return Promise.resolve(Response.json(body));
    }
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

describe("periods", () => {
  it("computes calendar ranges locally", () => {
    const today = new Date(2026, 11, 4);
    expect(periodRange("month", today)).toEqual(["2026-12-01", "2026-12-04"]);
    expect(periodRange("last-month", today)).toEqual(["2026-11-01", "2026-11-30"]);
    expect(periodRange("quarter", today)).toEqual(["2026-10-01", "2026-12-04"]);
    expect(periodRange("year", today)).toEqual(["2026-01-01", "2026-12-04"]);
    expect(periodRange("last-12", today)).toEqual(["2026-01-01", "2026-12-04"]);
  });
});

describe("FinanceView", () => {
  it("shows exact totals per currency, including a negative net", async () => {
    mockApi();
    renderInSession(<FinanceView />);
    expect(await screen.findByText("Net (USD)")).toBeInTheDocument();
    expect(screen.getAllByText("-$662.34").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/¥1,500$/).length).toBeGreaterThan(0); // never converted to USD
    expect(screen.getByText(/2 voided transactions are excluded/i)).toBeInTheDocument();
    expect(screen.getByText("Unpaid invoices")).toBeInTheDocument();
  });

  it("explains an empty period instead of showing zeros", async () => {
    mockApi({
      "/finance/summary": {
        ...SUMMARY,
        currencies: [],
        categories: [],
        months: [],
        voided_excluded: 0,
      },
      "/finance/receivables": {
        ...RECEIVABLES,
        outstanding_count: 0,
        outstanding: [],
        overdue_count: 0,
        overdue: [],
      },
    });
    renderInSession(<FinanceView />);
    expect(await screen.findByText("No transactions in this period")).toBeInTheDocument();
    expect(screen.queryByText("$0.00")).not.toBeInTheDocument();
  });

  it("lists voided transactions with who voided them and why", async () => {
    mockApi({ "/finance/transactions": { items: [RENT, DUPLICATE], total: 2 } });
    const user = userEvent.setup();
    renderInSession(<FinanceView />);
    await user.click(screen.getByRole("tab", { name: /transactions/i }));
    expect(await screen.findByText(/Voided by Ada Lovelace: Duplicate entry/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Void Rent" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Void Rent twice" })).not.toBeInTheDocument();
  });

  it("only lets admins void, and hides writes from viewers", async () => {
    mockApi();
    const user = userEvent.setup();
    const { unmount } = renderInSession(<FinanceView />, "member");
    await user.click(screen.getByRole("tab", { name: /transactions/i }));
    await screen.findByText("Rent", { selector: "span" });
    expect(screen.queryByRole("button", { name: /^void/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /import csv/i })).toBeInTheDocument();
    unmount();

    renderInSession(<FinanceView />, "viewer");
    await user.click(screen.getByRole("tab", { name: /transactions/i }));
    await screen.findByText("Rent", { selector: "span" });
    expect(screen.queryByRole("button", { name: /import csv/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^transaction$/i })).not.toBeInTheDocument();
  });

  it("validates a new transaction before sending it, in exact minor units", async () => {
    const posted: unknown[] = [];
    mockApi({
      "/finance/transactions": (_url: URL, init?: RequestInit) => {
        if (init?.method === "POST") {
          posted.push(JSON.parse(String(init.body)));
          return RENT;
        }
        return { items: [RENT], total: 1 };
      },
    });
    const user = userEvent.setup();
    renderInSession(<FinanceView />);
    await user.click(screen.getByRole("tab", { name: /transactions/i }));
    await user.click(await screen.findByRole("button", { name: /^transaction$/i }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Description"), "Hosting");
    await user.type(within(dialog).getByLabelText("Amount"), "49.999");
    await user.click(within(dialog).getByRole("button", { name: /record transaction/i }));
    expect(
      within(dialog).getByText(/no more decimals than the currency uses/i),
    ).toBeInTheDocument();
    expect(posted).toHaveLength(0);

    await user.clear(within(dialog).getByLabelText("Amount"));
    await user.type(within(dialog).getByLabelText("Amount"), "49.99");
    await user.click(within(dialog).getByRole("button", { name: /record transaction/i }));
    await vi.waitFor(() => expect(posted).toHaveLength(1));
    expect(posted[0]).toMatchObject({
      kind: "expense",
      description: "Hosting",
      amount_minor: 4_999,
      currency: "INR",
      category: "Uncategorized",
      counterparty: null,
    });
  });

  it("previews a CSV import and shows every bad row when it is refused", async () => {
    const calls: string[] = [];
    mockApi({
      "/finance/imports": (url: URL, init?: RequestInit) => {
        if (init?.method !== "POST") return [];
        calls.push(url.searchParams.get("preview") ?? "");
        return Response.json(
          {
            error: {
              code: "invalid_import",
              message: "2 rows have problems. Nothing was imported.",
              request_id: null,
              details: [
                { row: 3, message: '"11/02/2026" is not a date in YYYY-MM-DD format.' },
                { row: 5, message: '"0" is not a valid non-zero USD amount.' },
              ],
            },
          },
          { status: 422 },
        );
      },
    });
    const user = userEvent.setup();
    renderInSession(<FinanceView />);
    await user.click(screen.getByRole("tab", { name: /transactions/i }));
    await user.click(await screen.findByRole("button", { name: /import csv/i }));
    const dialog = await screen.findByRole("dialog");
    const file = new File(["date,description,amount\n"], "bank.csv", { type: "text/csv" });
    await user.upload(within(dialog).getByLabelText("CSV file"), file);
    await user.click(within(dialog).getByRole("button", { name: /check file/i }));
    expect(await within(dialog).findByText(/Nothing was imported/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Row 3:/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Row 5:/)).toBeInTheDocument();
    expect(calls).toEqual(["true"]); // only a preview was requested
  });

  it("shows budgets against actual spending, including unbudgeted categories", async () => {
    mockApi();
    const user = userEvent.setup();
    renderInSession(<FinanceView />);
    await user.click(screen.getByRole("tab", { name: /budgets/i }));
    expect(await screen.findByText("-$100.00")).toBeInTheDocument();
    expect(screen.getByText("112.5%")).toBeInTheDocument();
    expect(screen.getByText("Over")).toBeInTheDocument();
    expect(screen.getByText("No budget")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Set budget" })).toBeInTheDocument();
  });

  it("shows invoice totals from the server and the payment action", async () => {
    mockApi();
    const user = userEvent.setup();
    renderInSession(<FinanceView />, "member");
    await user.click(screen.getByRole("tab", { name: /invoices/i }));
    await user.click(await screen.findByRole("button", { name: "INV-001" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Tax (8.25%)")).toBeInTheDocument();
    expect(within(dialog).getByText("$10.81")).toBeInTheDocument();
    expect(within(dialog).getByText("Overdue")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: /record payment/i }));
    expect(
      within(dialog).getByText(/adds an income transaction for exactly this amount/i),
    ).toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: /delete draft/i })).not.toBeInTheDocument();
  });
});

describe("Exchange rates", () => {
  const CONVERTED = {
    currency: "USD",
    complete: true,
    income_minor: 25_060,
    expense_minor: 91_284,
    net_minor: -66_224,
    rates: [
      {
        from_currency: "JPY",
        to_currency: "USD",
        rate: "0.0066",
        inverted: false,
        effective_on: "2026-12-01",
        source: "Bank statement",
      },
    ],
    missing: [],
  };

  it("shows totals in one currency with the recorded rates used", async () => {
    mockApi({
      "/finance/summary": (url: URL) =>
        url.searchParams.get("report_currency") === "USD"
          ? { ...SUMMARY, converted: CONVERTED }
          : SUMMARY,
    });
    const user = userEvent.setup();
    renderInSession(<FinanceView />);

    await user.selectOptions(await screen.findByLabelText("Show totals in"), "USD");

    expect(await screen.findByText("Net in USD")).toBeInTheDocument();
    expect(screen.getByText(/1 JPY = 0.0066 USD/)).toBeInTheDocument();
  });

  it("refuses to show a partial total when a rate is missing", async () => {
    mockApi({
      "/finance/summary": (url: URL) =>
        url.searchParams.get("report_currency")
          ? {
              ...SUMMARY,
              converted: {
                ...CONVERTED,
                complete: false,
                income_minor: null,
                expense_minor: null,
                net_minor: null,
                rates: [],
                missing: ["JPY"],
              },
            }
          : SUMMARY,
    });
    const user = userEvent.setup();
    renderInSession(<FinanceView />);

    await user.selectOptions(await screen.findByLabelText("Show totals in"), "USD");

    expect(await screen.findByText(/no exchange rate is recorded for JPY/)).toBeInTheDocument();
    expect(screen.queryByText("Net in USD")).not.toBeInTheDocument();
  });

  it("lets admins record a rate", async () => {
    let posted: unknown = null;
    mockApi({
      "/finance/exchange-rates": (_url: URL, init?: RequestInit) => {
        if (init?.method === "POST") {
          posted = JSON.parse(String(init.body));
          return Response.json(
            {
              id: "66666666-6666-4666-8666-666666666666",
              base_currency: "EUR",
              quote_currency: "USD",
              rate: "1.0825",
              effective_on: "2026-12-01",
              source: "ECB reference",
              created_by: PERSON,
              created_at: T,
            },
            { status: 201 },
          );
        }
        return [];
      },
    });
    const user = userEvent.setup();
    renderInSession(<FinanceView />);

    expect(await screen.findByText("No rates recorded yet.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Record rate" }));
    expect(screen.getAllByText("Use a 3-letter code such as USD.").length).toBeGreaterThan(0);
    expect(screen.getByText("Say where the rate comes from.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("1 of"), "eur");
    await user.type(screen.getByLabelText("In"), "USD");
    await user.type(screen.getByLabelText("Rate"), "1.0825");
    await user.clear(screen.getByLabelText("From"));
    await user.type(screen.getByLabelText("From"), "2026-12-01");
    await user.type(screen.getByLabelText("Source"), "ECB reference");
    await user.click(screen.getByRole("button", { name: "Record rate" }));

    await vi.waitFor(() =>
      expect(posted).toEqual({
        base_currency: "EUR",
        quote_currency: "USD",
        rate: "1.0825",
        effective_on: "2026-12-01",
        source: "ECB reference",
      }),
    );
  });

  it("hides the form from members", async () => {
    mockApi();
    renderInSession(<FinanceView />, "member");
    expect(await screen.findByText("Admins and owners record exchange rates.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Record rate" })).not.toBeInTheDocument();
  });
});
