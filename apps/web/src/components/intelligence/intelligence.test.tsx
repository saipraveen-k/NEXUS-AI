import type { IntelligenceStatus, RegistryModel, UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SessionProvider } from "@/components/providers/session-provider";

import { IntelligenceView } from "./intelligence-view";
import { formatMoney } from "./shared";

const ORG_ID = "0b6f5e1c-2a3d-4c5e-8f9a-1b2c3d4e5f60";
const DECISION_ID = "3f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a33";
const EARLIER_ID = "4f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a44";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

const STATUS: IntelligenceStatus = {
  enabled: true,
  policy: null,
  providers: [
    { id: "anthropic", connected: true, billing_tier: "paid", paused: true },
    { id: "gemini", connected: true, billing_tier: "free", paused: false },
  ],
  budget: {
    period_start: "2026-12-01T00:00:00Z",
    period_end: "2027-01-01T00:00:00Z",
    spent_usd: "0.0015",
    held_usd: "0",
    unknown_cost_calls: 2,
    limit_usd: null,
    by_provider: { anthropic: "0.0015" },
  },
  adaptive_agents: 3,
  fixed_agents: 1,
  max_escalations_limit: 3,
};

const POLICY = {
  id: "5f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a55",
  name: "Main",
  version: 4,
  is_active: true,
  routing_mode: "adaptive",
  optimization: "cost",
  enabled_providers: null,
  allowed_models: null,
  excluded_models: [],
  monthly_budget_usd: "5.000000",
  max_task_cost_usd: null,
  max_attempt_cost_usd: null,
  provider_budgets_usd: {},
  escalation_enabled: true,
  max_escalations: 1,
  failover_enabled: true,
  min_quality_score: 0,
  privacy_policy: "protect_sensitive",
  created_at: "2026-12-02T09:00:00Z",
  updated_at: "2026-12-02T09:00:00Z",
} as const;

const model = (over: Partial<RegistryModel>): RegistryModel => ({
  id: "claude-haiku-5-5",
  display_name: "Claude Haiku 5.5",
  provider: "anthropic",
  available: true,
  unavailable_reason: null,
  quality: 64,
  latency: "fast",
  context_window: 200_000,
  max_output_tokens: 64_000,
  function_calling: true,
  structured_output: true,
  vision: false,
  web_search: true,
  web_fetch: true,
  billing_tier: "paid",
  price: {
    effective_from: "2026-01-01",
    input_usd_per_mtok: "0.10",
    output_usd_per_mtok: "0.50",
    source: "https://example.com/pricing",
  },
  next_price: null,
  deprecated: false,
  verified_on: "2026-12-08",
  ...over,
});

const MODELS = [
  model({}),
  model({
    id: "gemini-3.6-flash",
    display_name: "Gemini 3.6 Flash",
    provider: "gemini",
    available: false,
    unavailable_reason: "its provider isn't connected",
    billing_tier: "free",
    web_search: false,
    web_fetch: false,
  }),
];

const EMPTY_METRICS = {
  days: 30,
  since: "2026-11-11T00:00:00Z",
  decisions: 0,
  adaptive_decisions: 0,
  rejected: 0,
  escalations: 0,
  failovers: 0,
  attempts: 0,
  succeeded: 0,
  known_cost_usd: "0",
  unknown_cost_calls: 0,
  models: [],
  by_complexity: {},
};

const METRICS = {
  ...EMPTY_METRICS,
  decisions: 4,
  attempts: 4,
  succeeded: 3,
  escalations: 1,
  known_cost_usd: "0.0015",
  unknown_cost_calls: 1,
  models: [
    {
      model_id: "claude-haiku-5-5",
      display_name: "Claude Haiku 5.5",
      provider: "anthropic",
      attempts: 4,
      succeeded: 3,
      failed: 1,
      cancelled: 0,
      average_latency_ms: 1500,
      evaluated: 2,
      evaluation_passed: 1,
      input_tokens: 4000,
      output_tokens: 400,
      known_cost_usd: "0.0015",
      unknown_cost_calls: 1,
    },
  ],
  by_complexity: { simple: { "claude-haiku-5-5": 3 } },
};

