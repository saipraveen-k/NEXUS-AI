import type { AuditLogEntry, UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { AuditLogView, describeAuditEntry } from "./audit-log-view";
import { assignableRoles, MembersView } from "./members-view";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }),
}));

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

const MEMBERS = [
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
];

function mockTeamApi() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);
    if (url.endsWith("/members")) return Promise.resolve(Response.json(MEMBERS));
    if (url.endsWith("/invitations")) return Promise.resolve(Response.json([]));
    return Promise.resolve(Response.json({}, { status: 404 }));
  });
}

describe("MembersView", () => {
  it("lets owners invite and manage roles", async () => {
    const fetchSpy = mockTeamApi();
    renderInSession(<MembersView />);

    expect(await screen.findByText("Grace Hopper")).toBeInTheDocument();
    expect(screen.getByText("You")).toBeInTheDocument();
    expect(screen.getByText("2 people in Acme")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /create link/i })).toBeEnabled();
    expect(screen.getByRole("combobox", { name: "Role for Grace Hopper" })).toHaveValue("member");
    // You cannot change your own role from here.
    expect(screen.queryByRole("combobox", { name: "Role for Ada Lovelace" })).toBeNull();
    const urls = fetchSpy.mock.calls.map((call) => String(call[0]));
    expect(urls).toContain(`/api/v1/organizations/${ORG_ID}/members`);
    expect(urls).toContain(`/api/v1/organizations/${ORG_ID}/invitations`);
  });

  it("shows members read-only and never requests invitations", async () => {
    const fetchSpy = mockTeamApi();
    renderInSession(<MembersView />, "member");

    expect(await screen.findByText("Grace Hopper")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /create link/i })).toBeNull();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(fetchSpy.mock.calls.map((call) => String(call[0]))).not.toContain(
      `/api/v1/organizations/${ORG_ID}/invitations`,
    );
  });
});

describe("assignableRoles", () => {
  it("mirrors the API's owner protections", () => {
    expect(assignableRoles("owner", "owner")).toEqual(["owner", "admin", "member", "viewer"]);
    expect(assignableRoles("admin", "member")).toEqual(["admin", "member", "viewer"]);
    expect(assignableRoles("admin", "owner")).toEqual([]);
    expect(assignableRoles("member", "viewer")).toEqual([]);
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

describe("AuditLogView export", () => {
  it("downloads the CSV for the active organization", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      if (String(input).includes("/audit-logs/export")) {
        return Promise.resolve(
          new Response("created_at,action\r\n", {
            headers: {
              "content-type": "text/csv",
              "content-disposition": 'attachment; filename="audit-log-20261204.csv"',
              "x-export-truncated": "true",
            },
          }),
        );
      }
      return Promise.resolve(Response.json({ items: [], next_cursor: null }));
    });
    const createUrl = vi.fn(() => "blob:audit");
    URL.createObjectURL = createUrl;
    URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const user = userEvent.setup();
    renderInSession(<AuditLogView />);

    await user.click(await screen.findByRole("button", { name: "Export CSV" }));

    await waitFor(() => expect(click).toHaveBeenCalled());
    const call = fetchSpy.mock.calls.find(([url]) => String(url).includes("/export"));
    expect((call?.[1]?.headers as Record<string, string>)["X-Organization-ID"]).toBe(ORG_ID);
    expect(await screen.findByRole("status")).toHaveTextContent("oldest 50,000 entries");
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
