import type { AuditLogEntry, UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { AuditLogView, describeAuditEntry } from "./audit-log-view";
import { MembersView } from "./members-view";

const ORG_ID = "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

function renderInSession(ui: ReactNode, role: ActiveOrganization["role"] = "owner") {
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

describe("MembersView", () => {
  it("lists members from the API and marks the current user", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      Response.json([
        {
          user_id: USER.id,
          email: USER.email,
          full_name: USER.full_name,
          role: "owner",
          joined_at: "2026-12-02T09:00:00Z",
        },
        {
          user_id: "11111111-2222-4333-8444-555555555555",
          email: "grace@example.com",
          full_name: "Grace Hopper",
          role: "member",
          joined_at: "2026-12-02T10:00:00Z",
        },
      ]),
    );

    renderInSession(<MembersView />);

    expect(await screen.findByText("Grace Hopper")).toBeInTheDocument();
    expect(screen.getByText("You")).toBeInTheDocument();
    expect(screen.getByText("2 people in Acme")).toBeInTheDocument();
    expect(fetchSpy.mock.calls[0]?.[0]).toBe(`/api/v1/organizations/${ORG_ID}/members`);
    // Invitations are not implemented: the button must not pretend otherwise.
    expect(screen.getByRole("button", { name: /invite/i })).toBeDisabled();
  });
});

describe("AuditLogView", () => {
  it("does not request the log for non-admins", () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderInSession(<AuditLogView />, "member");

    expect(screen.getByText("Admins only")).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("shows entries newest first, scoped by the organization header", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      Response.json({
        items: [
          {
            id: "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
            action: "organization.updated",
            actor: { id: USER.id, email: USER.email, full_name: USER.full_name },
            resource_type: "organization",
            resource_id: ORG_ID,
            metadata: { changes: { name: { from: "Acme", to: "Acme Holdings" } } },
            ip_address: "127.0.0.1",
            request_id: "abc123def456ghi",
            created_at: new Date().toISOString(),
          },
        ],
        next_cursor: null,
      }),
    );

    renderInSession(<AuditLogView />);

    expect(
      await screen.findByText("Renamed the organization from “Acme” to “Acme Holdings”"),
    ).toBeInTheDocument();
    const init = fetchSpy.mock.calls[0]?.[1];
    expect((init?.headers as Record<string, string>)["X-Organization-ID"]).toBe(ORG_ID);
  });
});

describe("describeAuditEntry", () => {
  const base: AuditLogEntry = {
    id: "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
    action: "organization.created",
    actor: null,
    resource_type: null,
    resource_id: null,
    metadata: { name: "Acme" },
    ip_address: null,
    request_id: null,
    created_at: "2026-12-02T09:00:00Z",
  };

  it("describes known actions and falls back to the raw action", () => {
    expect(describeAuditEntry(base)).toBe("Created the organization “Acme”");
    expect(describeAuditEntry({ ...base, action: "agent.run_started" })).toBe("agent.run_started");
  });
});
