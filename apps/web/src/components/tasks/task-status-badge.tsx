import type { TaskStatus } from "@nexus/shared-types";
import { Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";

const STATUS: Record<
  TaskStatus,
  { label: string; tone: "neutral" | "info" | "success" | "danger" }
> = {
  queued: { label: "Queued", tone: "neutral" },
  running: { label: "Running", tone: "info" },
  succeeded: { label: "Completed", tone: "success" },
  failed: { label: "Failed", tone: "danger" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};

export function TaskStatusBadge({
  status,
  cancelling = false,
}: {
  status: TaskStatus;
  cancelling?: boolean;
}) {
  const { label, tone } = STATUS[status];
  return (
    <Badge tone={tone}>
      {status === "running" ? <Loader2 className="animate-spin" aria-hidden /> : null}
      {cancelling && status === "running" ? "Cancelling" : label}
    </Badge>
  );
}
