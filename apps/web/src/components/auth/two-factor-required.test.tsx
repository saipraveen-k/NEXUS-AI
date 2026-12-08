import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ActionPolicyCard } from "@/components/modules/action-policy-card";
import { type ActiveOrganization, SessionProvider } from "@/components/providers/session-provider";

import { TwoFactorRequiredBanner } from "./two-factor-required-banner";

const ORG_ID = "0b6f5e1c-2a3d-4c5e-8f9a-1b2c3d4e5f60";
const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const ORG: ActiveOrganization = { id: ORG_ID, name: "Acme", slug: "acme", role: "owner" };

function organizationBody(requireTwoFactor: boolean) {
  return {
    id: ORG_ID,
    name: "Acme",
    slug: "acme",
    role: "owner",
    created_at: "2026-12-02T09:00:00Z",
    updated_at: "2026-12-02T09:00:00Z",
    settings: {
      auto_execute_level_1: false,
      approval_ttl_hours: 24,
      require_two_factor: requireTwoFactor,
    },
  };
}

function wrap(ui: React.ReactNode, user: UserMe, organization: ActiveOrganization) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SessionProvider value={{ user, organization }}>{ui}</SessionProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("TwoFactorRequiredBanner", () => {
  it("tells members without two-factor where to turn it on", () => {
    wrap(<TwoFactorRequiredBanner />, USER, { ...ORG, require_two_factor: true });
    expect(screen.getByRole("region", { name: "Two-factor sign-in required" })).toHaveTextContent(
      "Acme requires two-factor sign-in.",
    );
    expect(screen.getByRole("link", { name: "Turn on two-factor sign-in" })).toHaveAttribute(
      "href",
      "/preferences",
    );
  });

  it("stays hidden when it isn't required or is already on", () => {
    const { unmount } = wrap(<TwoFactorRequiredBanner />, USER, ORG);
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    unmount();
    wrap(
      <TwoFactorRequiredBanner />,
      { ...USER, mfa_enabled: true },
      {
        ...ORG,
        require_two_factor: true,
      },
    );
    expect(screen.queryByRole("region")).not.toBeInTheDocument();
  });
});

describe("ActionPolicyCard two-factor switch", () => {
  it("sends the change and shows the API's refusal", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((_input, init) => {
      if (init?.method === "PATCH") {
        return Promise.resolve(
          Response.json(
            {
              error: {
                code: "conflict",
                request_id: "req-1",
                message: "Turn on two-factor sign-in for your own account first.",
              },
            },
            { status: 409 },
          ),
        );
      }
      return Promise.resolve(Response.json(organizationBody(false)));
    });
    const user = userEvent.setup();
    wrap(<ActionPolicyCard />, USER, ORG);

    const box = await screen.findByRole("checkbox", {
      name: /Require two-factor sign-in for every member/,
    });
    expect(box).not.toBeChecked();
    await user.click(box);

    await waitFor(() =>
      expect(
        screen.getByText("Turn on two-factor sign-in for your own account first."),
      ).toBeVisible(),
    );
    const patch = fetchSpy.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ require_two_factor: true });
  });
});
