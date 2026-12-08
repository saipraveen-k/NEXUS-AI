import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { WorkflowsView } from "./workflows-view";

const ORG_ID = "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d";
const AGENT_ID = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d";
const WORKFLOW_ID = "3c2b1a0f-9e8d-4c7b-8a69-5f4e3d2c1b0a";
const RUN_ID = "9f8e7d6c-5b4a-4392-8170-6f5e4d3c2b1a";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

const AGENT = {
  id: AGENT_ID,
  name: "Analyst",
  description: "",
  icon: "bot",
  agent_type: "custom",
  status: "active",
  current_version: 1,
  created_at: "2026-12-02T09:00:00Z",
  updated_at: "2026-12-02T09:00:00Z",
  model_id: "claude-opus-5-5",
  effort: "low",
  tool_count: 0,
};

const WORKFLOW = {
  id: WORKFLOW_ID,
  name: "Pipeline review",
  description: "Hourly deal check",
  status: "active",
  trigger_type: "schedule",
  schedule_interval_minutes: 60,
  next_run_at: "2026-12-03T10:00:00Z",
  has_hook: false,
  steps: [
    {
      name: "Review",
      agent_id: AGENT_ID,
      instruction: "Review open deals.",
      condition: { kind: "always", value: null },
    },
  ],
  version: 2,
  created_by: { id: USER.id, full_name: USER.full_name },
  last_run_at: "2026-12-03T08:00:00Z",
  last_run_status: "succeeded",
  created_at: "2026-12-02T09:00:00Z",
  updated_at: "2026-12-02T09:00:00Z",
  hook_url: null,
};

const RUN = {
  id: RUN_ID,
  workflow_id: WORKFLOW_ID,
  workflow_name: "Pipeline review",
  workflow_version: 2,
  trigger: "schedule",
  status: "succeeded",
  current_step: 0,
  step_count: 1,
  run_as: { id: USER.id, full_name: USER.full_name },
  result: "All good.",
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at: "2026-12-03T08:00:00Z",
  finished_at: "2026-12-03T08:01:00Z",
};

function mockApi({
  configured = true,
  workflows = [WORKFLOW],
}: { configured?: boolean; workflows?: object[] } = {}) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = String(input);
    if (url.endsWith("/workflows") && init?.method === "POST") {
      const body = JSON.parse(String(init.body)) as object;
      return Promise.resolve(Response.json({ ...WORKFLOW, ...body }, { status: 201 }));
    }
    if (url.endsWith("/ai/catalog")) {
      return Promise.resolve(
        Response.json({
          provider: {
            provider: "anthropic",
            configured,
            reachable: null,
            detail: "",
            checked_at: null,
          },
          models: [],
          tools: [],
          templates: [],
        }),
      );
    }
    if (url.endsWith("/agents")) return Promise.resolve(Response.json([AGENT]));
    if (url.endsWith("/workflows")) return Promise.resolve(Response.json(workflows));
    if (url.includes("/workflow-runs")) return Promise.resolve(Response.json([RUN]));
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

describe("WorkflowsView", () => {
  it("shows workflows, their schedule and recent runs to admins", async () => {
    mockApi();
    renderInSession(<WorkflowsView />);

    expect(await screen.findByText("Pipeline review", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText("Every hour")).toBeInTheDocument();
    expect(screen.getByText("1 step")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /new workflow/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Pipeline review actions" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /run/i })).toBeEnabled();

    const table = await screen.findByRole("table");
    expect(within(table).getByText("Schedule")).toBeInTheDocument();
    expect(within(table).getByText("Completed")).toBeInTheDocument();
  });

  it("lets members run but not define workflows", async () => {
    mockApi();
    renderInSession(<WorkflowsView />, "member");

    expect(await screen.findByText("Pipeline review", { selector: "p" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /new workflow/i })).toBeNull();
    expect(screen.queryByRole("button", { name: "Pipeline review actions" })).toBeNull();
    expect(screen.getByRole("button", { name: /run/i })).toBeInTheDocument();
  });

  it("says honestly when no AI provider is configured and hides Run", async () => {
    mockApi({ configured: false });
    renderInSession(<WorkflowsView />);

    expect(await screen.findByText(/No AI provider is configured/)).toBeInTheDocument();
    expect(await screen.findByText("Pipeline review", { selector: "p" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^run$/i })).toBeNull();
  });

  it("validates a new workflow before saving", async () => {
    const fetchSpy = mockApi();
    const user = userEvent.setup();
    renderInSession(<WorkflowsView />);

    await user.click(await screen.findByRole("button", { name: /new workflow/i }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Trigger"), "schedule");
    await user.click(screen.getByRole("button", { name: /create workflow/i }));

    expect(await screen.findByText("Name the workflow.")).toBeInTheDocument();
    expect(screen.getByText("Choose how often it runs.")).toBeInTheDocument();
    expect(screen.getByText("Tell the agent what to do.")).toBeInTheDocument();
    const posted = fetchSpy.mock.calls.filter(
      ([url, init]) => String(url).endsWith("/workflows") && init?.method === "POST",
    );
    expect(posted).toHaveLength(0);
  });

  it("shows what an inbound trigger watches and why it can't check", async () => {
    mockApi({
      workflows: [
        {
          ...WORKFLOW,
          trigger_type: "slack",
          schedule_interval_minutes: null,
          next_run_at: null,
          trigger_config: { provider: "slack", channel_id: "C0OPS1", match: "refund" },
          last_polled_at: "2026-12-03T08:00:00Z",
          poll_error:
            "Slack refused to read the channel (not_in_channel). Add the app to the channel.",
        },
      ],
    });
    renderInSession(<WorkflowsView />);
    expect(
      await screen.findByText("New Slack message in C0OPS1 containing “refund”"),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/Add the app to the channel/);
  });

  it("creates a Slack-triggered workflow with its channel", async () => {
    const fetchSpy = mockApi();
    const user = userEvent.setup();
    renderInSession(<WorkflowsView />);

    await user.click(await screen.findByRole("button", { name: /new workflow/i }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Name"), "Support triage");
    await user.selectOptions(within(dialog).getByLabelText("Trigger"), "slack");
    await user.type(within(dialog).getByLabelText("Step name"), "Triage");
    await user.type(within(dialog).getByLabelText("Instruction"), "Sort the request.");
    await user.click(within(dialog).getByRole("button", { name: /create workflow/i }));
    expect(
      await within(dialog).findByText("Enter the Slack channel ID to watch."),
    ).toBeInTheDocument();

    await user.type(within(dialog).getByLabelText("Channel ID"), "C0OPS1");
    await user.type(within(dialog).getByLabelText("Only if it contains (optional)"), "refund");
    await user.click(within(dialog).getByRole("button", { name: /create workflow/i }));
    await vi.waitFor(() => {
      const posted = fetchSpy.mock.calls.filter(
        ([url, init]) => String(url).endsWith("/workflows") && init?.method === "POST",
      );
      expect(posted).toHaveLength(1);
      const body = JSON.parse(String(posted[0]?.[1]?.body)) as Record<string, unknown>;
      expect(body.trigger_type).toBe("slack");
      expect(body.trigger_config).toEqual({
        provider: "slack",
        channel_id: "C0OPS1",
        match: "refund",
      });
    });
  });
});
