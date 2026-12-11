import type { AgentDetail, AiCatalog, ProviderStatus, UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { AgentConfigForm } from "./agent-config-form";
import { AgentTestPanel } from "./agent-test-panel";
import { AgentsView } from "./agents-view";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, replace: vi.fn() }) }));

const ORG_ID = "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d";
const AGENT_ID = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

const configured: ProviderStatus = {
  provider: "anthropic",
  configured: true,
  reachable: true,
  detail: "Connected.",
  checked_at: "2026-12-02T09:00:00Z",
};
const notConfigured: ProviderStatus = {
  ...configured,
  configured: false,
  reachable: null,
  detail: "Claude is not connected.",
  checked_at: null,
};

const geminiNotConfigured: ProviderStatus = {
  ...notConfigured,
  provider: "gemini",
  detail: "Gemini is not connected.",
};

const CATALOG: AiCatalog = {
  provider: notConfigured,
  providers: [notConfigured, geminiNotConfigured],
  models: [
    {
      id: "claude-opus-5-5",
      provider: "anthropic",
      display_name: "Claude Opus 5.5",
      description: "Default.",
      context_window: 1_000_000,
      max_output_tokens: 128_000,
      efforts: ["low", "medium", "high", "xhigh", "max"],
      default_effort: "medium",
      supports_temperature: false,
      input_usd_per_mtok: 4,
      output_usd_per_mtok: 20,
    },
  ],
  tools: [
    {
      name: "web.search",
      title: "Web search",
      description: "Searches the web.",
      category: "Research",
      level: 0,
      kind: "server",
    },
  ],
  templates: [
    {
      agent_type: "research",
      name: "Research Agent",
      description: "Researches approved sources.",
      icon: "search",
      responsibilities: ["Research approved sources"],
      instructions: "You produce research reports with sources.",
      tools: ["web.search"],
      model_id: "claude-opus-5-5",
      effort: "high",
      notes: [],
    },
  ],
};

const AGENT: AgentDetail = {
  id: AGENT_ID,
  name: "Research Agent",
  description: "Researches approved sources.",
  icon: "search",
  agent_type: "research",
  status: "active",
  current_version: 1,
  created_at: "2026-12-02T09:00:00Z",
  updated_at: "2026-12-02T09:00:00Z",
  config: {
    version: 1,
    instructions: "You produce research reports with sources.",
    model_provider: "anthropic",
    model_id: "claude-opus-5-5",
    effort: "high",
    temperature: null,
    tools: [],
    limits: { max_steps: 10, timeout_seconds: 180, max_output_tokens: 8000, token_budget: 200000 },
    routing_mode: "fixed",
    change_note: "Initial version",
    created_at: "2026-12-02T09:00:00Z",
    created_by_id: null,
  },
};

function renderInOrg(ui: ReactNode, role: ActiveOrganization["role"] = "owner") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const organization: ActiveOrganization = { id: ORG_ID, name: "Acme", slug: "acme", role };
  return render(
    <QueryClientProvider client={client}>
      <TooltipProvider>
        <SessionProvider value={{ user: USER, organization }}>{ui}</SessionProvider>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

function routeFetch(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const path = String(input).replace("/api/v1", "").split("?")[0] ?? "";
    if (!(path in routes))
      return Response.json({ error: { code: "x", message: path } }, { status: 404 });
    return Response.json(routes[path]);
  });
}

