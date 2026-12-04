import type { Approval, UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";

import { ApprovalCard } from "./approval-card";

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

const APPROVAL: Approval = {
  id: "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
  task_id: null,
  run_id: null,
  agent_id: null,
  agent_name: "Messenger",
  requested_by: "Ada",
  tool_name: "webhook.send",
  level: 2,
  risk: "high",
  title: 'Send "Launch" to webhook team',
  context: "Tell the team we launched.",
  payload: { endpoint: "team", subject: "Launch", message: "We launched today." },
  payload_hash: "a".repeat(64),
  status: "pending",
  expires_at: "2099-01-01T00:00:00Z",
  decided_by: null,
  decided_at: null,
  decision_note: null,
  executed_at: null,
  execution_result: null,
  execution_error: null,
  created_at: "2026-12-02T09:00:00Z",
};

function renderCard(ui: ReactNode, role: ActiveOrganization["role"]) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const organization: ActiveOrganization = {
    id: "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d",
    name: "Acme",
    slug: "acme",
    role,
  };
  return render(
    <QueryClientProvider client={client}>
      <SessionProvider value={{ user: USER, organization }}>{ui}</SessionProvider>
    </QueryClientProvider>,
  );
}

describe("ApprovalCard", () => {
  it("shows the exact payload and its fingerprint", () => {
    renderCard(<ApprovalCard approval={APPROVAL} />, "owner");
    expect(screen.getByText(/We launched today\./)).toBeInTheDocument();
    expect(screen.getByText("aaaaaaaaaaaa")).toBeInTheDocument();
    expect(screen.getByText("Level 2 · External")).toBeInTheDocument();
  });

  it("approves by sending the hash of the reviewed payload", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(Response.json({ ...APPROVAL, status: "executed" }));
    renderCard(<ApprovalCard approval={APPROVAL} />, "owner");

    await userEvent.type(screen.getByLabelText("Decision note"), "Ship it");
    await userEvent.click(screen.getByRole("button", { name: /approve & run/i }));

    await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(url).toBe(`/api/v1/approvals/${APPROVAL.id}/approve`);
    expect(JSON.parse(String(init?.body))).toEqual({
      payload_hash: "a".repeat(64),
      note: "Ship it",
    });
  });

  it("does not offer decisions to members", () => {
    renderCard(<ApprovalCard approval={APPROVAL} />, "member");
    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();
    expect(screen.getByText(/Only admins and owners can decide/)).toBeInTheDocument();
  });
});
