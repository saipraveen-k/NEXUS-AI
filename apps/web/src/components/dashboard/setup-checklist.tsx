"use client";

import { AlertCircle, CheckCircle2, Circle, Loader2 } from "lucide-react";

import { useSession } from "@/components/providers/session-provider";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAgents, useAiCatalog } from "@/hooks/use-agents";
import { usePlatformHealth } from "@/hooks/use-platform-health";
import { cn } from "@/lib/utils";

type StepState = "done" | "attention" | "checking" | "upcoming";

interface Step {
  title: string;
  description: string;
  state: StepState;
}

const STATE_ICON = {
  done: { icon: CheckCircle2, className: "text-success", label: "Complete" },
  attention: { icon: AlertCircle, className: "text-warning", label: "Needs attention" },
  checking: { icon: Loader2, className: "animate-spin text-fg-muted", label: "Checking" },
  upcoming: { icon: Circle, className: "text-fg-muted", label: "Not started" },
} as const;

/** Onboarding progress. Each completed step reflects live state, never an assumption. */
export function SetupChecklist() {
  const { data, isPending, error } = usePlatformHealth();
  // Inside the app shell a session and an organization always exist (the layout enforces it).
  const { organization } = useSession();
  const catalog = useAiCatalog();
  const agents = useAgents();
  const provider = catalog.data?.provider;
  const claude: StepState = catalog.isPending
    ? "checking"
    : provider?.configured
      ? provider.reachable === false
        ? "attention"
        : "done"
      : "upcoming";
  const activeAgents = agents.data?.filter((a) => a.status === "active").length ?? 0;
  const firstAgent: StepState = agents.isPending
    ? "checking"
    : activeAgents > 0
      ? "done"
      : "upcoming";
  const infrastructure: StepState = isPending
    ? "checking"
    : !error && data.status === "ready"
      ? "done"
      : "attention";

  const steps: Step[] = [
    {
      title: "Platform infrastructure",
      description:
        infrastructure === "done"
          ? "API, PostgreSQL, pgvector and Redis are healthy."
          : "Start the API, PostgreSQL and Redis, then run migrations.",
      state: infrastructure,
    },
    {
      title: "Sign in and create your organization",
      description: `Signed in to ${organization.name}.`,
      state: "done",
    },
    {
      title: "Connect an AI provider",
      description:
        claude === "done"
          ? "An AI provider is configured on the server."
          : claude === "attention"
            ? (provider?.detail ?? "The connection check failed.")
            : "Set GEMINI_API_KEY (free tier) or ANTHROPIC_API_KEY on the API server.",
      state: claude,
    },
    {
      title: "Configure your first agent",
      description:
        firstAgent === "done"
          ? `${activeAgents} active ${activeAgents === 1 ? "agent" : "agents"}.`
          : "Add a built-in agent from the Agents page.",
      state: firstAgent,
    },
    {
      title: "Connect business tools",
      description: "Email, calendar, CRM and accounting integrations.",
      state: "upcoming",
    },
  ];
  const completed = steps.filter((step) => step.state === "done").length;

  return (
    <Card>
      <CardHeader className="flex-col items-start gap-0.5">
        <CardTitle>Get started</CardTitle>
        <CardDescription>
          {completed} of {steps.length} complete
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div
          className="mb-3 h-1 overflow-hidden rounded-full bg-surface-elevated"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={steps.length}
          aria-valuenow={completed}
          aria-label="Setup progress"
        >
          <div
            className="h-full rounded-full bg-accent transition-[width] duration-500"
            style={{ width: `${(completed / steps.length) * 100}%` }}
          />
        </div>
        <ol className="space-y-3">
          {steps.map((step) => {
            const { icon: Icon, className, label } = STATE_ICON[step.state];
            return (
              <li key={step.title} className="flex gap-3">
                <Icon className={cn("mt-0.5 size-4 shrink-0", className)} aria-label={label} />
                <div className="min-w-0">
                  <p
                    className={cn(
                      "text-[13px] font-medium",
                      step.state === "upcoming" ? "text-fg-secondary" : "text-fg",
                    )}
                  >
                    {step.title}
                  </p>
                  <p className="text-xs text-fg-muted">{step.description}</p>
                </div>
              </li>
            );
          })}
        </ol>
      </CardContent>
    </Card>
  );
}
