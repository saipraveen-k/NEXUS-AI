import { Compass } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  return (
    <EmptyState
      icon={Compass}
      title="Page not found"
      description="This page does not exist or has moved. Use Ctrl K to jump anywhere."
      action={
        <Button asChild>
          <Link href="/">Back to overview</Link>
        </Button>
      }
      className="min-h-dvh"
    />
  );
}
