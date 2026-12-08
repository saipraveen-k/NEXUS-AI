import { describe, expect, it } from "vitest";

import { describePackResult } from "./industry";

describe("describePackResult", () => {
  it("summarises what a pack did", () => {
    expect(
      describePackResult({
        agents_created: ["Sales Agent", "Finance Agent"],
        agents_reused: ["Customer Success Agent"],
        workflows_created: ["Receivables review"],
        workflows_skipped: [],
      }),
    ).toBe("Added 2 agents, added 1 workflow, reused 1 existing agent.");
    expect(
      describePackResult({
        agents_created: [],
        agents_reused: [],
        workflows_created: [],
        workflows_skipped: [],
      }),
    ).toBe("Nothing to add.");
  });
});
