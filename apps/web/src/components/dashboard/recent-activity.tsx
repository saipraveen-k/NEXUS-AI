"use client";

import { Activity, Bot } from "lucide-react";
import Link from "next/link";

import { TaskStatusBadge } from "@/components/tasks/task-status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useTasks } from "@/hooks/use-tasks";
import { formatRelative } from "@/lib/format";

/** The latest tasks agents worked on, straight from the task list. */
export function RecentActivity() {
  const tasks = useTasks(null);
  const items = tasks.data?.items.slice(0, 6) ?? [];
  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent agent activity</CardTitle>
        <Button variant="ghost" size="sm" asChild>
          <Link href="/tasks">View all</Link>
        </Button>
      </CardHeader>
      {tasks.isPending ? (
        <div className="space-y-2 px-4 pb-4">
          <Skeleton className="h-11" />
          <Skeleton className="h-11" />
          <Skeleton className="h-11" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          size="sm"
          icon={Activity}
          title={tasks.isError ? "Couldn't load activity" : "No agent activity yet"}
          description={
            tasks.isError
              ? "Refresh the page to try again."
              : "Give an agent a goal in the AI Command Center. Each task and its steps show here."
          }
        />
      ) : (
        <ol className="relative border-t border-border">
          {items.map((task) => (
            <li key={task.id}>
              <Link
                href={`/command-center?c=${task.conversation_id}`}
                className="flex items-center gap-3 px-4 py-2.5 transition-colors outline-none hover:bg-surface-hover focus-visible:bg-surface-hover"
              >
                <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
                  <Bot className="size-4" strokeWidth={1.75} aria-hidden />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] text-fg">{task.title}</span>
                  <span className="block truncate text-[11px] text-fg-muted">
                    {task.agent_name ?? "Supervisor"} · {formatRelative(task.created_at)}
                  </span>
                </span>
                <TaskStatusBadge status={task.status} />
              </Link>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
