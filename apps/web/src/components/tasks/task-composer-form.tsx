"use client";

import { roleAtLeast, type Task } from "@nexus/shared-types";
import { ArrowUp, Info, Loader2 } from "lucide-react";
import Link from "next/link";
import { type FormEvent, type KeyboardEvent, useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { useAgents, useAiCatalog } from "@/hooks/use-agents";
import { useSubmitTask } from "@/hooks/use-tasks";
import { usePlatformModifier } from "@/hooks/use-platform-modifier";
import { cn } from "@/lib/utils";

const MAX = 8_000;

interface Readiness {
  ready: boolean;
  reason: React.ReactNode | null;
}

/** Whether tasks can be submitted right now, and if not, an honest reason. */
export function useTaskReadiness(): Readiness & { supervisorExists: boolean } {
  const { organization } = useSession();
  const catalog = useAiCatalog();
  const agents = useAgents();
  const active = agents.data?.filter((a) => a.status === "active") ?? [];
  const supervisorExists = active.some((a) => a.agent_type === "supervisor");

  if (!roleAtLeast(organization.role, "member")) {
    return { ready: false, supervisorExists, reason: "Viewers can read tasks but not start them." };
  }
  if (catalog.isPending || agents.isPending)
    return { ready: false, supervisorExists, reason: null };
  if (!catalog.data?.provider.configured) {
    return {
      ready: false,
      supervisorExists,
      reason:
        "Task execution needs an AI provider. Set GEMINI_API_KEY or ANTHROPIC_API_KEY on the API server.",
    };
  }
  if (active.length === 0) {
    return {
      ready: false,
      supervisorExists,
      reason: (
        <>
          Add an agent first on the{" "}
          <Link href="/agents" className="text-accent hover:underline">
            Agents page
          </Link>
          .
        </>
      ),
    };
  }
  return { ready: true, supervisorExists, reason: null };
}

export function TaskComposerForm({
  followUpOf,
  onSubmitted,
  placeholder = "What would you like NEXUS AI to accomplish?",
  autoFocus = false,
  compact = false,
}: {
  followUpOf?: string;
  onSubmitted: (task: Task) => void;
  placeholder?: string;
  autoFocus?: boolean;
  compact?: boolean;
}) {
  const [input, setInput] = useState("");
  const [agentId, setAgentId] = useState("");
  const agents = useAgents();
  const readiness = useTaskReadiness();
  const submit = useSubmitTask();
  const modifier = usePlatformModifier();
  const activeAgents = agents.data?.filter((a) => a.status === "active") ?? [];
  const needsChoice = !readiness.supervisorExists && !agentId && !followUpOf;

  const send = (event?: FormEvent) => {
    event?.preventDefault();
    const text = input.trim();
    if (!text || !readiness.ready || submit.isPending || needsChoice) return;
    submit.mutate(
      {
        input: text,
        ...(agentId ? { agent_id: agentId } : {}),
        ...(followUpOf ? { follow_up_of: followUpOf } : {}),
      },
      {
        onSuccess: (task) => {
          setInput("");
          onSubmitted(task);
        },
      },
    );
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) send();
  };

  return (
    <form
      onSubmit={send}
      className="rounded-lg border border-border bg-surface p-1.5 focus-within:border-border-strong"
    >
      <label htmlFor="task-input" className="sr-only">
        {placeholder}
      </label>
      <textarea
        id="task-input"
        rows={compact ? 2 : 3}
        maxLength={MAX}
        value={input}
        autoFocus={autoFocus}
        disabled={!readiness.ready}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        aria-describedby="task-input-status"
        className="w-full resize-none bg-transparent px-3 pt-2.5 text-sm text-fg outline-none placeholder:text-fg-secondary disabled:cursor-not-allowed"
      />
      <div className="flex flex-col gap-2 px-2 pb-1.5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2">
          {!followUpOf && activeAgents.length > 0 ? (
            <Select
              aria-label="Agent"
              value={agentId}
              onChange={(e) => setAgentId(e.target.value)}
              disabled={!readiness.ready}
              className="w-48 shrink-0"
            >
              {readiness.supervisorExists ? (
                <option value="">Auto (Supervisor)</option>
              ) : (
                <option value="">Choose an agent…</option>
              )}
              {activeAgents
                .filter((a) => a.agent_type !== "supervisor")
                .map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
            </Select>
          ) : null}
          <p
            id="task-input-status"
            className={cn(
              "flex items-center gap-1.5 text-xs",
              submit.isError ? "text-danger" : "text-fg-muted",
            )}
          >
            {submit.isError ? (
              submit.error.message
            ) : readiness.reason ? (
              <>
                <Info className="size-3.5 shrink-0" aria-hidden />
                {readiness.reason}
              </>
            ) : (
              <span className="hidden sm:inline">{modifier}+Enter to send</span>
            )}
          </p>
        </div>
        <Button
          type="submit"
          variant="primary"
          size="icon-sm"
          className="self-end"
          disabled={!readiness.ready || !input.trim() || submit.isPending || needsChoice}
          aria-label="Submit task"
        >
          {submit.isPending ? <Loader2 className="animate-spin" /> : <ArrowUp />}
        </Button>
      </div>
    </form>
  );
}
