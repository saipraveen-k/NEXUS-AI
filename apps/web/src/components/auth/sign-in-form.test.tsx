import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SignInForm } from "./sign-in-form";

const replace = vi.fn();
const refresh = vi.fn();
let search = "";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, refresh }),
  useSearchParams: () => new URLSearchParams(search),
}));

const user = {
  id: "6f1c1a5e-6c3e-4c51-9d7a-0d8f5c7b2a11",
  email: "ada@example.com",
  full_name: "Ada",
  created_at: "2026-12-02T09:00:00Z",
  memberships: [],
};

describe("SignInForm", () => {
  beforeEach(() => {
    replace.mockReset();
    refresh.mockReset();
    search = "";
  });

  it("validates input before calling the API", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    render(<SignInForm />);

    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("shows the API's generic error on bad credentials", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      Response.json(
        { error: { code: "unauthorized", message: "Invalid email or password.", request_id: "r" } },
        { status: 401 },
      ),
    );
    render(<SignInForm />);

    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
    expect(replace).not.toHaveBeenCalled();
  });

  it("redirects to a safe `next` path after signing in", async () => {
    search = "next=%2Fsettings%2Fmembers";
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ user }, { status: 200 }));
    render(<SignInForm />);

    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "correct horse battery staple");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/settings/members"));
    expect(fetchSpy.mock.calls[0]?.[0]).toBe("/api/v1/auth/login");
  });

  it("ignores an off-site `next` parameter", async () => {
    search = "next=https%3A%2F%2Fevil.example";
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({ user }, { status: 200 }));
    render(<SignInForm />);

    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "correct horse battery staple");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
  });

  it("asks for a two-factor code before finishing sign-in", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        Response.json({
          mfa_required: true,
          challenge_token: "challenge-1",
          expires_in_seconds: 300,
        }),
      )
      .mockResolvedValueOnce(
        Response.json(
          { error: { code: "invalid_code", message: "That code is not valid.", request_id: "r" } },
          { status: 400 },
        ),
      )
      .mockResolvedValueOnce(Response.json({ user: { ...user, mfa_enabled: true } }));
    render(<SignInForm />);

    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "correct horse battery");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    const code = await screen.findByLabelText("Code");
    expect(replace).not.toHaveBeenCalled();
    await userEvent.type(code, "12");
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByText("Enter the 6-digit code from your app or a recovery code."),
    ).toBeInTheDocument();

    await userEvent.clear(code);
    await userEvent.type(code, "000000");
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("That code is not valid.");

    await userEvent.clear(code);
    await userEvent.type(code, "123456");
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    const last = fetchSpy.mock.calls.at(-1);
    expect(String(last?.[0])).toContain("/auth/login/mfa");
    expect(JSON.parse(String(last?.[1]?.body))).toEqual({
      challenge_token: "challenge-1",
      code: "123456",
    });
  });
});
