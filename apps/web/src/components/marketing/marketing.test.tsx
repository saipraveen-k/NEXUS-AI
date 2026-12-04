import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import { calendarInstant, monthGrid } from "./calendar-tab";
import { MarketingView } from "./marketing-view";
import { fromLocalInput, toLocalInput } from "./shared";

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
const PERSON = { id: USER.id, full_name: USER.full_name };
const T = "2026-12-02T09:00:00Z";
const HASH = "ab".repeat(32);
const EMPTY_TOTALS = {
  entries: 0,
  impressions: null,
  clicks: null,
  conversions: null,
  click_through_bps: null,
  spend: [],
};

const CAMPAIGN = {
  id: "11111111-1111-4111-8111-111111111111",
  name: "Winter launch",
  objective: "Announce the product",
  status: "active",
  start_on: "2026-12-01",
  end_on: "2026-12-31",
  budget_minor: 250_000,
  currency: "USD",
  owner: PERSON,
  content_counts: { in_review: 1 },
  results: EMPTY_TOTALS,
  created_at: T,
  updated_at: T,
};

function content(id: string, extra: Record<string, unknown>) {
  return {
    id,
    campaign: { id: CAMPAIGN.id, name: CAMPAIGN.name },
    channel: "linkedin",
    title: "Launch post",
    body: "We're live.",
    status: "draft",
    content_hash: HASH,
    approved_by: null,
    approved_at: null,
    approval_outdated: false,
    review_note: null,
    scheduled_for: null,
    published_at: null,
    published_url: null,
    agent_name: null,
    created_by: PERSON,
    created_at: T,
    updated_at: T,
    ...extra,
  };
}

const IN_REVIEW = content("22222222-2222-4222-8222-222222222222", {
  status: "in_review",
  agent_name: "Marketing Agent",
});
const APPROVED = content("33333333-3333-4333-8333-333333333333", {
  title: "Approved post",
  status: "approved",
  approved_by: PERSON,
  approved_at: T,
});
const PUBLISHED = content("44444444-4444-4444-8444-444444444444", {
  title: "Published post",
  status: "published",
  approved_by: PERSON,
  approved_at: T,
  published_at: T,
  published_url: "https://www.linkedin.com/posts/1",
});

const detail = (item: Record<string, unknown>, extra: Record<string, unknown> = {}) => ({
  ...item,
  results: [],
  totals: EMPTY_TOTALS,
  ...extra,
});

type Handler = (url: URL, init?: RequestInit) => unknown;

