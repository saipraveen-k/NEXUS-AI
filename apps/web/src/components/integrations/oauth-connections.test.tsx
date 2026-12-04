import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { OAuthConnections } from "./oauth-connections";

let search = new URLSearchParams();
vi.mock("next/navigation", () => ({ useSearchParams: () => search }));

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

const BASE = { category: "x", description: "d", connected_count: 0, oauth: true };
const GOOGLE_CONNECTED = {
  ...BASE,
  key: "google_workspace",
  name: "Google Workspace",
  status: "connected",
  detail: "Connected as ops@acme.example.",
  account_name: "ops@acme.example",
  scopes: ["https://www.googleapis.com/auth/gmail.send", "chat:unknown"],
  connected_at: "2026-12-04T09:00:00Z",
};
const SLACK_AVAILABLE = {
  ...BASE,
  key: "slack",
  name: "Slack",
  status: "available",
  detail: "Ready to connect.",
  account_name: null,
  scopes: [],
  connected_at: null,
};
const WEBHOOKS = {
  ...BASE,
  key: "webhooks",
  name: "Webhooks",
  status: "available",
  detail: "Ready.",
  oauth: false,
};

const QUICKBOOKS_CONNECTED = {
  ...BASE,
  key: "quickbooks",
  name: "QuickBooks Online",
  status: "connected",
  detail: "Connected as Acme Books.",
  account_name: "Acme Books",
  scopes: ["com.intuit.quickbooks.accounting"],
  connected_at: "2026-12-04T09:00:00Z",
};
const RUN = {
  id: "9a1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  provider: "quickbooks",
  status: "succeeded",
  params: { start: "2026-11-01", end: "2026-11-30" },
  stats: { imported: 3, already_imported: 0, skipped_refunds: 1, truncated: false },
  error: null,
  started_by: "Ada Lovelace",
  started_at: "2026-12-04T09:00:00Z",
  finished_at: "2026-12-04T09:00:02Z",
  duration_seconds: 2,
};

function mockApi(items: unknown[], connect: unknown = null, runs: unknown[] = []) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = String(input);
    if (init?.method === "POST" && url.endsWith("/connect")) {
      return Promise.resolve(Response.json(connect));
    }
    if (init?.method === "POST" && url.endsWith("/sync")) {
      return Promise.resolve(Response.json(RUN));
    }
    if (url.endsWith("/syncs")) return Promise.resolve(Response.json(runs));
    return Promise.resolve(Response.json(items));
  });
}

function renderAs(role: ActiveOrganization["role"], ui: ReactNode = <OAuthConnections />) {
  const organization: ActiveOrganization = {
    id: "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d",
    name: "Acme",
    slug: "acme",
    role,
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

const assign = vi.fn();
const originalLocation = window.location;

beforeEach(() => {
  search = new URLSearchParams();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: { ...originalLocation, assign },
  });
});

afterEach(() => {
  vi.restoreAllMocks();
  assign.mockReset();
  Object.defineProperty(window, "location", { configurable: true, value: originalLocation });
});

