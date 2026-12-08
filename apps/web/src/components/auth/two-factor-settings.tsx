"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  formatTotpSecret,
  type MfaCodeForm,
  mfaCodeFormSchema,
  type MfaManageForm,
  mfaManageFormSchema,
  type MfaSetup,
  mfaSetupSchema,
  recoveryCodesSchema,
} from "@nexus/shared-types";
import { Check, Copy, Loader2, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/lib/api/client";

const passwordSchema = z.object({ password: z.string().min(1, "Enter your password.") });

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

/** Turn two-factor sign-in on or off and manage recovery codes. */
export function TwoFactorSettings() {
  const { user } = useSession();
  const router = useRouter();
  const [setup, setSetup] = useState<MfaSetup | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const [manage, setManage] = useState<"disable" | "replace" | null>(null);
  const [starting, setStarting] = useState(false);

  if (codes) {
    return (
      <RecoveryCodesView
        codes={codes}
        onDone={() => {
          setCodes(null);
          router.refresh();
        }}
      />
    );
  }
  if (setup) {
    return (
      <ConfirmSetup
        setup={setup}
        onCancel={() => setSetup(null)}
        onEnabled={(c) => {
          setSetup(null);
          setCodes(c);
        }}
      />
    );
  }
  if (user.mfa_enabled) {
    return (
      <div className="max-w-md space-y-4">
        <p className="flex items-center gap-2 text-[13px] text-fg">
          <ShieldCheck className="size-4 text-success" aria-hidden />
          <Badge tone="success">On</Badge> Signing in needs a code from your authenticator app.
        </p>
        {manage ? (
          <ManageForm
            mode={manage}
            onCancel={() => setManage(null)}
            onDone={(newCodes) => {
              setManage(null);
              if (newCodes) setCodes(newCodes);
              else router.refresh();
            }}
          />
        ) : (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => setManage("replace")}>
              New recovery codes
            </Button>
            <Button variant="ghost" onClick={() => setManage("disable")}>
              Turn off
            </Button>
          </div>
        )}
      </div>
    );
  }
  return starting ? (
    <StartSetup onCancel={() => setStarting(false)} onStarted={setSetup} />
  ) : (
    <div className="max-w-md space-y-3">
      <p className="text-[13px] text-fg-secondary">
        Off. Add a second step to signing in with an authenticator app such as Google Authenticator,
        Microsoft Authenticator or 1Password.
      </p>
      <Button variant="primary" onClick={() => setStarting(true)}>
        Turn on two-factor sign-in
      </Button>
    </div>
  );
}

function StartSetup({
  onCancel,
  onStarted,
}: {
  onCancel: () => void;
  onStarted: (setup: MfaSetup) => void;
}) {
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<{ password: string }>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { password: "" },
  });
  const onSubmit = handleSubmit(async ({ password }) => {
    setFormError(null);
    try {
      onStarted(
        await apiRequest("/auth/mfa/setup", {
          method: "POST",
          body: { password },
          schema: mfaSetupSchema,
        }),
      );
    } catch (error) {
      setFormError(errorText(error));
    }
  });
  return (
    <form onSubmit={onSubmit} noValidate className="max-w-sm space-y-4">
      {formError ? <FormAlert>{formError}</FormAlert> : null}
      <Field id="mfa-password" label="Confirm your password" error={errors.password?.message}>
        <Input
          {...fieldControlProps("mfa-password", errors.password?.message)}
          type="password"
          autoComplete="current-password"
          autoFocus
          {...register("password")}
        />
      </Field>
      <div className="flex gap-2">
        <Button type="submit" variant="primary" disabled={isSubmitting}>
          {isSubmitting ? <Loader2 className="animate-spin" /> : null}
          Continue
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function ConfirmSetup({
  setup,
  onCancel,
  onEnabled,
}: {
  setup: MfaSetup;
  onCancel: () => void;
  onEnabled: (codes: string[]) => void;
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
      const body = await apiRequest("/auth/mfa/enable", {
        method: "POST",
        body: { code },
        schema: recoveryCodesSchema,
      });
      onEnabled(body.recovery_codes);
    } catch (error) {
      setFormError(errorText(error));
    }
  });
  return (
    <div className="max-w-md space-y-4">
      <ol className="list-decimal space-y-2 pl-5 text-[13px] text-fg-secondary">
        <li>
          In your authenticator app, add an account and enter this setup key (time-based):
          <code
            data-testid="mfa-secret"
            className="mt-1.5 block rounded-md border border-border bg-surface-elevated px-3 py-2 font-mono text-[13px] tracking-wider text-fg select-all"
          >
            {formatTotpSecret(setup.secret)}
          </code>
          <span className="mt-1 block text-xs">
            On a phone you can{" "}
            <a href={setup.otpauth_uri} className="text-accent hover:underline">
              open it in your authenticator app
            </a>{" "}
            instead.
          </span>
        </li>
        <li>Enter the 6-digit code the app shows.</li>
      </ol>
      <form onSubmit={onSubmit} noValidate className="max-w-sm space-y-4">
        {formError ? <FormAlert>{formError}</FormAlert> : null}
        <Field id="mfa-code" label="Code from the app" error={errors.code?.message}>
          <Input
            {...fieldControlProps("mfa-code", errors.code?.message)}
            autoComplete="one-time-code"
            inputMode="numeric"
            autoFocus
            placeholder="123456"
            {...register("code")}
          />
        </Field>
        <div className="flex gap-2">
          <Button type="submit" variant="primary" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 className="animate-spin" /> : null}
            Turn on
          </Button>
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </form>
    </div>
  );
}

