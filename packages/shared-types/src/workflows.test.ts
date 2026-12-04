import { describe, expect, it } from "vitest";

import { describeInterval, workflowInputSchema } from "./workflows";

const AGENT_ID = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d";
const step = {
  name: "Review",
  agent_id: AGENT_ID,
  instruction: "Review open deals.",
  condition: { kind: "always" as const, value: null },
};

describe("workflowInputSchema", () => {
  it("requires an interval for scheduled workflows", () => {
    const result = workflowInputSchema.safeParse({
      name: "Hourly",
      description: "",
      trigger_type: "schedule",
      schedule_interval_minutes: null,
      steps: [step],
    });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual(["schedule_interval_minutes"]);
  });

  it("requires text for conditional steps and caps the step count", () => {
    const base = {
      name: "X",
      description: "",
      trigger_type: "manual",
      schedule_interval_minutes: null,
    };
    const conditional = workflowInputSchema.safeParse({
      ...base,
      steps: [step, { ...step, condition: { kind: "previous_contains", value: "" } }],
    });
    expect(conditional.success).toBe(false);
    expect(workflowInputSchema.safeParse({ ...base, steps: Array(11).fill(step) }).success).toBe(
      false,
    );
    expect(workflowInputSchema.safeParse({ ...base, steps: [step] }).success).toBe(true);
  });
});

describe("describeInterval", () => {
  it("names common intervals", () => {
    expect(describeInterval(15)).toBe("Every 15 minutes");
    expect(describeInterval(60)).toBe("Every hour");
    expect(describeInterval(180)).toBe("Every 3 hours");
    expect(describeInterval(1440)).toBe("Every day");
    expect(describeInterval(10080)).toBe("Every 7 days");
  });
});
