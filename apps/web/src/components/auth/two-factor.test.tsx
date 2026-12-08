import type { UserMe } from "@nexus/shared-types";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SessionProvider } from "@/components/providers/session-provider";

import { TwoFactorSettings } from "./two-factor-settings";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const CODES = Array.from({ length: 10 }, (_, i) => `abcd-efgh-jk${String(i).padStart(2, "m")}`);

function renderAs(user: UserMe) {
  return render(
    <SessionProvider
      value={{ user, organization: { id: USER.id, name: "Acme", slug: "acme", role: "member" } }}
    >
      <TwoFactorSettings />
    </SessionProvider>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  refresh.mockReset();
});

describe("TwoFactorSettings", () => {
  it("sets up an authenticator and shows recovery codes once", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/auth/mfa/setup")) {
        return Promise.resolve(
          Response.json({
            secret: "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP",
            otpauth_uri: "otpauth://totp/NEXUS%20AI:ada@example.com?secret=JBSW",
          }),
        );
      }
      return Promise.resolve(Response.json({ recovery_codes: CODES }));
    });
    const user = userEvent.setup();
    renderAs(USER);

    await user.click(screen.getByRole("button", { name: "Turn on two-factor sign-in" }));
    await user.type(screen.getByLabelText("Confirm your password"), "correct horse battery");
    await user.click(screen.getByRole("button", { name: "Continue" }));

    expect(await screen.findByTestId("mfa-secret")).toHaveTextContent(
      "JBSW Y3DP EHPK 3PXP JBSW Y3DP EHPK 3PXP",
    );
    expect(screen.getByRole("link", { name: /open it in your authenticator app/ })).toHaveAttribute(
      "href",
      expect.stringMatching(/^otpauth:\/\/totp\//),
    );
    await user.type(screen.getByLabelText("Code from the app"), "123456");
    await user.click(screen.getByRole("button", { name: "Turn on" }));

    const list = await screen.findByRole("list", { name: "Recovery codes" });
    expect(list.querySelectorAll("li")).toHaveLength(10);
    expect(JSON.parse(String(fetchSpy.mock.calls[1]?.[1]?.body))).toEqual({ code: "123456" });
    await user.click(screen.getByRole("button", { name: "I've saved them" }));
    expect(refresh).toHaveBeenCalled();
    expect(screen.queryByRole("list", { name: "Recovery codes" })).not.toBeInTheDocument();
  });

  it("needs the password and a code to turn it off", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(null, { status: 204 }));
    const user = userEvent.setup();
    renderAs({ ...USER, mfa_enabled: true });

    expect(screen.getByText("On")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Turn off" }));
    await user.click(screen.getByRole("button", { name: "Turn off two-factor sign-in" }));
    expect(await screen.findByText("Enter your password.")).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("Password"), "correct horse battery");
    await user.type(screen.getByLabelText(/Code from your app/), "abcd-efgh-jkmm");
    await user.click(screen.getByRole("button", { name: "Turn off two-factor sign-in" }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
    expect(String(fetchSpy.mock.calls[0]?.[0])).toContain("/auth/mfa/disable");
  });
});