function ManageForm({
  mode,
  onCancel,
  onDone,
}: {
  mode: "disable" | "replace";
  onCancel: () => void;
  onDone: (codes: string[] | null) => void;
}) {
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<MfaManageForm>({
    resolver: zodResolver(mfaManageFormSchema),
    defaultValues: { password: "", code: "" },
  });
  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      if (mode === "disable") {
        await apiRequest("/auth/mfa/disable", {
          method: "POST",
          body: values,
          schema: z.undefined(),
        });
        onDone(null);
      } else {
        const body = await apiRequest("/auth/mfa/recovery-codes", {
          method: "POST",
          body: values,
          schema: recoveryCodesSchema,
        });
        onDone(body.recovery_codes);
      }
    } catch (error) {
      setFormError(errorText(error));
    }
  });
  return (
    <form onSubmit={onSubmit} noValidate className="max-w-sm space-y-4">
      <p className="text-[13px] text-fg-secondary">
        {mode === "disable"
          ? "Turning it off means a password alone signs you in again."
          : "Your current recovery codes will stop working."}
      </p>
      {formError ? <FormAlert>{formError}</FormAlert> : null}
      <Field id="mfa-manage-password" label="Password" error={errors.password?.message}>
        <Input
          {...fieldControlProps("mfa-manage-password", errors.password?.message)}
          type="password"
          autoComplete="current-password"
          {...register("password")}
        />
      </Field>
      <Field
        id="mfa-manage-code"
        label="Code from your app (or a recovery code)"
        error={errors.code?.message}
      >
        <Input
          {...fieldControlProps("mfa-manage-code", errors.code?.message)}
          autoComplete="one-time-code"
          {...register("code")}
        />
      </Field>
      <div className="flex gap-2">
        <Button
          type="submit"
          variant={mode === "disable" ? "danger" : "primary"}
          disabled={isSubmitting}
        >
          {isSubmitting ? <Loader2 className="animate-spin" /> : null}
          {mode === "disable" ? "Turn off two-factor sign-in" : "Replace recovery codes"}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function RecoveryCodesView({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="max-w-md space-y-4">
      <p role="status" className="text-[13px] text-fg">
        <strong>Save these recovery codes now.</strong> Each one signs you in once if you lose your
        phone. They won&apos;t be shown again.
      </p>
      <ul
        aria-label="Recovery codes"
        className="grid grid-cols-2 gap-x-6 gap-y-1 rounded-md border border-border bg-surface-elevated px-4 py-3 font-mono text-[13px] text-fg"
      >
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="flex gap-2">
        <Button
          variant="secondary"
          onClick={() => {
            void navigator.clipboard?.writeText(codes.join("\n")).then(() => setCopied(true));
          }}
        >
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
        </Button>
        <Button variant="primary" onClick={onDone}>
          I&apos;ve saved them
        </Button>
      </div>
    </div>
  );
}
