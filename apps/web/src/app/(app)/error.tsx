"use client";

import { TriangleAlert } from "lucide-react";
import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <EmptyState
      icon={TriangleAlert}
      title="Something went wrong"
      description={
        error.digest
          ? `This page failed to load. Reference: ${error.digest}`
          : "This page failed to load."
      }
      action={<Button onClick={reset}>Try again</Button>}
      className="min-h-[60vh]"
    />
  );
}
