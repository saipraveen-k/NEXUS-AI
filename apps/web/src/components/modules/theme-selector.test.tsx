import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider } from "next-themes";
import { describe, expect, it } from "vitest";

import { THEME_STORAGE_KEY } from "@/components/providers/providers";

import { ThemeSelector } from "./theme-selector";

function renderSelector() {
  return render(
    <ThemeProvider
      attribute="class"
      defaultTheme="dark"
      themes={["dark", "light"]}
      enableSystem
      storageKey={THEME_STORAGE_KEY}
    >
      <ThemeSelector />
    </ThemeProvider>,
  );
}

describe("ThemeSelector", () => {
  it("defaults to dark", async () => {
    renderSelector();
    await waitFor(() =>
      expect(screen.getByRole("radio", { name: /dark/i })).toHaveAttribute("aria-checked", "true"),
    );
  });

  it("switches to light, applies the class and persists the choice", async () => {
    renderSelector();
    await userEvent.click(screen.getByRole("radio", { name: /light/i }));

    await waitFor(() => expect(document.documentElement).toHaveClass("light"));
    expect(document.documentElement).not.toHaveClass("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(screen.getByRole("radio", { name: /light/i })).toHaveAttribute("aria-checked", "true");
  });
});
