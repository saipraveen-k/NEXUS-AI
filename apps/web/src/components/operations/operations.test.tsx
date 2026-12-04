import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { OperationsView } from "./operations-view";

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
const WF = "11111111-1111-4111-8111-111111111111";
const T = "2026-12-04T09:00:00Z";

const EMPTY = {
  days: 30,
  since: "2026-11-04T09:00:00Z",
  generated_at: T,
  today: "2026-12-04",
  tasks: {
    created: 0,
    succeeded: 0,
    failed: 0,
    cancelled: 0,
    queued: 0,
    running: 0,
    stalled: 0,
    oldest_queued_seconds: null,
    success_rate_bps: null,
    median_wait_seconds: null,
    median_run_seconds: null,
    failures_by_error: [],
  },
  approvals: {
    pending: 0,
    oldest_pending_seconds: null,
    expiring_within_24h: 0,
    decided: 0,
    median_decision_seconds: null,
    expired: 0,
    by_tool: [],
  },
  workflows: [],
  steps: [],
  backlog: [
    {
      key: "invoices_overdue",
      label: "Sent invoices past their due date",
      count: 0,
      oldest: null,
      href: "/intelligence/finance",
    },
  ],
  findings: [],
};

const BUSY = {
  ...EMPTY,
  tasks: {
    ...EMPTY.tasks,
    created: 3,
    succeeded: 2,
    failed: 1,
    success_rate_bps: 6_666,
    median_wait_seconds: 10,
    median_run_seconds: 40,
    stalled: 1,
  },
  workflows: [
    {
      id: WF,
      name: "Daily report",
      status: "active",
      trigger_type: "schedule",
      schedule_interval_minutes: 60,
      next_run_at: "2026-12-04T08:00:00Z",
      schedule_late: true,
      runs: 2,
      succeeded: 1,
      failed: 1,
      cancelled: 0,
      running: 0,
      success_rate_bps: 5_000,
      median_duration_seconds: 630,
      last_run_at: T,
      last_run_status: "failed",
      top_error: { error_code: "step_failed", count: 1 },
    },
  ],
  steps: [
    {
      workflow_id: WF,
      workflow_name: "Daily report",
      step_index: 0,
      step_name: "Collect",
      tasks: 2,
      failed: 1,
      median_wait_seconds: 20,
      median_run_seconds: 30,
    },
    {
      workflow_id: WF,
      workflow_name: "Daily report",
      step_index: 1,
      step_name: "Report",
      tasks: 1,
      failed: 0,
      median_wait_seconds: 4,
      median_run_seconds: 600,
    },
  ],
  backlog: [{ ...EMPTY.backlog[0], count: 2, oldest: "2026-11-20" }],
  findings: [
    {
      severity: "critical",
      code: "schedule_late",
      title: "“Daily report” missed its scheduled run",
      evidence: "It was due at 2026-12-04T08:00 and hasn't started.",
      href: "/workflows",
    },
    {
      severity: "info",
      code: "step_bottleneck",
      title: "“Report” is the slowest step of “Daily report”",
      evidence: "Median 10 min (waiting plus running) over 3 runs.",
      href: "/workflows",
    },
  ],
};

function mockApi(handler: (url: URL) => unknown) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = new URL(String(input), "http://x");
    return Promise.resolve(Response.json(handler(url)));
  });
}

function renderInSession(ui: ReactNode) {
  const organization: ActiveOrganization = {
    id: ORG_ID,
    name: "Acme",
    slug: "acme",
    role: "viewer",
  };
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

describe("OperationsView", () => {
  it("shows dashes, not zeros, when there is nothing to measure", async () => {
    mockApi(() => EMPTY);
    renderInSession(<OperationsView />);
    expect(await screen.findByText(/No checks were triggered/)).toBeInTheDocument();
    const rate = screen.getByText("Task success rate").parentElement!;
    expect(within(rate).getByText("—")).toBeInTheDocument();
    expect(within(rate).queryByText(/0\.00%/)).not.toBeInTheDocument();
    expect(screen.getByText(/No workflows yet/)).toBeInTheDocument();
    expect(screen.queryByText("Time per step")).not.toBeInTheDocument();
  });

  it("lists findings with their evidence, critical first, and exact rates", async () => {
    mockApi(() => BUSY);
    renderInSession(<OperationsView />);
    const findings = (await screen.findByText("Findings")).closest("div")!.parentElement!;
    const items = within(findings).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Critical");
    expect(items[0]).toHaveTextContent("hasn't started");
    expect(items[1]).toHaveTextContent("Note");
    expect(screen.getByText(/not AI guesses/)).toBeInTheDocument();

    expect(screen.getByText("66.66%")).toBeInTheDocument(); // truncated, never rounded up
    expect(screen.getByText("50.00%")).toBeInTheDocument();
    expect(screen.getByText("Late")).toBeInTheDocument();
    expect(screen.getByText("Most common error: step_failed (1)")).toBeInTheDocument();
    expect(screen.getByText("10 min")).toBeInTheDocument(); // the Report step's run time
    const backlogLink = screen.getByRole("link", { name: /Sent invoices past their due date/ });
    expect(backlogLink).toHaveAttribute("href", "/intelligence/finance");
    expect(backlogLink).toHaveTextContent("2");
  });

  it("asks for the chosen period", async () => {
    const fetchSpy = mockApi(() => EMPTY);
    renderInSession(<OperationsView />);
    await screen.findByText(/No checks were triggered/);
    await userEvent.selectOptions(screen.getByRole("combobox"), "7");
    await screen.findByText(/No checks were triggered/);
    const urls = fetchSpy.mock.calls.map(([input]) => String(input));
    expect(urls.some((u) => u.includes("/operations/overview?days=30"))).toBe(true);
    expect(urls.some((u) => u.includes("/operations/overview?days=7"))).toBe(true);
  });
});