const decision = (over: object) => ({
  id: DECISION_ID,
  created_at: "2026-12-10T09:00:00Z",
  task_id: null,
  agent_name: "Research Agent",
  routing_mode: "adaptive",
  trigger: "escalation",
  complexity_score: 41.2,
  complexity_class: "moderate",
  category: "research",
  selected_model_id: "claude-haiku-5-5",
  selected_provider: "anthropic",
  decision_reason: "Claude Haiku 5.5 ranked first of 2 eligible models.",
  estimated_cost_usd: "0.0015",
  attempts: 1,
  outcome: "succeeded",
  ...over,
});

const EARLIER = decision({ id: EARLIER_ID, trigger: "initial", selected_model_id: null });
const DETAIL = {
  ...decision({}),
  policy_version: 4,
  escalation_number: 1,
  analysis: { privacy_class: "internal", breakdown: { reasoning: 40, steps: 20 } },
  candidates: [
    {
      model_id: "claude-haiku-5-5",
      display_name: "Claude Haiku 5.5",
      provider: "anthropic",
      eligible: true,
      reasons: [],
      estimated_cost_usd: "0.0015",
      maximum_cost_usd: "0.02",
      scores: { quality: 100, cost: 80 },
      total: 91.5,
    },
    {
      model_id: "gemini-3.6-flash",
      display_name: "Gemini 3.6 Flash",
      provider: "gemini",
      eligible: false,
      reasons: ["it was already tried"],
      estimated_cost_usd: null,
      maximum_cost_usd: null,
      scores: {},
      total: null,
    },
  ],
  execution: [
    {
      id: "7f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a77",
      model_id: "claude-haiku-5-5",
      provider: "anthropic",
      attempt_number: 1,
      status: "succeeded",
      input_tokens: null,
      output_tokens: null,
      estimated_cost_usd: null,
      cost_status: "unknown",
      latency_ms: 1500,
      failure_code: null,
      evaluation_score: 100,
      evaluation_reason: null,
      escalation_reason: "escalation:empty_answer",
      started_at: "2026-12-10T09:00:00Z",
      completed_at: "2026-12-10T09:00:02Z",
    },
  ],
  related: [EARLIER, decision({})],
};

type Routes = Record<string, unknown>;
const ROUTES: Routes = {
  "/status": STATUS,
  "/models": MODELS,
  "/metrics": METRICS,
  "/decisions": { items: [decision({}), EARLIER], next_before: null },
  [`/decisions/${DECISION_ID}`]: DETAIL,
  "/agents": [],
};

/** Answers each API path with the given body; a Response is used as it is. */
function renderView(overrides: Routes = {}, role: "owner" | "member" = "owner") {
  const routes: Routes = { ...ROUTES, ...overrides };
  const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const path = new URL(String(input), "http://localhost").pathname.replace(
      /^\/api\/v1(\/ai\/intelligence)?/,
      "",
    );
    const method = init?.method ?? "GET";
    const body = routes[method === "GET" ? path : `${method} ${path}`];
    if (body instanceof Response) return Promise.resolve(body.clone());
    return Promise.resolve(
      body === undefined
        ? Response.json(
            { error: { code: "not_found", message: path, request_id: null } },
            { status: 404 },
          )
        : Response.json(body),
    );
  });
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <SessionProvider
        value={{ user: USER, organization: { id: ORG_ID, name: "Acme", slug: "acme", role } }}
      >
        <IntelligenceView />
      </SessionProvider>
    </QueryClientProvider>,
  );
  const sent = (method: string) => {
    const call = fetchSpy.mock.calls.find(([, init]) => init?.method === method);
    return call ? { url: String(call[0]), body: JSON.parse(String(call[1]?.body)) } : null;
  };
  return { sent };
}

const openTab = async (name: string) => userEvent.click(await screen.findByRole("tab", { name }));

afterEach(() => vi.restoreAllMocks());

