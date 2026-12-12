"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  type CreateInvitationInput,
  createInvitationSchema,
  type Invitation,
  type InvitationCreated,
  type Member,
  memberSchema,
  type MembershipRole,
} from "@nexus/shared-types";
import { useQuery } from "@tanstack/react-query";
import { Check, Copy, Loader2, LogOut, Mail, TriangleAlert, UserMinus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { initials } from "@/components/shell/user-menu";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  teamKeys,
  useChangeRole,
  useCreateInvitation,
  useInvitations,
  useRemoveMember,
  useRevokeInvitation,
} from "@/hooks/use-team";
import { apiRequest, fieldErrors } from "@/lib/api/client";
import { formatDate } from "@/lib/format";

import { RoleBadge } from "./role-badge";

const ROLES: MembershipRole[] = ["owner", "admin", "member", "viewer"];

/** Roles the current user may assign to someone else (mirrors the API's checks). */
export function assignableRoles(actor: MembershipRole, target: MembershipRole): MembershipRole[] {
  if (actor === "owner") return ROLES;
  if (actor === "admin" && target !== "owner") return ["admin", "member", "viewer"];
  return [];
}

export function MembersView() {
  const { organization, user } = useSession();
  const isAdmin = organization.role === "owner" || organization.role === "admin";
  const [created, setCreated] = useState<InvitationCreated | null>(null);
  const query = useQuery({
    queryKey: teamKeys.members(organization.id),
    queryFn: ({ signal }) =>
      apiRequest(`/organizations/${organization.id}/members`, {
        schema: z.array(memberSchema),
        signal,
      }),
  });

  return (
    <div className="space-y-4">
      {created ? <InviteLink invitation={created} onDone={() => setCreated(null)} /> : null}
      {isAdmin ? <InviteForm onCreated={setCreated} /> : null}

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
                  <th scope="col" className="px-4 py-2">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {query.data.map((member) => (
                  <MemberRow
                    key={member.user_id}
                    member={member}
                    isSelf={member.user_id === user.id}
                    actorRole={organization.role}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {isAdmin ? <InvitationsCard /> : null}
    </div>
  );
}

function MemberRow({
  member,
  isSelf,
  actorRole,
}: {
  member: Member;
  isSelf: boolean;
  actorRole: MembershipRole;
}) {
  const router = useRouter();
  const changeRole = useChangeRole();
  const remove = useRemoveMember();
  const [confirming, setConfirming] = useState(false);
  const options = isSelf ? [] : assignableRoles(actorRole, member.role);
  const canRemove =
    isSelf || actorRole === "owner" || (actorRole === "admin" && member.role !== "owner");
  const error = changeRole.error ?? remove.error;

  return (
    <tr className="transition-colors hover:bg-surface-hover">
      {/* w-full + max-w-0 lets the name and email truncate instead of widening the table. */}
      <td className="w-full max-w-0 px-4 py-3">
        <div className="flex items-center gap-3">
          <span
            aria-hidden
            className="flex size-8 shrink-0 items-center justify-center rounded-full border border-border bg-surface-elevated text-[11px] font-semibold text-fg-secondary"
          >
            {initials(member.full_name)}
          </span>
          <div className="min-w-0">
            <p className="flex items-center gap-2 font-medium text-fg">
              <span className="truncate">{member.full_name}</span>
              {isSelf ? <Badge className="shrink-0">You</Badge> : null}
            </p>
            <p className="truncate text-xs text-fg-muted">{member.email}</p>
            {error ? (
              <p role="alert" className="mt-1 text-xs text-danger">
                {error.message}
              </p>
            ) : null}
          </div>
        </div>
      </td>
      <td className="px-4 py-3">
        {options.length > 0 ? (
          <Select
            aria-label={`Role for ${member.full_name}`}
            className="h-8 w-28 text-xs"
            value={member.role}
            disabled={changeRole.isPending}
            onChange={(event) =>
              changeRole.mutate({
                userId: member.user_id,
                role: event.target.value as MembershipRole,
              })
            }
          >
            {options.map((role) => (
              <option key={role} value={role}>
                {role.charAt(0).toUpperCase() + role.slice(1)}
              </option>
            ))}
          </Select>
        ) : (
          <RoleBadge role={member.role} />
        )}
      </td>
      <td className="hidden px-4 py-3 text-fg-secondary tabular sm:table-cell">
        {formatDate(member.joined_at)}
      </td>
      <td className="px-4 py-3 text-right">
        {canRemove ? (
          confirming ? (
            <span className="inline-flex items-center gap-1">
              <Button
                size="sm"
                variant="danger"
                disabled={remove.isPending}
                onClick={() =>
                  remove.mutate(member.user_id, {
                    onSuccess: () => {
                      if (isSelf) {
                        router.replace("/");
                        router.refresh();
                      }
                    },
                    onSettled: () => setConfirming(false),
                  })
                }
              >
                {remove.isPending ? <Loader2 className="animate-spin" /> : null}
                {isSelf ? "Leave" : "Remove"}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirming(false)}>
                Cancel
              </Button>
            </span>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              aria-label={isSelf ? "Leave organization" : `Remove ${member.full_name}`}
              onClick={() => setConfirming(true)}
            >
              {isSelf ? <LogOut /> : <UserMinus />}
            </Button>
          )
        ) : null}
      </td>
    </tr>
  );
}

function InviteForm({ onCreated }: { onCreated: (invitation: InvitationCreated) => void }) {
  const create = useCreateInvitation();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<CreateInvitationInput>({
    resolver: zodResolver(createInvitationSchema),
    defaultValues: { email: "", role: "member" },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      onCreated(await create.mutateAsync(values));
      reset();
    } catch (error) {
      const message = fieldErrors(error).email;
      if (message) setError("email", { message });
      else
        setFormError(error instanceof Error ? error.message : "Could not create the invitation.");
    }
  });

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle className="flex items-center gap-2">
            <Mail className="size-4 text-accent" /> Invite a teammate
          </CardTitle>
          <CardDescription>
            You&apos;ll get a single-use link to share. It works only for this email address and
            expires in 7 days. NEXUS AI doesn&apos;t send email for you.
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} noValidate className="space-y-3">
          {formError ? <FormAlert>{formError}</FormAlert> : null}
          <div className="grid gap-3 sm:grid-cols-[1fr_9rem_auto] sm:items-end">
            <Field id="invite-email" label="Email" error={errors.email?.message}>
              <Input
                {...fieldControlProps("invite-email", errors.email?.message)}
                type="email"
                autoComplete="off"
                placeholder="teammate@company.com"
                {...register("email")}
              />
            </Field>
            <Field id="invite-role" label="Role">
              <Select id="invite-role" {...register("role")}>
                <option value="admin">Admin</option>
                <option value="member">Member</option>
                <option value="viewer">Viewer</option>
              </Select>
            </Field>
            <Button type="submit" variant="primary" disabled={isSubmitting}>
              {isSubmitting ? <Loader2 className="animate-spin" /> : <Mail />}
              Create link
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function InviteLink({ invitation, onDone }: { invitation: InvitationCreated; onDone: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <Card className="border-warning/40 p-4" role="alert">
      <p className="text-[13px] font-medium text-fg">Invitation link for {invitation.email}</p>
      <p className="mt-1 text-xs text-fg-secondary">
        Copy it now and send it to them. For security it will not be shown again.
      </p>
      <div className="mt-3 flex items-center gap-2">
        <code className="flex-1 truncate rounded-md border border-border bg-bg-subtle px-3 py-2 font-mono text-xs text-fg">
          {invitation.invite_url}
        </code>
        <Button
          size="sm"
          onClick={() =>
            void navigator.clipboard.writeText(invitation.invite_url).then(() => setCopied(true))
          }
          aria-label="Copy invitation link"
        >
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone} aria-label="Dismiss">
          <X />
        </Button>
      </div>
    </Card>
  );
}