describe("OAuthConnections", () => {
  it("shows the connected account with its permissions in plain words", async () => {
    mockApi([GOOGLE_CONNECTED, SLACK_AVAILABLE, WEBHOOKS]);
    renderAs("admin");
    const google = (await screen.findByText("Google Workspace")).closest("[data-slot=card]")!;
    expect(within(google as HTMLElement).getByText("ops@acme.example")).toBeInTheDocument();
    const permissions = within(google as HTMLElement).getByRole("list", {
      name: "Granted permissions",
    });
    expect(permissions).toHaveTextContent("Send Gmail (approval required)");
    expect(permissions).toHaveTextContent("chat:unknown");
    expect(within(google as HTMLElement).getByRole("button", { name: /Reconnect/ })).toBeEnabled();
    expect(screen.queryByText("Webhooks")).not.toBeInTheDocument(); // not an OAuth integration
  });

  it("sends the admin to the provider, but only to a known https host", async () => {
    mockApi([SLACK_AVAILABLE], { authorize_url: "https://slack.com/oauth/v2/authorize?state=s" });
    renderAs("admin");
    await userEvent.click(await screen.findByRole("button", { name: "Connect Slack" }));
    await vi.waitFor(() =>
      expect(assign).toHaveBeenCalledWith("https://slack.com/oauth/v2/authorize?state=s"),
    );

    vi.restoreAllMocks();
    assign.mockReset();
    mockApi([SLACK_AVAILABLE], { authorize_url: "https://evil.example/oauth" });
    renderAs("admin");
    const buttons = await screen.findAllByRole("button", { name: "Connect Slack" });
    await userEvent.click(buttons[buttons.length - 1]!);
    expect(await screen.findByText(/Unexpected authorization host|response/i)).toBeInTheDocument();
    expect(assign).not.toHaveBeenCalled();
  });

  it("is honest about setup and leaves controls to admins", async () => {
    mockApi([
      {
        ...SLACK_AVAILABLE,
        key: "google_workspace",
        name: "Google Workspace",
        status: "not_configured",
        detail: "Register an OAuth app with Google Workspace … set GOOGLE_OAUTH_CLIENT_ID.",
      },
      SLACK_AVAILABLE,
    ]);
    renderAs("member");
    expect(await screen.findByText(/GOOGLE_OAUTH_CLIENT_ID/)).toBeInTheDocument();
    expect(screen.getByText("Not configured")).toBeInTheDocument();
    expect(screen.getByText("An admin can connect this.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("explains the callback's result", async () => {
    search = new URLSearchParams({ provider: "slack", error: "denied" });
    mockApi([SLACK_AVAILABLE]);
    renderAs("admin");
    expect(await screen.findByText(/Permission wasn't granted/)).toBeInTheDocument();

    search = new URLSearchParams({ connected: "slack" });
    renderAs("admin");
    expect(await screen.findByText("Slack is connected.")).toBeInTheDocument();
  });

  it("lets an admin import a QuickBooks period and shows what the run did", async () => {
    const fetchMock = mockApi([QUICKBOOKS_CONNECTED], null, [
      {
        ...RUN,
        id: "1b1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
        status: "failed",
        stats: {},
        error: "QuickBooks answered HTTP 500.",
      },
    ]);
    renderAs("admin");
    const history = await screen.findByRole("list", { name: "Recent imports" });
    expect(history).toHaveTextContent("Import failed");
    expect(history).toHaveTextContent("Nothing from this run was saved.");

    const from = screen.getByLabelText("From");
    await userEvent.clear(from);
    await userEvent.type(from, "2026-11-01");
    const to = screen.getByLabelText("To");
    await userEvent.clear(to);
    await userEvent.type(to, "2026-11-30");
    await userEvent.click(screen.getByRole("button", { name: "Import from QuickBooks Online" }));
    await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/quickbooks/sync"));
      expect(call?.[1]?.body).toBe(JSON.stringify({ start: "2026-11-01", end: "2026-11-30" }));
    });
  });

  it("shows members the import history but not the import controls", async () => {
    mockApi([QUICKBOOKS_CONNECTED], null, [RUN]);
    renderAs("member");
    const history = await screen.findByRole("list", { name: "Recent imports" });
    expect(history).toHaveTextContent("by Ada Lovelace");
    expect(history).toHaveTextContent("Transactions added3");
    expect(history).toHaveTextContent("Refunds and credits skipped1");
    expect(history).not.toHaveTextContent("Transactions already imported");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("connects Microsoft 365 through Microsoft's sign-in page", async () => {
    const url = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?state=s";
    mockApi([{ ...SLACK_AVAILABLE, key: "microsoft_365", name: "Microsoft 365" }], {
      authorize_url: url,
    });
    renderAs("admin");
    expect(await screen.findByText(/search and read Outlook mail/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Connect Microsoft 365" }));
    await vi.waitFor(() => expect(assign).toHaveBeenCalledWith(url));
  });
});