function mockApi(overrides: Record<string, unknown | Handler> = {}) {
  const routes: Record<string, unknown | Handler> = {
    "/marketing/overview": {
      campaigns_by_status: { active: 1 },
      content_by_status: { in_review: 1, approved: 1, published: 1 },
      awaiting_review: 1,
      scheduled_next_7_days: 0,
      published_last_30_days: 1,
      results: {
        entries: 2,
        impressions: 1_000,
        clicks: 37,
        conversions: null,
        click_through_bps: 370,
        spend: [{ currency: "USD", amount_minor: 12_000 }],
      },
    },
    "/marketing/campaigns": [CAMPAIGN],
    "/marketing/content": [IN_REVIEW, APPROVED, PUBLISHED],
    [`/marketing/content/${IN_REVIEW.id}`]: detail(IN_REVIEW),
    [`/marketing/content/${APPROVED.id}`]: detail(APPROVED),
    [`/marketing/content/${PUBLISHED.id}`]: detail(PUBLISHED),
    ...overrides,
  };
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = new URL(String(input), "http://x");
    const path = url.pathname.replace("/api/v1", "");
    if (path in routes) {
      const route = routes[path];
      const body = typeof route === "function" ? (route as Handler)(url, init) : route;
      if (body instanceof Response) return Promise.resolve(body);
      return Promise.resolve(Response.json(body));
    }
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

async function openContent(title: string) {
  await userEvent.click(screen.getByRole("tab", { name: /content/i }));
  await userEvent.click(await screen.findByRole("button", { name: title }));
  return screen.findByRole("dialog");
}

afterEach(() => vi.restoreAllMocks());

describe("calendar helpers", () => {
  it("builds Monday-first weeks covering the month", () => {
    const days = monthGrid(2026, 11); // December 2026 starts on a Tuesday
    expect(days.length % 7).toBe(0);
    expect(days[0]).toEqual(new Date(2026, 10, 30));
    expect(days[1]).toEqual(new Date(2026, 11, 1));
    expect(days.at(-1)).toEqual(new Date(2027, 0, 3));
  });

  it("places content by publication, else by schedule", () => {
    expect(calendarInstant(PUBLISHED as never)).toBe(T);
    expect(calendarInstant({ ...APPROVED, scheduled_for: "2026-12-09T10:00:00Z" } as never)).toBe(
      "2026-12-09T10:00:00Z",
    );
    expect(calendarInstant(APPROVED as never)).toBeNull();
  });

  it("round-trips datetime-local values through the browser's zone", () => {
    const local = toLocalInput(new Date(2026, 11, 9, 14, 30));
    expect(local).toBe("2026-12-09T14:30");
    expect(new Date(fromLocalInput(local)!)).toEqual(new Date(2026, 11, 9, 14, 30));
    expect(fromLocalInput("tomorrow")).toBeNull();
  });
});

describe("MarketingView", () => {
  it("shows recorded results with unrecorded measures blank, not zero", async () => {
    mockApi();
    renderInSession(<MarketingView />);
    expect(await screen.findByText("Recorded results")).toBeInTheDocument();
    expect(screen.getByText("3.70%")).toBeInTheDocument();
    expect(screen.getByText("$120.00")).toBeInTheDocument();
    const conversions = screen.getByText("Conversions").parentElement!;
    expect(within(conversions).getByText("—")).toBeInTheDocument();
    expect(screen.getByText(/doesn't connect to ad or social platforms/i)).toBeInTheDocument();
  });

  it("explains an empty workspace instead of showing zeros", async () => {
    mockApi({
      "/marketing/overview": {
        campaigns_by_status: {},
        content_by_status: {},
        awaiting_review: 0,
        scheduled_next_7_days: 0,
        published_last_30_days: 0,
        results: EMPTY_TOTALS,
      },
    });
    renderInSession(<MarketingView />);
    expect(await screen.findByText("No campaigns or content yet")).toBeInTheDocument();
    expect(screen.getByText(/doesn't post on your behalf/i)).toBeInTheDocument();
  });

  it("labels AI drafts and approves the exact text the admin saw", async () => {
    const reviews: unknown[] = [];
    mockApi({
      [`/marketing/content/${IN_REVIEW.id}/review`]: (_url: URL, init?: RequestInit) => {
        reviews.push(JSON.parse(String(init?.body)));
        return { ...APPROVED, id: IN_REVIEW.id };
      },
    });
    renderInSession(<MarketingView />);
    const dialog = await openContent("Launch post");
    expect(within(dialog).getByText(/AI draft · Marketing Agent/)).toBeInTheDocument();

    await userEvent.click(within(dialog).getByRole("button", { name: "Review" }));
    // Sending back needs a reason.
    expect(within(dialog).getByRole("button", { name: "Send back" })).toBeDisabled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Approve this text" }));
    expect(reviews).toEqual([{ approve: true, content_hash: HASH, note: "" }]);
  });

  it("does not offer review to members", async () => {
    mockApi();
    renderInSession(<MarketingView />, "member");
    const dialog = await openContent("Launch post");
    expect(within(dialog).queryByRole("button", { name: "Review" })).not.toBeInTheDocument();
    expect(within(dialog).getByText(/Waiting for an admin/)).toBeInTheDocument();
  });

  it("warns that editing approved content needs a new approval", async () => {
    mockApi();
    renderInSession(<MarketingView />);
    const dialog = await openContent("Approved post");
    expect(within(dialog).getByText(/for exactly this text/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: /edit/i }));
    const body = await screen.findByLabelText("Text");
    expect(screen.queryByText(/Saving these changes returns it to draft/)).not.toBeInTheDocument();
    await userEvent.type(body, " Updated.");
    expect(screen.getByText(/Saving these changes returns it to draft/)).toBeInTheDocument();
  });

  it("checks recorded results before sending them", async () => {
    const posts: unknown[] = [];
    mockApi({
      [`/marketing/content/${PUBLISHED.id}/results`]: (_url: URL, init?: RequestInit) => {
        posts.push(JSON.parse(String(init?.body)));
        return detail(PUBLISHED);
      },
    });
    renderInSession(<MarketingView />);
    const dialog = await openContent("Published post");
    expect(within(dialog).getByRole("link", { name: /linkedin\.com/ })).toHaveAttribute(
      "rel",
      expect.stringContaining("noopener"),
    );
    await userEvent.click(within(dialog).getByRole("button", { name: /record results/i }));

    await userEvent.type(within(dialog).getByLabelText("Impressions"), "100");
    await userEvent.type(within(dialog).getByLabelText("Clicks"), "250");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save results" }));
    expect(within(dialog).getByText("Clicks can't exceed impressions.")).toBeInTheDocument();
    expect(within(dialog).getByText(/Where these figures come from/)).toBeInTheDocument();
    expect(posts).toEqual([]);

    await userEvent.clear(within(dialog).getByLabelText("Clicks"));
    await userEvent.type(within(dialog).getByLabelText("Clicks"), "12");
    await userEvent.type(within(dialog).getByLabelText("Source"), "LinkedIn analytics");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save results" }));
    expect(posts).toHaveLength(1);
    expect(posts[0]).toMatchObject({
      impressions: 100,
      clicks: 12,
      conversions: null,
      spend_minor: null,
      source: "LinkedIn analytics",
    });
  });

  it("puts scheduled content on its day in the calendar", async () => {
    const now = new Date();
    const when = new Date(now.getFullYear(), now.getMonth(), 15, 10, 0);
    const scheduled = { ...APPROVED, status: "scheduled", scheduled_for: when.toISOString() };
    mockApi({ "/marketing/content": [scheduled] });
    renderInSession(<MarketingView />);
    await userEvent.click(await screen.findByRole("tab", { name: /calendar/i }));
    const item = await screen.findByRole("button", { name: "Approved post" });
    const cell = item.closest('[role="cell"]')!;
    expect(within(cell as HTMLElement).getByText("15")).toBeInTheDocument();
  });
});
