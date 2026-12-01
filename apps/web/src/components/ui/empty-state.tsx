import type { LucideIcon } from "lucide-react";
import type * as React from "react";

import { cn } from "@/lib/utils";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
  size?: "sm" | "md";
}

/**
 * Honest empty state: explains why there is nothing to show and what makes data appear.
 * Never pair this with placeholder numbers.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className,
  size = "md",
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center text-center",
        size === "md" ? "gap-3 px-6 py-10" : "gap-2 px-4 py-6",
        className,
      )}
    >
      <div
        className={cn(
          "flex items-center justify-center rounded-lg border border-border bg-bg-subtle text-fg-muted",
          size === "md" ? "size-10" : "size-8",
        )}
      >
        <Icon className={size === "md" ? "size-[18px]" : "size-4"} strokeWidth={1.75} />
      </div>
      <div className="space-y-1">
        <p className="text-sm font-medium text-fg">{title}</p>
        <p className="mx-auto max-w-sm text-xs leading-relaxed text-fg-muted">{description}</p>
      </div>
      {action ? <div className="pt-1">{action}</div> : null}
    </div>
  );
}
