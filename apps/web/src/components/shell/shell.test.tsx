import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { THEME_STORAGE_KEY } from "@/components/providers/providers";
import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { ThemeSegmented } from "./theme-toggle";
import { Topbar } from "./topbar";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada Lovelace",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const ORG: ActiveOrganization = {
  id: "0b5d3c2a-1f4e-4a6b-8c9d-2e3f4a5b6c7d",
  name: "Bean Street",
  slug: "bean-street",
  role: "owner",
};

function renderShell(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <ThemeProvider
      attribute="class"
      defaultTheme="dark"
      themes={["dark", "light"]}
      enableSystem
      storageKey={THEME_STORAGE_KEY}
    >
      <QueryClientProvider client={client}>
        <TooltipProvider>
          <SessionProvider value={{ user: USER, organization: ORG }}>{ui}</SessionProvider>
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>,
  );
}

function json(body: unknown) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

const APPROVAL = {
  id: "11111111-2222-4333-8444-555555555555",
  task_id: null,
  run_id: null,
  agent_id: null,
  agent_name: "Customer Success Agent",
  requested_by: null,
  tool_name: "crm.set_follow_up",
  level: 1,
  risk: "internal",
  title: "Set follow-up for Maya Chen",
  context: null,
  payload: { due_on: "2026-12-18" },
  payload_hash: "a".repeat(64),
  status: "pending",
  expires_at: "2026-12-13T09:00:00Z",
  decided_by: null,
  decided_at: null,
  decision_note: null,
  executed_at: null,
  execution_result: null,
  execution_error: null,
  created_at: "2026-12-12T09:00:00Z",
};

function mockApi(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = String(input);
    const key = Object.keys(routes).find((path) => url.includes(path));
    return key ? json(routes[key]) : new Response("{}", { status: 404 });
  });
}

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("ThemeSegmented", () => {
  it("offers light, dark and system, and applies the choice without a reload", async () => {
    renderShell(<ThemeSegmented />);
    expect(screen.getAllByRole("radio").map((r) => r.textContent)).toEqual([
      "Light",
      "Dark",
      "System",
    ]);
    await waitFor(() =>
      expect(screen.getByRole("radio", { name: "Dark" })).toHaveAttribute("aria-checked", "true"),
    );

    await userEvent.click(screen.getByRole("radio", { name: "Light" }));
    await waitFor(() => expect(document.documentElement).toHaveClass("light"));
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");

    await userEvent.click(screen.getByRole("radio", { name: "System" }));
    await waitFor(() => expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("system"));
    expect(screen.getByRole("radio", { name: "System" })).toHaveAttribute("aria-checked", "true");
  });
});

describe("Topbar", () => {
  it("shows the real number of pending approvals and lists them", async () => {
    mockApi({
      "/approvals/counts": { pending: 1 },
      "/approvals?status=pending": [APPROVAL],
      "/tasks/stats": { queued: 0, running: 0, succeeded: 3, failed: 0, cancelled: 0 },
    });
    renderShell(<Topbar onOpenMobileNav={vi.fn()} onOpenCommandPalette={vi.fn()} />);

    const bell = await screen.findByRole("button", { name: /1 approval waiting/i });
    await userEvent.click(bell);
    expect(await screen.findByText("Set follow-up for Maya Chen")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /review all approvals/i })).toHaveAttribute(
      "href",
      "/approvals",
    );
  });

  it("says agents are idle only when the API reports nothing running", async () => {
    mockApi({
      "/approvals/counts": { pending: 0 },
      "/tasks/stats": { queued: 1, running: 2, succeeded: 3, failed: 0, cancelled: 0 },
    });
    renderShell(<Topbar onOpenMobileNav={vi.fn()} onOpenCommandPalette={vi.fn()} />);

    expect(
      await screen.findByRole("button", { name: "Agent activity: 2 running, 1 queued" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Notifications (none)" })).toBeInTheDocument();
  });

  it("has a theme switch in the header", async () => {
    mockApi({ "/approvals/counts": { pending: 0 }, "/tasks/stats": {} });
    renderShell(<Topbar onOpenMobileNav={vi.fn()} onOpenCommandPalette={vi.fn()} />);
    expect(await screen.findByRole("button", { name: /change theme/i })).toBeInTheDocument();
  });
});
