import type { AiCatalog, Task, UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { TaskComposerForm } from "./task-composer-form";
import { TaskResponse } from "./task-response";
import { TimelineList } from "./task-timeline";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));

const ORG_ID = "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const SUPERVISOR = {
  id: "11111111-2222-4333-8444-555555555555",
  name: "Supervisor",
  description: "Plans work.",
  icon: "sparkles",
  agent_type: "supervisor",
  status: "active",
  current_version: 1,
  created_at: "2026-12-02T09:00:00Z",
  updated_at: "2026-12-02T09:00:00Z",
  model_id: "claude-opus-5-5",
  effort: "high",
  tool_count: 2,
};

function catalog(configured: boolean): AiCatalog {
  return {
    provider: {
      provider: "anthropic",
      configured,
      reachable: configured ? true : null,
      detail: configured ? "Connected." : "Not connected.",
      checked_at: null,
    },
    providers: [],
    models: [],
    tools: [],
    templates: [],
  };
}

const TASK: Task = {
  id: "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
  conversation_id: "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
  follow_up_of_id: null,
  title: "Research competitors",
  input: "Research competitors",
  status: "running",
  result: null,
  error_code: null,
  error_message: null,
  agent_id: SUPERVISOR.id,
  agent_name: "Supervisor",
  created_by: { id: USER.id, full_name: "Ada" },
  input_tokens: 0,
  output_tokens: 0,
  cancel_requested: false,
  created_at: "2026-12-02T09:00:00Z",
  started_at: "2026-12-02T09:00:01Z",
  finished_at: null,
};

function renderInOrg(ui: ReactNode, role: ActiveOrganization["role"] = "member") {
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

function mockApi(
  routes: Record<string, unknown>,
  onPost?: (url: string, body: unknown) => unknown,
) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input).replace("/api/v1", "");
    if (init?.method === "POST" && onPost) {
      return Response.json(onPost(url, JSON.parse(String(init.body ?? "null"))), { status: 202 });
    }
    const path = url.split("?")[0] ?? "";
    return path in routes
      ? Response.json(routes[path])
      : Response.json({ error: { code: "not_found", message: path } }, { status: 404 });
  });
}

describe("TaskComposerForm", () => {
  it("explains that Claude must be connected and does not submit", async () => {
    mockApi({ "/ai/catalog": catalog(false), "/agents": [SUPERVISOR] });
    renderInOrg(<TaskComposerForm onSubmitted={vi.fn()} />);

    expect(await screen.findByText(/Task execution needs an AI provider/)).toBeInTheDocument();
    expect(screen.getByLabelText(/What would you like/)).toBeDisabled();
  });

  it("tells viewers they can read but not start tasks", async () => {
    mockApi({ "/ai/catalog": catalog(true), "/agents": [SUPERVISOR] });
    renderInOrg(<TaskComposerForm onSubmitted={vi.fn()} />, "viewer");
    expect(await screen.findByText(/Viewers can read tasks/)).toBeInTheDocument();
  });

  it("submits to the Supervisor by default with Ctrl+Enter", async () => {
    const onSubmitted = vi.fn();
    const posts: unknown[] = [];
    mockApi({ "/ai/catalog": catalog(true), "/agents": [SUPERVISOR] }, (_url, body) => {
      posts.push(body);
      return { ...TASK, status: "queued" };
    });
    renderInOrg(<TaskComposerForm onSubmitted={onSubmitted} />);

    const input = await screen.findByLabelText(/What would you like/);
    await waitFor(() => expect(input).toBeEnabled());
    await userEvent.type(input, "Research competitors");
    await userEvent.keyboard("{Control>}{Enter}{/Control}");

    await waitFor(() => expect(onSubmitted).toHaveBeenCalled());
    expect(posts).toEqual([{ input: "Research competitors" }]);
  });
});

describe("TaskResponse", () => {
  it("lets the creator stop a running task", async () => {
    const posts: string[] = [];
    mockApi(
      { [`/tasks/${TASK.id}`]: { ...TASK, runs: [] }, [`/tasks/${TASK.id}/timeline`]: [] },
      (url) => {
        posts.push(url);
        return { ...TASK, cancel_requested: true };
      },
    );
    renderInOrg(<TaskResponse task={TASK} />);

    await userEvent.click(screen.getByRole("button", { name: /stop/i }));
    await waitFor(() => expect(posts).toEqual([`/tasks/${TASK.id}/cancel`]));
  });

  it("renders results as plain text and lists delegated agents", async () => {
    const done: Task = {
      ...TASK,
      status: "succeeded",
      result: "<b>Findings</b>: A, B",
      finished_at: "2026-12-02T09:00:09Z",
    };
    const run = (name: string, depth: number) => ({
      id: crypto.randomUUID(),
      task_id: TASK.id,
      parent_run_id: null,
      agent_id: null,
      agent_name: name,
      agent_version: 1,
      depth,
      status: "succeeded",
      model_id: "claude-opus-5-5",
      input: "x",
      output: "y",
      stop_reason: "end_turn",
      steps: 1,
      input_tokens: 10,
      output_tokens: 1,
      cache_read_input_tokens: 0,
      cache_creation_input_tokens: 0,
      error_code: null,
      error_message: null,
      started_at: "2026-12-02T09:00:01Z",
      finished_at: "2026-12-02T09:00:09Z",
    });
    mockApi({
      [`/tasks/${TASK.id}`]: { ...done, runs: [run("Supervisor", 0), run("Research Agent", 1)] },
    });
    const { container } = renderInOrg(<TaskResponse task={done} />);

    expect(await screen.findByText("Research Agent")).toBeInTheDocument();
    expect(screen.getByText("<b>Findings</b>: A, B")).toBeInTheDocument();
    expect(container.querySelector("b")).toBeNull();
    expect(screen.queryByRole("button", { name: /stop/i })).not.toBeInTheDocument();
  });
});

describe("TimelineList", () => {
  it("shows events with relative timing", () => {
    render(
      <TimelineList
        active={false}
        events={[
          {
            seq: 1,
            run_id: null,
            type: "task.started",
            message: "Supervisor picked up the task",
            data: {},
            created_at: "2026-12-02T09:00:00Z",
          },
          {
            seq: 2,
            run_id: null,
            type: "approval.required",
            message: "Send email needs human approval and was not performed.",
            data: {},
            created_at: "2026-12-02T09:00:02.5Z",
          },
        ]}
      />,
    );
    expect(screen.getByText("Supervisor picked up the task")).toBeInTheDocument();
    expect(screen.getByText(/needs human approval/)).toBeInTheDocument();
    expect(screen.getByText("+2.5s")).toBeInTheDocument();
  });
});
