import { describe, expect, it } from "vitest";

import { describeInterval, describeTrigger, workflowInputSchema } from "./workflows";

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

describe("inbound triggers", () => {
  const base = { name: "Triage", description: "", schedule_interval_minutes: null, steps: [step] };

  it("needs a mailbox for inbox triggers and a channel ID for Slack", () => {
    expect(workflowInputSchema.safeParse({ ...base, trigger_type: "inbox" }).success).toBe(false);
    const slackAsInbox = workflowInputSchema.safeParse({
      ...base,
      trigger_type: "inbox",
      trigger_config: { provider: "slack", channel_id: "C0123ABC" },
    });
    expect(slackAsInbox.success).toBe(false);
    const byName = workflowInputSchema.safeParse({
      ...base,
      trigger_type: "slack",
      trigger_config: { provider: "slack", channel_id: "#ops" },
    });
    expect(byName.success).toBe(false);
    const ok = workflowInputSchema.safeParse({
      ...base,
      trigger_type: "slack",
      trigger_config: { provider: "slack", channel_id: "C0123ABC", match: " invoice " },
    });
    expect(ok.success).toBe(true);
    expect(ok.data?.trigger_config?.match).toBe("invoice");
  });

  it("describes what starts the workflow", () => {
    const none = { schedule_interval_minutes: null, trigger_config: null };
    expect(describeTrigger({ ...none, trigger_type: "manual" })).toBe("Manual");
    expect(
      describeTrigger({
        ...none,
        trigger_type: "inbox",
        trigger_config: { provider: "microsoft_365", channel_id: null, match: "invoice" },
      }),
    ).toBe("New Outlook email containing “invoice”");
    expect(
      describeTrigger({
        ...none,
        trigger_type: "slack",
        trigger_config: { provider: "slack", channel_id: "C0123ABC", match: "" },
      }),
    ).toBe("New Slack message in C0123ABC");
  });
});
