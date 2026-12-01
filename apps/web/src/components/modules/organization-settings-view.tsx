"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { organizationNameSchema, organizationSchema, roleAtLeast } from "@nexus/shared-types";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Loader2, Lock } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, apiRequest } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";

import { RoleBadge } from "./role-badge";

const formSchema = z.object({ name: organizationNameSchema });
type FormValues = z.infer<typeof formSchema>;

export function OrganizationSettingsView() {
  const { organization } = useSession();
  const canEdit = roleAtLeast(organization.role, "admin");
  const queryKey = ["organizations", organization.id];
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) =>
      apiRequest(`/organizations/${organization.id}`, { schema: organizationSchema, signal }),
  });

  return (
    <div className="grid max-w-3xl gap-4">
      <Card>
        <CardHeader className="flex-col items-start gap-0.5">
          <CardTitle>General</CardTitle>
          <CardDescription>
            {canEdit
              ? "Visible to everyone in this organization."
              : "Only admins and owners can change these settings."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {query.isPending ? (
            <Skeleton className="h-16" />
          ) : query.isError ? (
            <FormAlert>{query.error.message}</FormAlert>
          ) : (
            <RenameForm
              organizationId={organization.id}
              currentName={query.data.name}
              canEdit={canEdit}
              queryKey={queryKey}
            />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-col items-start gap-0.5">
          <CardTitle>Details</CardTitle>
          <CardDescription>Identifiers for support requests and API access.</CardDescription>
        </CardHeader>
        <CardContent>
          {query.data ? (
            <dl className="divide-y divide-border text-[13px]">
              <DetailRow label="Organization ID">
                <CopyValue value={query.data.id} />
              </DetailRow>
              <DetailRow label="URL slug">
                <code className="font-mono text-xs text-fg">{query.data.slug}</code>
              </DetailRow>
              <DetailRow label="Your role">
                <RoleBadge role={query.data.role} />
              </DetailRow>
              <DetailRow label="Created">
                <span className="text-fg-secondary tabular">
                  {formatDateTime(query.data.created_at)}
                </span>
              </DetailRow>
            </dl>
          ) : (
            <Skeleton className="h-32" />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function RenameForm({
  organizationId,
  currentName,
  canEdit,
  queryKey,
}: {
  organizationId: string;
  currentName: string;
  canEdit: boolean;
  queryKey: string[];
}) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: { name: currentName },
  });

  useEffect(() => reset({ name: currentName }), [currentName, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    setSaved(false);
    try {
      const updated = await apiRequest(`/organizations/${organizationId}`, {
        method: "PATCH",
        body: values,
        schema: organizationSchema,
      });
      queryClient.setQueryData(queryKey, updated);
      reset({ name: updated.name });
      setSaved(true);
      router.refresh(); // refresh the sidebar's organization name
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Could not save changes.");
    }
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {formError ? <FormAlert>{formError}</FormAlert> : null}
      <Field id="org-name" label="Organization name" error={errors.name?.message}>
        <div className="flex gap-2">
          <Input
            {...fieldControlProps("org-name", errors.name?.message)}
            disabled={!canEdit}
            {...register("name")}
          />
          {canEdit ? (
            <Button type="submit" variant="primary" disabled={!isDirty || isSubmitting}>
              {isSubmitting ? <Loader2 className="animate-spin" /> : null}
              Save
            </Button>
          ) : (
            <span className="flex items-center px-2 text-fg-muted" title="Read-only">
              <Lock className="size-4" aria-label="Read-only" />
            </span>
          )}
        </div>
      </Field>
      {saved && !isDirty ? (
        <p role="status" className="flex items-center gap-1.5 text-xs text-success">
          <Check className="size-3.5" aria-hidden /> Saved. The change is recorded in the audit log.
        </p>
      ) : null}
    </form>
  );
}

function DetailRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 py-2.5">
      <dt className="text-fg-muted">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

function CopyValue({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <span className="flex items-center gap-1.5">
      <code className="truncate font-mono text-xs text-fg">{value}</code>
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={copied ? "Copied" : "Copy organization ID"}
        onClick={() => {
          void navigator.clipboard.writeText(value).then(() => {
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          });
        }}
      >
        {copied ? <Check className="text-success" /> : <Copy />}
      </Button>
    </span>
  );
}