describe("overview", () => {
  it("shows measured numbers and says when a cost is unknown", async () => {
    renderView();
    expect(await screen.findByText("₹0.14")).toBeVisible();
    expect(screen.getByText("Plus 1 calls of unknown cost")).toBeVisible();
    expect(screen.getByText("Built-in defaults")).toBeVisible();
    expect(screen.getByText("Paused after errors")).toBeVisible();
    expect(screen.getByText("Free tier")).toBeVisible();
  });

  it("doesn't invent numbers before anything has run", async () => {
    renderView({ "/metrics": EMPTY_METRICS });
    expect(await screen.findByText("Nothing has run yet")).toBeVisible();
  });

  it("says when the operator turned routing off", async () => {
    renderView({ "/status": { ...STATUS, enabled: false } });
    expect(await screen.findByText(/turned adaptive routing off/)).toBeVisible();
  });

  it("previews a choice", async () => {
    const { sent } = renderView({
      "POST /preview": {
        selected_model_id: "claude-haiku-5-5",
        selected_provider: "anthropic",
        reason: "Claude Haiku 5.5 ranked first.",
        analysis: {},
        candidates: DETAIL.candidates,
        policy_version: 0,
      },
    });
    await userEvent.type(await screen.findByLabelText("Task"), "What is a deposit?");
    await userEvent.click(screen.getByRole("button", { name: "Show the choice" }));
    expect(await screen.findByText("Claude Haiku 5.5 ranked first.")).toBeVisible();
    expect(sent("POST")?.body).toEqual({ input: "What is a deposit?", agent_id: null });
  });

  it("hides the preview from members, who can't run it", async () => {
    renderView({}, "member");
    expect(await screen.findByText("Providers")).toBeVisible();
    expect(screen.queryByText("Try a task")).not.toBeInTheDocument();
  });
});

