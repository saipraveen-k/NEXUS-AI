import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SignedInDevices } from "./signed-in-devices";

const CHROME =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";
const IPHONE =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";

function session(id: string, userAgent: string, current: boolean) {
  return {
    id,
    created_at: "2026-12-01T09:00:00Z",
    last_used_at: "2026-12-04T09:00:00Z",
    expires_at: "2026-12-31T09:00:00Z",
    ip_address: "203.0.113.7",
    user_agent: userAgent,
    current,
  };
}

afterEach(() => vi.restoreAllMocks());

describe("SignedInDevices", () => {
  it("lists devices and signs out another one", async () => {
    let sessions = [
      session("11111111-1111-4111-8111-111111111111", CHROME, true),
      session("22222222-2222-4222-8222-222222222222", IPHONE, false),
    ];
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      if (init?.method === "DELETE") {
        sessions = sessions.filter((s) => s.current);
        return Promise.resolve(new Response(null, { status: 204 }));
      }
      return Promise.resolve(Response.json(sessions));
    });
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={new QueryClient()}>
        <SignedInDevices />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Chrome on Windows")).toBeVisible();
    expect(screen.getByText("This device")).toBeVisible();
    // The current device can't be signed out from here (Sign out in the menu does that).
    expect(screen.getAllByRole("button", { name: /^Sign out/ })).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: "Sign out Safari on iOS" }));

    await waitFor(() => expect(screen.queryByText("Safari on iOS")).not.toBeInTheDocument());
    const call = fetchSpy.mock.calls.find(([, i]) => i?.method === "DELETE");
    expect(String(call?.[0])).toContain("/auth/sessions/22222222-2222-4222-8222-222222222222");
  });
});
