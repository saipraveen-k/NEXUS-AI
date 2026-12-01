import { CircleDashed, Lock } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { findNavItem } from "@/config/navigation";

import { PageHeader } from "./page-header";

/**
 * Page for a module that is on the roadmap but not yet delivered.
 * It states plainly what the module will do and what it depends on,
 * and never renders sample data.
 */
export function ModulePage({ id }: { id: string }) {
  const item = findNavItem(id);

  return (
    <>
      <PageHeader
        title={item.title}
        description={item.description}
        meta={
          <Badge tone="accent">
            <CircleDashed />
            Planned · Phase {item.phase}
          </Badge>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <EmptyState
            icon={item.icon}
            title="Not available yet"
            description={
              <>
                {item.title} is scheduled for Phase {item.phase} of the NEXUS AI roadmap. Once its
                requirements are in place this page will show real data from your organization —
                never sample data.
              </>
            }
            className="min-h-80"
          />
        </Card>

        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>What this module will do</CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="space-y-2.5">
                {item.capabilities.map((capability) => (
                  <li key={capability} className="flex gap-2.5 text-[13px] text-fg-secondary">
                    <span
                      aria-hidden
                      className="mt-[7px] size-1 shrink-0 rounded-full bg-fg-muted"
                    />
                    {capability}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Depends on</CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="flex flex-wrap gap-1.5">
                {item.requires.map((requirement) => (
                  <li key={requirement}>
                    <Badge>
                      <Lock />
                      {requirement}
                    </Badge>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