describe("loading and errors", () => {
  it("shows a loading state", () => {
    vi.spyOn(globalThis, "fetch").mockReturnValue(new Promise(() => {}));
    render(
      <QueryClientProvider client={new QueryClient()}>
        <SessionProvider
          value={{
            user: USER,
            organization: { id: ORG_ID, name: "Acme", slug: "acme", role: "owner" },
          }}
        >
          <IntelligenceView />
        </SessionProvider>
      </QueryClientProvider>,
    );
    expect(screen.getByLabelText("Loading model routing")).toBeInTheDocument();
  });

  it("shows the API's message and offers to try again", async () => {
    renderView({
      "/status": Response.json(
        { error: { code: "forbidden", message: "You can't open this.", request_id: null } },
        { status: 403 },
      ),
    });
    expect(await screen.findByText("You can't open this.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
  });
});

describe("performance", () => {
  it("shows results per model", async () => {
    renderView();
    await openTab("Performance");
    const table = await screen.findByRole("table", { name: "Results by model" });
    const cells = within(table).getAllByRole("cell");
    expect(cells.map((c) => c.textContent)).toEqual([
      "Claude Haiku 5.5",
      "4",
      "75%",
      "50%",
      "1.5 s",
      "4.4k",
      "₹0.14+ 1 unknown",
    ]);
  });

  it("has an empty state", async () => {
    renderView({ "/metrics": EMPTY_METRICS });
    await openTab("Performance");
    expect(await screen.findByText("No model calls in this period")).toBeVisible();
  });
});

describe("policy", () => {
  it("creates the first policy", async () => {
    const { sent } = renderView({ "POST /policies": POLICY });
    await openTab("Policy");
    await userEvent.selectOptions(screen.getByLabelText("Optimize for"), "quality");
    await userEvent.click(screen.getByRole("checkbox", { name: "Claude Haiku 5.5" }));
    await userEvent.click(screen.getByRole("button", { name: "Save policy" }));
    expect(await screen.findByText("Saved as version 4.")).toBeVisible();
    expect(sent("POST")?.body).toMatchObject({
      optimization: "quality",
      excluded_models: ["claude-haiku-5-5"],
      enabled_providers: null,
      max_escalations: 1,
    });
  });

  it("changes an existing policy against the version it was read at", async () => {
    const { sent } = renderView({
      "/status": { ...STATUS, policy: POLICY },
      [`PATCH /policies/${POLICY.id}`]: Response.json(
        {
          error: {
            code: "policy_changed",
            message: "Someone else changed this policy.",
            request_id: null,
          },
        },
        { status: 409 },
      ),
    });
    await openTab("Policy");
    await userEvent.selectOptions(screen.getByLabelText("Retries on a stronger model"), "0");
    await userEvent.click(screen.getByRole("button", { name: "Save policy" }));
    expect(await screen.findByText("Someone else changed this policy.")).toBeVisible();
    expect(sent("PATCH")?.body).toMatchObject({
      expected_version: 4,
      changes: { escalation_enabled: false, max_escalations: 0 },
    });
  });

  it("refuses a policy with no provider", async () => {
    const { sent } = renderView();
    await openTab("Policy");
    await userEvent.click(screen.getByRole("checkbox", { name: "Claude by Anthropic" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "Gemini by Google" }));
    await userEvent.click(screen.getByRole("button", { name: "Save policy" }));
    expect(screen.getByText("Turn on at least one provider.")).toBeVisible();
    expect(sent("POST")).toBeNull();
  });

  it("is read-only for members", async () => {
    renderView({}, "member");
    await openTab("Policy");
    expect(screen.getByLabelText("Optimize for")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save policy" })).not.toBeInTheDocument();
  });
});

describe("budget", () => {
  it("shows usage and saves exact amounts", async () => {
    const { sent } = renderView({
      "/status": { ...STATUS, policy: POLICY, budget: { ...STATUS.budget, limit_usd: "5" } },
      [`PATCH /policies/${POLICY.id}`]: { ...POLICY, version: 5 },
    });
    await openTab("Budget");
    expect(screen.getByRole("progressbar", { name: "Monthly budget used" })).toHaveAttribute(
      "aria-valuenow",
      "0.0015",
    );
    expect(
      screen.getByText(/2 finished calls whose cost the provider didn't report/),
    ).toBeVisible();
    const monthly = screen.getByLabelText("Monthly budget");
    expect(monthly).toHaveValue("465");
    await userEvent.clear(monthly);
    await userEvent.type(screen.getByLabelText("Limit per task"), "46.50");
    await userEvent.type(screen.getByLabelText("Claude by Anthropic per month"), "372");
    await userEvent.click(screen.getByRole("button", { name: "Save limits" }));
    await waitFor(() =>
      expect(sent("PATCH")?.body.changes).toEqual({
        monthly_budget_usd: null,
        max_task_cost_usd: "0.500000",
        max_attempt_cost_usd: null,
        provider_budgets_usd: { anthropic: "4.000000" },
      }),
    );
  });

  it.each(["abc", "-1", "0", "1.1234567", "1e3"])("refuses %s", async (value) => {
    renderView();
    await openTab("Budget");
    await userEvent.type(screen.getByLabelText("Monthly budget"), value);
    expect(screen.getByRole("alert")).toBeVisible();
    expect(screen.getByRole("button", { name: "Save limits" })).toBeDisabled();
  });

  it("is read-only for members", async () => {
    renderView({}, "member");
    await openTab("Budget");
    expect(screen.getByLabelText("Monthly budget")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save limits" })).not.toBeInTheDocument();
  });
});

describe("registry", () => {
  it("lists models with prices and why one can't be used", async () => {
    renderView();
    await openTab("Models");
    expect(await screen.findAllByRole("link", { name: "₹9.30 / ₹46.50" })).toHaveLength(2);
    expect(screen.getByText("Its provider isn't connected")).toBeVisible();
    expect(screen.getByText("Free tier: no charge")).toBeVisible();
  });
});

describe("history", () => {
  it("lists decisions and explains one", async () => {
    renderView();
    await openTab("History");
    const table = await screen.findByRole("table", { name: "Routing history" });
    expect(within(table).getByText("Escalation")).toBeVisible();
    expect(within(table).getByText("No model")).toBeVisible();
    await userEvent.click(within(table).getAllByRole("button", { name: "Details" })[0]!);
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText("Ruled out: it was already tried")).toBeVisible();
    expect(within(dialog).getByText("Chosen")).toBeVisible();
    expect(within(dialog).getByText("Not reported")).toBeVisible();
    expect(within(dialog).getByText("Claude Haiku 5.5 (this one)")).toBeVisible();
  });

  it("has an empty state", async () => {
    renderView({ "/decisions": { items: [], next_before: null } });
    await openTab("History");
    expect(await screen.findByText("No decisions yet")).toBeVisible();
  });
});

describe("formatMoney", () => {
  it.each([
    [null, "Unknown"],
    ["0", "₹0.00"],
    ["0.000012", "₹0.0011"],
    ["0.0015", "₹0.14"],
    ["1250", "₹1,16,250.00"],
  ])("%s becomes %s", (value, text) => expect(formatMoney(value)).toBe(text));
});
