"use client";

import { memberSchema } from "@nexus/shared-types";
import { useQuery } from "@tanstack/react-query";
import { Mail, TriangleAlert } from "lucide-react";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { initials } from "@/components/shell/user-menu";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { apiRequest } from "@/lib/api/client";
import { formatDate } from "@/lib/format";

import { RoleBadge } from "./role-badge";

export function MembersView() {
  const { organization, user } = useSession();
  const query = useQuery({
    queryKey: ["organizations", organization.id, "members"],
    queryFn: ({ signal }) =>
      apiRequest(`/organizations/${organization.id}/members`, {
        schema: z.array(memberSchema),
        signal,
      }),
  });

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Members</CardTitle>
          <CardDescription>
            {query.data
              ? `${query.data.length} ${query.data.length === 1 ? "person" : "people"} in ${organization.name}`
              : `People in ${organization.name}`}
          </CardDescription>
        </div>
        <Tooltip>
          <TooltipTrigger asChild>
            {/* span wrapper so the tooltip works on a disabled button */}
            <span tabIndex={0}>
              <Button variant="primary" size="sm" disabled aria-describedby="invite-note">
                <Mail />
                Invite
              </Button>
            </span>
          </TooltipTrigger>
          <TooltipContent id="invite-note">Invitations arrive in an upcoming task.</TooltipContent>
        </Tooltip>
      </CardHeader>

      {query.isPending ? (
        <div className="space-y-2 px-4 pb-4" aria-label="Loading members">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-12" />
          ))}
        </div>
      ) : query.isError ? (
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load members"
          description={query.error.message}
          action={
            <Button size="sm" onClick={() => void query.refetch()}>
              Try again
            </Button>
          }
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
              <tr>
                <th scope="col" className="px-4 py-2 font-medium">
                  Name
                </th>
                <th scope="col" className="px-4 py-2 font-medium">
                  Role
                </th>
                <th scope="col" className="hidden px-4 py-2 font-medium sm:table-cell">
                  Joined
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {query.data.map((member) => (
                <tr key={member.user_id} className="transition-colors hover:bg-surface-hover">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <span
                        aria-hidden
                        className="flex size-8 shrink-0 items-center justify-center rounded-full border border-border bg-surface-elevated text-[11px] font-semibold text-fg-secondary"
                      >
                        {initials(member.full_name)}
                      </span>
                      <div className="min-w-0">
                        <p className="flex items-center gap-2 truncate font-medium text-fg">
                          {member.full_name}
                          {member.user_id === user.id ? <Badge>You</Badge> : null}
                        </p>
                        <p className="truncate text-xs text-fg-muted">{member.email}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <RoleBadge role={member.role} />
                  </td>
                  <td className="hidden px-4 py-3 text-fg-secondary tabular sm:table-cell">
                    {formatDate(member.joined_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