const STATUS_TONE = {
  pending: "info",
  accepted: "success",
  revoked: "neutral",
  expired: "neutral",
} as const;

function InvitationsCard() {
  const invitations = useInvitations(true);
  const revoke = useRevokeInvitation();
  if (invitations.isPending) return <Skeleton className="h-24" />;
  if (invitations.isError) return <FormAlert>{invitations.error.message}</FormAlert>;
  if (invitations.data.length === 0) return null;
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Invitations</CardTitle>
          <CardDescription>Links you&apos;ve created for this organization.</CardDescription>
        </div>
      </CardHeader>
      <ul className="divide-y divide-border border-t border-border">
        {invitations.data.map((invitation: Invitation) => (
          <li key={invitation.id} className="flex items-center gap-3 px-4 py-3 text-[13px]">
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium text-fg">{invitation.email}</p>
              <p className="text-xs text-fg-muted">
                {invitation.invited_by ? `By ${invitation.invited_by} · ` : ""}
                {invitation.status === "pending"
                  ? `expires ${formatDate(invitation.expires_at)}`
                  : `created ${formatDate(invitation.created_at)}`}
              </p>
            </div>
            <RoleBadge role={invitation.role} />
            <Badge tone={STATUS_TONE[invitation.status]}>{invitation.status}</Badge>
            {invitation.status === "pending" ? (
              <Button
                size="sm"
                variant="ghost"
                disabled={revoke.isPending}
                onClick={() => revoke.mutate(invitation.id)}
              >
                Revoke
              </Button>
            ) : null}
          </li>
        ))}
      </ul>
    </Card>
  );
}
