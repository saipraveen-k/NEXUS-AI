"use client";

import {
  describePackResult,
  type IndustryPack,
  industryPackSchema,
  packAppliedSchema,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Loader2, Package } from "lucide-react";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";

/** Starter sets of agents and manual workflows for a type of business. */
export function IndustryPacks({ canApply }: { canApply: boolean }) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const packs = useQuery({
    queryKey: ["industry-packs"],
    queryFn: ({ signal }) =>
      apiRequest("/agents/industry-packs", {
        schema: z.array(industryPackSchema),
        signal,
        headers,
      }),
    staleTime: Infinity,
  });
  const apply = useMutation({
    mutationFn: (pack: IndustryPack) =>
      apiRequest(`/agents/industry-packs/${pack.key}/apply`, {
        method: "POST",
        schema: packAppliedSchema,
        headers,
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["organizations", organization.id] }),
  });

  return (
    <section aria-labelledby="packs-heading" className="space-y-3">
      <div>
        <h2 id="packs-heading" className="text-sm font-medium text-fg">
          Industry packs
        </h2>
        <p className="text-xs text-fg-muted">
          A few agents tuned to your kind of business, plus workflows that run only when someone
          starts them. Everything is editable afterwards. Packs add no sample data.
        </p>
      </div>
      {apply.isError ? <FormAlert>{apply.error.message}</FormAlert> : null}
      {apply.isSuccess ? (
        <p role="status" className="flex items-center gap-1.5 text-xs text-success">
          <Check className="size-3.5" /> {apply.variables.name}: {describePackResult(apply.data)}
        </p>
      ) : null}
      {packs.isPending ? (
        <Skeleton className="h-32" />
      ) : packs.isError ? (
        <FormAlert>{packs.error.message}</FormAlert>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {packs.data.map((pack) => {
            const pending = apply.isPending && apply.variables.key === pack.key;
            return (
              <Card key={pack.key} className="flex flex-col gap-3 p-4">
                <div className="flex items-start justify-between gap-3">
                  <span className="flex size-9 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
                    <Package className="size-4" strokeWidth={1.75} aria-hidden />
                  </span>
                  {canApply ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={apply.isPending}
                      onClick={() => apply.mutate(pack)}
                      aria-label={`Add the ${pack.name} pack`}
                    >
                      {pending ? <Loader2 className="animate-spin" /> : null}
                      Add pack
                    </Button>
                  ) : null}
                </div>
                <div className="space-y-1">
                  <p className="text-[13px] font-medium text-fg">{pack.name}</p>
                  <p className="text-xs leading-relaxed text-fg-muted">{pack.description}</p>
                </div>
                <dl className="mt-auto grid gap-1 text-xs">
                  <div className="flex gap-2">
                    <dt className="w-20 shrink-0 text-fg-muted">Agents</dt>
                    <dd className="text-fg-secondary">
                      {pack.agents.map((a) => a.name).join(", ")}
                    </dd>
                  </div>
                  <div className="flex gap-2">
                    <dt className="w-20 shrink-0 text-fg-muted">Workflows</dt>
                    <dd className="text-fg-secondary">
                      {pack.workflows.map((w) => w.name).join(", ")}
                    </dd>
                  </div>
                </dl>
              </Card>
            );
          })}
        </div>
      )}
    </section>
  );
}
