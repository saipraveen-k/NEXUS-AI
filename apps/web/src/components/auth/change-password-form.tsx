"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  type ChangePasswordInput,
  changePasswordResultSchema,
  changePasswordSchema,
} from "@nexus/shared-types";
import { CheckCircle2, Loader2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/lib/api/client";

export function ChangePasswordForm() {
  const [result, setResult] = useState<number | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordInput>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: "", password: "", confirm: "" },
  });

  const onSubmit = handleSubmit(async ({ current_password, password }) => {
    setFormError(null);
    setResult(null);
    try {
      const body = await apiRequest("/auth/password/change", {
        method: "POST",
        body: { current_password, password },
        schema: changePasswordResultSchema,
      });
      setResult(body.other_sessions_signed_out);
      reset();
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Something went wrong. Try again.");
    }
  });

  return (
    <form onSubmit={onSubmit} noValidate className="max-w-sm space-y-4">
      {formError ? <FormAlert>{formError}</FormAlert> : null}
      {result !== null ? (
        <p role="status" className="flex gap-2 text-[13px] text-fg">
          <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
          Password changed.{" "}
          {result === 0
            ? "No other devices were signed in."
            : `${result} other ${result === 1 ? "device was" : "devices were"} signed out.`}
        </p>
      ) : null}
      <Field
        id="current_password"
        label="Current password"
        error={errors.current_password?.message}
      >
        <Input
          {...fieldControlProps("current_password", errors.current_password?.message)}
          type="password"
          autoComplete="current-password"
          {...register("current_password")}
        />
      </Field>
      <Field id="new_password" label="New password" error={errors.password?.message}>
        <Input
          {...fieldControlProps("new_password", errors.password?.message)}
          type="password"
          autoComplete="new-password"
          {...register("password")}
        />
      </Field>
      <Field id="confirm_password" label="Repeat the new password" error={errors.confirm?.message}>
        <Input
          {...fieldControlProps("confirm_password", errors.confirm?.message)}
          type="password"
          autoComplete="new-password"
          {...register("confirm")}
        />
      </Field>
      <Button type="submit" variant="primary" disabled={isSubmitting}>
        {isSubmitting ? <Loader2 className="animate-spin" /> : null}
        Change password
      </Button>
    </form>
  );
}
