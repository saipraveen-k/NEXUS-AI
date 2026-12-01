"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  type CreateOrganizationInput,
  createOrganizationSchema,
  organizationSchema,
} from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { setActiveOrganizationCookie } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest, fieldErrors } from "@/lib/api/client";

export function CreateOrganizationForm({ submitLabel = "Create organization" }) {
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<CreateOrganizationInput>({
    resolver: zodResolver(createOrganizationSchema),
    defaultValues: { name: "" },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const organization = await apiRequest("/organizations", {
        method: "POST",
        body: values,
        schema: organizationSchema,
      });
      setActiveOrganizationCookie(organization.id);
      router.replace("/");
      router.refresh();
    } catch (error) {
      const message = fieldErrors(error).name;
      if (message) setError("name", { message });
      else
        setFormError(
          error instanceof ApiError ? error.message : "Could not create the organization.",
        );
    }
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {formError ? <FormAlert>{formError}</FormAlert> : null}
      <Field
        id="org-name"
        label="Organization name"
        error={errors.name?.message}
        hint="Your company, chapter or team. You can rename it later."
      >
        <Input
          {...fieldControlProps("org-name", errors.name?.message, true)}
          autoFocus
          autoComplete="organization"
          placeholder="Acme Consulting"
          {...register("name")}
        />
      </Field>
      <Button type="submit" variant="primary" size="lg" className="w-full" disabled={isSubmitting}>
        {isSubmitting ? <Loader2 className="animate-spin" /> : null}
        {isSubmitting ? "Creating…" : submitLabel}
      </Button>
    </form>
  );
}
