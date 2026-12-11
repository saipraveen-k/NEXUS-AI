"use client";

import type { Task } from "@nexus/shared-types";
import { MessageSquarePlus, MessagesSquare, Sparkles, TriangleAlert } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useConversation, useConversations } from "@/hooks/use-tasks";
import { formatRelative } from "@/lib/format";
import { cn } from "@/lib/utils";

import { TaskComposerForm } from "./task-composer-form";
import { TaskResponse } from "./task-response";
import { TaskStatusBadge } from "./task-status-badge";

export function CommandCenter() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const conversationId = searchParams.get("c");
  const conversations = useConversations();

  const open = (id: string | null) => {
    router.replace(id ? `${pathname}?c=${id}` : pathname, { scroll: false });
  };

  return (
    <div className="grid min-h-[calc(100dvh-11rem)] gap-4 lg:grid-cols-[17rem_1fr]">
      <aside aria-label="Conversations" className="flex min-w-0 flex-col gap-2">
        <Button variant="secondary" className="justify-start" onClick={() => open(null)}>
          <MessageSquarePlus /> New conversation
        </Button>
        <div className="max-h-[60vh] overflow-y-auto lg:max-h-none">
          {conversations.isPending ? (
            <div className="space-y-2">
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} className="h-12" />
              ))}
            </div>
          ) : conversations.isError ? (
            <p className="text-xs text-danger">{conversations.error.message}</p>
          ) : conversations.data.length === 0 ? (
            <p className="px-2 py-4 text-xs text-fg-muted">No conversations yet.</p>
          ) : (
            <ul className="space-y-0.5">
              {conversations.data.map((c) => (
                <li key={c.conversation_id}>
                  <button
                    type="button"
                    onClick={() => open(c.conversation_id)}
                    aria-current={c.conversation_id === conversationId ? "true" : undefined}
                    className={cn(
                      "w-full rounded-md px-2.5 py-2 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      c.conversation_id === conversationId
                        ? "bg-surface-elevated ring-1 ring-border"
                        : "hover:bg-surface-hover",
                    )}
                  >
                    <span className="block truncate text-[13px] text-fg">{c.title}</span>
                    <span className="mt-0.5 flex items-center gap-2 text-[11px] text-fg-muted">
                      <TaskStatusBadge status={c.last_status} />
                      {formatRelative(c.last_activity_at)}
                      {c.task_count > 1 ? ` · ${c.task_count} turns` : null}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </aside>

      <section aria-label="Conversation" className="flex min-w-0 flex-col">
        {conversationId ? (
          <Thread
            conversationId={conversationId}
            onNewConversation={(t) => open(t.conversation_id)}
          />
        ) : (
          <NewConversation onStarted={(t) => open(t.conversation_id)} />
        )}
      </section>
    </div>
  );
}

function NewConversation({ onStarted }: { onStarted: (task: Task) => void }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-6 py-10">
      <div className="space-y-2 text-center">
        <span className="mx-auto flex size-11 items-center justify-center rounded-xl bg-accent-subtle text-accent">
          <Sparkles className="size-5" strokeWidth={1.75} />
        </span>
        <h2 className="text-lg font-semibold tracking-tight text-fg">What should we work on?</h2>
        <p className="mx-auto max-w-md text-[13px] text-fg-secondary">
          The Supervisor plans the work and delegates to specialist agents. Every step, tool call
          and policy decision is recorded, and you can stop it at any time.
        </p>
      </div>
      <div className="w-full max-w-2xl">
        <TaskComposerForm onSubmitted={onStarted} autoFocus />
      </div>
    </div>
  );
}

function Thread({
  conversationId,
  onNewConversation,
}: {
  conversationId: string;
  onNewConversation: (task: Task) => void;
}) {
  const conversation = useConversation(conversationId);
  const endRef = useRef<HTMLDivElement>(null);
  const count = conversation.data?.length ?? 0;

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [count]);

  if (conversation.isPending) return <Skeleton className="h-64" />;
  if (conversation.isError) {
    return (
      <EmptyState
        icon={TriangleAlert}
        title="Couldn't load this conversation"
        description={conversation.error.message}
      />
    );
  }
  const tasks = conversation.data;
  if (tasks.length === 0) {
    return (
      <EmptyState
        icon={MessagesSquare}
        title="Conversation not found"
        description="It may belong to another organization."
      />
    );
  }
  const last = tasks[tasks.length - 1];

  return (
    <div className="flex flex-1 flex-col gap-5">
      <ol className="flex-1 space-y-5">
        {tasks.map((task) => (
          <li key={task.id} className="space-y-3">
            <div className="ml-auto max-w-[85%] rounded-lg bg-accent-subtle px-4 py-2.5">
              <p className="text-[13px] leading-relaxed whitespace-pre-wrap text-fg">
                {task.input}
              </p>
              <p className="mt-1 text-right text-[11px] text-fg-muted">
                {task.created_by?.full_name ?? "Someone"} · {formatRelative(task.created_at)}
              </p>
            </div>
            <TaskResponse task={task} onRetried={onNewConversation} />
          </li>
        ))}
      </ol>
      <div ref={endRef} className="sticky bottom-4">
        <TaskComposerForm
          followUpOf={last?.id}
          onSubmitted={() => void conversation.refetch()}
          placeholder="Ask a follow-up…"
          compact
        />
      </div>
    </div>
  );
}
