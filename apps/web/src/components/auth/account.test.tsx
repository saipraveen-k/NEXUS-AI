import type { UserMe } from "@nexus/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SessionProvider } from "@/components/providers/session-provider";

import { ChangePasswordForm } from "./change-password-form";
import { ForgotPasswordForm } from "./forgot-password-form";
import { ResetPasswordForm } from "./reset-password-form";
import { VerificationBanner } from "./verification-banner";

let search = new URLSearchParams();
vi.mock("next/navigation", () => ({ useSearchParams: () => search }));

const USER: UserMe = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  email_verified: false,
  mfa_enabled: false,
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};
const OPTIONS = {
  registration_open: true,
  email_delivery: "log",
  email_verification_required: true,
};

function mockApi(routes: Record<string, () => Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const path = new URL(String(input), "http://localhost").pathname.replace("/api/v1", "");
    const handler = routes[path];
    return Promise.resolve(handler ? handler() : Response.json(OPTIONS));
  });
}

function wrap(ui: ReactNode, user: UserMe = USER) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SessionProvider
        value={{ user, organization: { id: USER.id, name: "Acme", slug: "acme", role: "member" } }}
      >
        {ui}
      </SessionProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  search = new URLSearchParams();
});

describe("account flows", () => {
  it("answers forgot-password the same way and says where dev emails go", async () => {
    const fetchMock = mockApi({
      "/auth/password/forgot": () => new Response(null, { status: 202 }),
    });
    wrap(<ForgotPasswordForm />);
    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByText(/If an account exists for/)).toBeInTheDocument();
    expect(screen.getByText(/link is in the API log/)).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) => String(url).includes("/password/forgot"));
    expect(call?.[1]?.body).toBe(JSON.stringify({ email: "ada@example.com" }));
  });

  it("sets a new password with the link token after checking it twice", async () => {
    search = new URLSearchParams({ token: "t".repeat(43) });
    const fetchMock = mockApi({
      "/auth/password/reset": () => new Response(null, { status: 204 }),
    });
    wrap(<ResetPasswordForm />);
    await userEvent.type(screen.getByLabelText("New password"), "a long passphrase");
    await userEvent.type(screen.getByLabelText("Repeat the new password"), "different value!");
    await userEvent.click(screen.getByRole("button", { name: "Set new password" }));
    expect(await screen.findByText("The passwords don't match.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    await userEvent.clear(screen.getByLabelText("Repeat the new password"));
    await userEvent.type(screen.getByLabelText("Repeat the new password"), "a long passphrase");
    await userEvent.click(screen.getByRole("button", { name: "Set new password" }));
    expect(await screen.findByText(/Your password was changed/)).toBeInTheDocument();
    expect(fetchMock.mock.calls[0]?.[1]?.body).toBe(
      JSON.stringify({ token: "t".repeat(43), password: "a long passphrase" }),
    );
  });

  it("asks unverified users to verify and is honest when no email was sent", async () => {
    mockApi({ "/auth/verify-email/resend": () => Response.json({ sent: false }) });
    const { unmount } = wrap(<VerificationBanner />);
    expect(await screen.findByText(/to accept invitations/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Resend link" }));
    expect(await screen.findByText(/link is in the API log/)).toBeInTheDocument();
    unmount();

    wrap(<VerificationBanner />, { ...USER, email_verified: true });
    expect(screen.queryByRole("region", { name: "Email verification" })).not.toBeInTheDocument();
  });

  it("reports how many other devices a password change signed out", async () => {
    mockApi({ "/auth/password/change": () => Response.json({ other_sessions_signed_out: 2 }) });
    wrap(<ChangePasswordForm />);
    await userEvent.type(screen.getByLabelText("Current password"), "old password here");
    await userEvent.type(screen.getByLabelText("New password"), "a long passphrase");
    await userEvent.type(screen.getByLabelText("Repeat the new password"), "a long passphrase");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(await screen.findByText(/2 other devices were signed out/)).toBeInTheDocument();
  });
});
