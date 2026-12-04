import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ModulePage } from "./module-page";

describe("ModulePage", () => {
  it("states the module is planned and lists its capabilities without sample data", () => {
    render(<ModulePage id="research" />);

    expect(screen.getByRole("heading", { level: 1, name: "Research" })).toBeInTheDocument();
    expect(screen.getByText("Planned · Phase 1")).toBeInTheDocument();
    expect(screen.getByText("Not available yet")).toBeInTheDocument();
    expect(screen.getByText("Source references recorded with every report")).toBeInTheDocument();
    // No currency figures should ever be rendered on a planned module page.
    expect(document.body.textContent).not.toMatch(/[$€£₹]\s?\d/);
  });

  it("throws for unknown module ids", () => {
    expect(() => render(<ModulePage id="does-not-exist" />)).toThrow(/Unknown navigation item/);
  });
});
