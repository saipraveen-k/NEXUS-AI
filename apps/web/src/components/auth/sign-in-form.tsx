"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  authResponseSchema,
  loginResultSchema,
  type MfaCodeForm,
  mfaCodeFormSchema,
  type SignInInput,
  signInSchema,
} from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/lib/api/client";
import { safeRedirectPath } from "@/lib/safe-redirect";

export function SignInForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignInInput>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: "", password: "" },
  });

  const [challenge, setChallenge] = useState<string | null>(null);

  const finish = () => {
    router.replace(safeRedirectPath(searchParams.get("next")));
    router.refresh();
  };

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const result = await apiRequest("/auth/login", {
        method: "POST",
        body: values,
        schema: loginResultSchema,
        skipAuthRefresh: true,
      });
      if ("mfa_required" in result) {
        setChallenge(result.challenge_token);
        return;
      }
      finish();
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Sign-in failed. Please try again.");
    }
  });

  if (challenge) {
    return (
      <SecondFactorStep
        challenge={challenge}
        onDone={finish}
        onRestart={() => {
          setChallenge(null);
          setFormError("That sign-in attempt expired. Enter your password again.");
        }}
      />
    );
  }

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <div className="mb-6 space-y-1">
        <h1 className="text-lg font-semibold tracking-tight text-fg">Sign in</h1>
        <p className="text-[13px] text-fg-secondary">Welcome back to your workspace.</p>
      </div>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {formError ? <FormAlert>{formError}</FormAlert> : null}
        <Field id="email" label="Email" error={errors.email?.message}>
          <Input
            {...fieldControlProps("email", errors.email?.message)}
            type="email"
            autoComplete="email"
            autoFocus
            placeholder="you@company.com"
            {...register("email")}
          />
        </Field>
        <Field
          id="password"
          label="Password"
          error={errors.password?.message}
          action={
            <Link href="/forgot-password" className="text-xs text-accent hover:underline">
              Forgot password?
            </Link>
          }
        >
          <Input
            {...fieldControlProps("password", errors.password?.message)}
            type="password"
            autoComplete="current-password"
            {...register("password")}
          />
        </Field>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          className="w-full"
          disabled={isSubmitting}
        >
          {isSubmitting ? <Loader2 className="animate-spin" /> : null}
          {isSubmitting ? "Signing in…" : "Sign in"}
        </Button>
      </form>
      <p className="mt-6 text-center text-[13px] text-fg-secondary">
        New to NEXUS AI?{" "}
        <Link
          href={
            searchParams.get("next")
              ? `/sign-up?next=${encodeURIComponent(searchParams.get("next") ?? "")}`
              : "/sign-up"
          }
          className="font-medium text-accent hover:underline"
        >
          Create an account
        </Link>
      </p>
    </div>
  );
}

function SecondFactorStep({
  challenge,
  onDone,
  onRestart,
}: {
  challenge: string;
  onDone: () => void;
  onRestart: () => void;
}) {
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<MfaCodeForm>({
    resolver: zodResolver(mfaCodeFormSchema),
    defaultValues: { code: "" },
  });

  const onSubmit = handleSubmit(async ({ code }) => {
    setFormError(null);
    try {
      await apiRequest("/auth/login/mfa", {
        method: "POST",
        body: { challenge_token: challenge, code },
        schema: authResponseSchema,
        skipAuthRefresh: true,
      });
      onDone();
    } catch (error) {
      if (error instanceof ApiError && error.code === "invalid_link") {
        onRestart();
        return;
      }
      setFormError(error instanceof ApiError ? error.message : "Sign-in failed. Please try again.");
    }
  });

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <div className="mb-6 space-y-1">
        <h1 className="text-lg font-semibold tracking-tight text-fg">Two-factor sign-in</h1>
        <p className="text-[13px] text-fg-secondary">
          Enter the 6-digit code from your authenticator app. Lost your phone? Use one of your
          recovery codes instead.
        </p>
      </div>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {formError ? <FormAlert>{formError}</FormAlert> : null}
        <Field id="code" label="Code" error={errors.code?.message}>
          <Input
            {...fieldControlProps("code", errors.code?.message)}
            autoComplete="one-time-code"
            inputMode="text"
            autoFocus
            spellCheck={false}
            placeholder="123456"
            {...register("code")}
          />
        </Field>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          className="w-full"
          disabled={isSubmitting}
        >
          {isSubmitting ? <Loader2 className="animate-spin" /> : null}
          {isSubmitting ? "Checking…" : "Continue"}
        </Button>
      </form>
    </div>
  );
}
