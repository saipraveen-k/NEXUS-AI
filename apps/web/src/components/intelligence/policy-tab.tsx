"use client";

import {
  DEFAULT_ROUTING_POLICY,
  type IntelligenceStatus,
  type Optimization,
  OPTIMIZATION_LABELS,
  type PrivacyPolicy,
  PRIVACY_POLICY_LABELS,
  type RegistryModel,
  roleAtLeast,
} from "@nexus/shared-types";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { SavePolicy } from "@/hooks/use-intelligence";

import { providerLabel, SaveState } from "./shared";

const OPTIMIZATION_HINT: Record<Optimization, string> = {
  balanced: "Weighs quality, reliability, tools, cost and speed together.",
  quality: "Prefers stronger models. Costs more.",
  cost: "Prefers cheaper models that can still do the task.",
  speed: "Prefers models that answer quickly.",
};

const PRIVACY_HINT: Record<PrivacyPolicy, string> = {
  standard: "Free-tier providers may read what is sent and use it for training.",
  protect_sensitive:
    "Tasks that look sensitive, and agents with customer or finance tools, skip free tiers.",
  no_free_tier: "Nothing is sent to a free tier.",
};

/** Remounted (by key) when a newer policy version arrives, so the form starts from it. */
export function PolicyTab({
  status,
  models,
  save,
}: {
  status: IntelligenceStatus;
  save: SavePolicy;
  models: RegistryModel[];
}) {
  const { organization } = useSession();
  const readOnly = !roleAtLeast(organization.role, "admin");
  const providers = status.providers.map((p) => p.id);
  const start = status.policy ?? DEFAULT_ROUTING_POLICY;

  const [mode, setMode] = useState<"adaptive" | "fixed">(start.routing_mode);
  const [optimization, setOptimization] = useState<Optimization>(start.optimization);
  const [privacy, setPrivacy] = useState<PrivacyPolicy>(start.privacy_policy);
  const [enabled, setEnabled] = useState<string[]>([...(start.enabled_providers ?? providers)]);
  const [blocked, setBlocked] = useState<string[]>([...start.excluded_models]);
  const [escalations, setEscalations] = useState(
    start.escalation_enabled ? start.max_escalations : 0,
  );
  const [failover, setFailover] = useState<boolean>(start.failover_enabled);
  const [minQuality, setMinQuality] = useState(String(start.min_quality_score));

  const quality = Number(minQuality);
  const qualityError =
    minQuality.trim() === "" || !Number.isInteger(quality) || quality < 0 || quality > 100
      ? "Enter a whole number from 0 to 100."
      : undefined;
  const providerError = enabled.length === 0 ? "Turn on at least one provider." : undefined;

  const toggle = (list: string[], value: string) =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value];

  return (
    <form
      className="max-w-3xl space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (qualityError || providerError) return;
        save.mutate({
          routing_mode: mode,
          optimization,
          privacy_policy: privacy,
          enabled_providers: enabled.length === providers.length ? null : [...enabled].sort(),
          excluded_models: [...blocked].sort(),
          escalation_enabled: escalations > 0,
          max_escalations: escalations,
          failover_enabled: failover,
          min_quality_score: quality,
        });
      }}
    >
      {readOnly ? (
        <p className="text-xs text-fg-muted">Read-only. Admins and owners can change the policy.</p>
      ) : null}
      <Card>
        <CardHeader>
          <CardTitle>Choosing a model</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field
            id="policy-mode"
            label="Adaptive routing"
            hint="When off, every agent uses the model set on its own page."
          >
            <Select
              {...fieldControlProps("policy-mode", undefined, true)}
              disabled={readOnly}
              value={mode}
              onChange={(event) => setMode(event.target.value === "fixed" ? "fixed" : "adaptive")}
            >
              <option value="adaptive">On for adaptive agents</option>
              <option value="fixed">Off for everyone</option>
            </Select>
          </Field>
          <Field
            id="policy-optimization"
            label="Optimize for"
            hint={OPTIMIZATION_HINT[optimization]}
          >
            <Select
              {...fieldControlProps("policy-optimization", undefined, true)}
              disabled={readOnly}
              value={optimization}
              onChange={(event) => setOptimization(event.target.value as Optimization)}
            >
              {Object.entries(OPTIMIZATION_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="policy-privacy" label="Privacy" hint={PRIVACY_HINT[privacy]}>
            <Select
              {...fieldControlProps("policy-privacy", undefined, true)}
              disabled={readOnly}
              value={privacy}
              onChange={(event) => setPrivacy(event.target.value as PrivacyPolicy)}
            >
              {Object.entries(PRIVACY_POLICY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field
            id="policy-quality"
            label="Minimum quality rating"
            error={qualityError}
            hint="0 to 100, as rated in the model registry. Applies to adaptive agents."
          >
            <Input
              {...fieldControlProps("policy-quality", qualityError, true)}
              type="number"
              min={0}
              max={100}
              disabled={readOnly}
              value={minQuality}
              onChange={(event) => setMinQuality(event.target.value)}
            />
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-col items-start gap-0.5">
          <CardTitle>When something goes wrong</CardTitle>
          <CardDescription>
            Refusals are never retried on another model, and no tool runs twice.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field
            id="policy-escalations"
            label="Retries on a stronger model"
            hint="Per agent run, when an answer is empty, cut off or not in the format asked for."
          >
            <Select
              {...fieldControlProps("policy-escalations", undefined, true)}
              disabled={readOnly}
              value={escalations}
              onChange={(event) => setEscalations(Number(event.target.value))}
            >
              {Array.from({ length: status.max_escalations_limit + 1 }, (_, n) => (
                <option key={n} value={n}>
                  {n === 0 ? "None" : `Up to ${n}`}
                </option>
              ))}
            </Select>
          </Field>
          <label className="flex items-start gap-2.5 text-[13px] text-fg">
            <input
              type="checkbox"
              className="mt-0.5 size-4 accent-[var(--accent)]"
              checked={failover}
              disabled={readOnly}
              onChange={() => setFailover(!failover)}
            />
            <span>
              Switch models when a provider fails
              <span className="block text-xs text-fg-muted">
                For overload, rate limits and outages. Never for a rejected key.
              </span>
            </span>
          </label>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-col items-start gap-0.5">
          <CardTitle>Models agents may use</CardTitle>
          <CardDescription>
            This applies to every agent. An agent whose fixed model is turned off here stops
            working.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {providers.map((provider) => (
            <fieldset key={provider} className="space-y-1.5">
              <legend className="sr-only">{providerLabel(provider)}</legend>
              <Check
                label={providerLabel(provider)}
                checked={enabled.includes(provider)}
                disabled={readOnly}
                onChange={() => setEnabled(toggle(enabled, provider))}
                strong
              />
              <div className="space-y-1.5 pl-6">
                {models
                  .filter((model) => model.provider === provider)
                  .map((model) => (
                    <Check
                      key={model.id}
                      label={model.display_name}
                      checked={enabled.includes(provider) && !blocked.includes(model.id)}
                      disabled={readOnly || !enabled.includes(provider)}
                      onChange={() => setBlocked(toggle(blocked, model.id))}
                    />
                  ))}
              </div>
            </fieldset>
          ))}
          {providerError ? (
            <p role="alert" className="text-xs text-danger">
              {providerError}
            </p>
          ) : null}
        </CardContent>
      </Card>

      <SaveState save={save} />
      {!readOnly ? (
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save policy"}
        </Button>
      ) : null}
    </form>
  );
}

function Check({
  label,
  strong = false,
  ...props
}: { label: string; strong?: boolean } & React.ComponentProps<"input">) {
  return (
    <label className="flex items-center gap-2.5 text-[13px] text-fg">
      <input type="checkbox" className="size-4 accent-[var(--accent)]" {...props} />
      <span className={strong ? "font-medium" : undefined}>{label}</span>
    </label>
  );
}
