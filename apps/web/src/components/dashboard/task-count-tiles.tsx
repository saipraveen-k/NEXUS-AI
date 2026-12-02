"use client";

import { CircleCheckBig, ListTodo } from "lucide-react";

import { useTaskStats } from "@/hooks/use-tasks";

import { MetricTile } from "./metric-tile";

/** Live task counts for the organization (null while unavailable, never a guess). */
export function TaskCountTiles() {
  const stats = useTaskStats();
  const data = stats.data;
  return (
    <>
      <MetricTile
        label="Running tasks"
        icon={ListTodo}
        value={data ? data.running + data.queued : null}
        caption={
          data
            ? data.queued > 0
              ? `${data.queued} waiting in queue`
              : "Running or queued"
            : stats.isError
              ? "Couldn't load tasks"
              : "Loading…"
        }
      />
      <MetricTile
        label="Completed tasks"
        icon={CircleCheckBig}
        value={data ? data.succeeded : null}
        caption={
          data
            ? `${data.failed} failed · ${data.cancelled} cancelled`
            : stats.isError
              ? "Couldn't load tasks"
              : "Loading…"
        }
      />
    </>
  );
}
