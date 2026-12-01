import { ArrowUp, Info, Sparkles } from "lucide-react";

import { Button } from "@/components/ui/button";

const EXAMPLES = [
  "Summarize this week's open leads",
  "Draft follow-ups for last chapter's referrals",
  "Research competitors in my market",
];

/**
 * Natural-language task entry. Disabled until the Supervisor agent and task API
 * exist — the UI says so instead of pretending to accept work.
 */
export function TaskComposer() {
  return (
    <section
      aria-labelledby="task-composer-label"
      className="rounded-lg border border-border bg-surface p-1.5"
    >
      <div className="flex items-start gap-3 rounded-md px-3 pt-3">
        <Sparkles className="mt-0.5 size-4 shrink-0 text-accent" strokeWidth={1.75} aria-hidden />
        <label id="task-composer-label" htmlFor="task-composer" className="sr-only">
          What would you like NEXUS AI to accomplish?
        </label>
        <textarea
          id="task-composer"
          rows={2}
          disabled
          aria-describedby="task-composer-status"
          placeholder="What would you like NEXUS AI to accomplish?"
          className="min-h-12 w-full resize-none bg-transparent text-sm text-fg outline-none placeholder:text-fg-secondary disabled:cursor-not-allowed"
        />
      </div>
      <div className="flex flex-col gap-3 px-3 pt-1 pb-2 sm:flex-row sm:items-center sm:justify-between">
        <ul className="flex flex-wrap gap-1.5" aria-label="Example tasks">
          {EXAMPLES.map((example) => (
            <li
              key={example}
              className="rounded-md border border-border px-2 py-1 text-xs text-fg-muted"
            >
              {example}
            </li>
          ))}
        </ul>
        <div className="flex items-center gap-3">
          <p id="task-composer-status" className="flex items-center gap-1.5 text-xs text-fg-muted">
            <Info className="size-3.5 shrink-0" aria-hidden />
            Task execution activates when the Supervisor agent is connected.
          </p>
          <Button variant="primary" size="icon-sm" disabled aria-label="Submit task">
            <ArrowUp />
          </Button>
        </div>
      </div>
    </section>
  );
}