describe("AgentsView", () => {
  it("explains how to connect a provider and offers templates to admins", async () => {
    const fetchSpy = routeFetch({ "/ai/catalog": CATALOG, "/agents": [] });
    renderInOrg(<AgentsView />);

    expect(await screen.findAllByText("Not connected")).toHaveLength(2);
    expect(screen.getByText("ANTHROPIC_API_KEY")).toBeInTheDocument();
    expect(screen.getByText("GEMINI_API_KEY")).toBeInTheDocument();
    expect(screen.getByText("Claude by Anthropic")).toBeInTheDocument();
    expect(screen.getByText("Gemini by Google")).toBeInTheDocument();
    expect(await screen.findByText("No agents yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add Research Agent" })).toBeEnabled();

    const agentsCall = fetchSpy.mock.calls.find((c) => String(c[0]) === "/api/v1/agents");
    expect((agentsCall?.[1]?.headers as Record<string, string>)["X-Organization-ID"]).toBe(ORG_ID);
  });

  it("adds a template and opens the new agent", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/ai/catalog")) return Response.json(CATALOG);
      if (url.endsWith("/agents/from-template") && init?.method === "POST") {
        return Response.json(AGENT, { status: 201 });
      }
      return Response.json([]);
    });
    renderInOrg(<AgentsView />);

    await userEvent.click(await screen.findByRole("button", { name: "Add Research Agent" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith(`/agents/${AGENT_ID}`));
    const post = fetchSpy.mock.calls.find((c) => c[1]?.method === "POST");
    expect(post?.[1]?.body).toBe('{"agent_type":"research"}');
  });

  it("applies an industry pack and says what it added", async () => {
    const pack = {
      key: "saas",
      name: "Software (SaaS)",
      description: "Subscription software companies.",
      agents: [{ type: "sales", name: "Sales Agent" }],
      workflows: [{ name: "Churn risk review", description: "Find at-risk accounts.", steps: 2 }],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/ai/catalog")) return Response.json(CATALOG);
      if (url.endsWith("/agents/industry-packs")) return Response.json([pack]);
      if (url.endsWith("/agents/industry-packs/saas/apply") && init?.method === "POST") {
        return Response.json({
          agents_created: ["Sales Agent"],
          agents_reused: [],
          workflows_created: ["Churn risk review"],
          workflows_skipped: [],
        });
      }
      return Response.json([]);
    });
    renderInOrg(<AgentsView />);

    expect(await screen.findByText("Sales Agent")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Add the Software (SaaS) pack" }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Software (SaaS): Added 1 agent, added 1 workflow.",
    );
    expect(fetchSpy.mock.calls.some((c) => String(c[0]).endsWith("/saas/apply"))).toBe(true);
  });

  it("hides configuration actions from members", async () => {
    routeFetch({ "/ai/catalog": CATALOG, "/agents": [] });
    renderInOrg(<AgentsView />, "member");

    expect(await screen.findByText(/An admin or owner can add agents/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add Research Agent/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /pack$/ })).not.toBeInTheDocument();
  });
});

describe("AgentTestPanel", () => {
  it("refuses to fake a run when no provider is connected", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderInOrg(<AgentTestPanel agent={AGENT} provider={notConfigured} canRun />);

    expect(screen.getByText("Connect an AI provider to run test runs")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /run test/i })).not.toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("renders model output as plain text, with usage", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      Response.json({
        output: "<img src=x onerror=alert(1)> **Findings**",
        stop_reason: "end_turn",
        agent_version: 1,
        requested_model_id: "claude-opus-5-5",
        model_id: "claude-opus-5-5",
        fallback_used: false,
        refusal_category: null,
        usage: {
          input_tokens: 1200,
          output_tokens: 80,
          cache_read_input_tokens: 0,
          cache_creation_input_tokens: 0,
        },
        estimated_cost_usd: 0.0064,
        latency_ms: 2300,
        warnings: [],
      }),
    );
    const { container } = renderInOrg(
      <AgentTestPanel agent={AGENT} provider={configured} canRun />,
    );

    await userEvent.type(screen.getByLabelText("Test prompt"), "What changed?");
    await userEvent.click(screen.getByRole("button", { name: /run test/i }));

    expect(await screen.findByText(/onerror=alert/)).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText("1,200 in · 80 out")).toBeInTheDocument();
    expect(screen.getByText("$0.0064")).toBeInTheDocument();
  });
});

describe("AgentConfigForm", () => {
  it("states that temperature is unsupported and saves a new version", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        Response.json({ ...AGENT, current_version: 2, config: { ...AGENT.config, version: 2 } }),
      );
    renderInOrg(<AgentConfigForm agent={AGENT} catalog={CATALOG} readOnly={false} />);

    expect(screen.getByText(/Not supported by Claude Opus 5\.5/)).toBeInTheDocument();
    const save = screen.getByRole("button", { name: "Save as version 2" });
    expect(save).toBeDisabled();

    await userEvent.click(screen.getByRole("radio", { name: "max" }));
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(save);

    await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(url).toBe(`/api/v1/agents/${AGENT_ID}/versions`);
    const body = JSON.parse(String(init?.body));
    expect(body.config.effort).toBe("max");
    expect(body.config.tools).toEqual(["web.search"]);
    expect(await screen.findByText(/Saved version 2/)).toBeInTheDocument();
  });

  it("is read-only for members", () => {
    renderInOrg(<AgentConfigForm agent={AGENT} catalog={CATALOG} readOnly />, "member");
    expect(screen.getByLabelText("Instructions")).toBeDisabled();
    expect(screen.queryByRole("button", { name: /Save as version/ })).not.toBeInTheDocument();
  });
});
