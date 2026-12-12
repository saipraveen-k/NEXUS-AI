"use client";

import { ListTodo, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useTasks } from "@/hooks/use-tasks";
import { formatRelative } from "@/lib/format";
import { cn } from "@/lib/utils";

import { TaskStatusBadge } from "./task-status-badge";

const FILTERS: Array<{ value: string | null; label: string }> = [
  { value: null, label: "All" },
  { value: "running", label: "Running" },
  { value: "queued", label: "Queued" },
  { value: "succeeded", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

export function TasksView() {
  const [filter, setFilter] = useState<string | null>(null);
  const tasks = useTasks(filter);

  return (
    <div className="space-y-3">
      <div role="tablist" aria-label="Filter tasks by status" className="flex flex-wrap gap-1">
        {FILTERS.map((f) => (
          <button
            key={f.label}
            type="button"
            role="tab"
            aria-selected={filter === f.value}
            onClick={() => setFilter(f.value)}
            className={cn(
              "h-7 rounded-md px-2.5 text-xs font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
              filter === f.value
                ? "bg-surface-elevated text-fg ring-1 ring-border"
                : "text-fg-secondary hover:bg-surface-hover",
            )}
          >
            {f.label}
          </button>
        ))}
      </div>

      <Card>
        {tasks.isPending ? (
          <div className="space-y-2 p-4">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-11" />
            ))}
          </div>
        ) : tasks.isError ? (
          <EmptyState
            size="sm"
            icon={TriangleAlert}
            title="Couldn't load tasks"
            description={tasks.error.message}
          />
        ) : tasks.data.items.length === 0 ? (
          <EmptyState
            icon={ListTodo}
            title={filter ? "No tasks with this status" : "No tasks yet"}
            description="Tasks you and your team start in the AI Command Center appear here with their status and cost."
            className="min-h-64"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-border bg-bg-subtle text-xs text-fg-muted">
                <tr>
                  <th scope="col" className="px-4 py-2 font-medium">
                    Task
                  </th>
                  <th scope="col" className="px-4 py-2 font-medium">
                    Status
                  </th>
                  <th scope="col" className="hidden px-4 py-2 font-medium md:table-cell">
                    Agent
                  </th>
                  <th scope="col" className="hidden px-4 py-2 font-medium lg:table-cell">
                    Tokens
                  </th>
                  <th scope="col" className="hidden px-4 py-2 font-medium sm:table-cell">
                    Started
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {tasks.data.items.map((task) => (
                  <tr key={task.id} className="transition-colors hover:bg-surface-hover">
                    {/* w-full + max-w-0: the title takes the spare width and truncates
                        instead of stretching the table past a phone screen. */}
                    <td className="w-full max-w-0 px-4 py-2.5">
                      <Link
                        href={`/command-center?c=${task.conversation_id}`}
                        className="block truncate font-medium text-fg outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {task.title}
                      </Link>
                      <span className="block truncate text-xs text-fg-muted">
                        {task.created_by?.full_name}
                        {task.agent_name ? (
                          <span className="md:hidden">
                            {task.created_by ? " · " : ""}
                            {task.agent_name}
                          </span>
                        ) : null}
                      </span>
                    </td>
                    <td className="px-4 py-2.5">
                      <TaskStatusBadge status={task.status} cancelling={task.cancel_requested} />
                    </td>
                    <td className="hidden px-4 py-2.5 text-fg-secondary md:table-cell">
                      {task.agent_name}
                    </td>
                    <td className="hidden px-4 py-2.5 text-fg-secondary tabular lg:table-cell">
                      {(task.input_tokens + task.output_tokens).toLocaleString()}
                    </td>
                    <td className="hidden px-4 py-2.5 text-fg-muted tabular sm:table-cell">
                      {formatRelative(task.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
