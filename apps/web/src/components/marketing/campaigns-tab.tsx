"use client";

import {
  type Campaign,
  CAMPAIGN_STATUS_LABEL,
  type CampaignStatus,
  campaignStatusSchema,
  CONTENT_STATUS_LABEL,
  contentStatusSchema,
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  formatMoney,
  minorToDecimal,
  parseMoney,
} from "@nexus/shared-types";
import { Loader2, Pencil, Plus, Target, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useCampaigns, useDeleteCampaign, useSaveCampaign } from "@/hooks/use-marketing";

import {
  CampaignStatusBadge,
  formatCalendarDate,
  LoadError,
  ResultFigures,
  TD,
  TH,
} from "./shared";

type DialogState =
  { kind: "closed" } | { kind: "detail"; id: string } | { kind: "edit"; campaign: Campaign | null };

export function CampaignsTab({ canWrite, isAdmin }: { canWrite: boolean; isAdmin: boolean }) {
  const campaigns = useCampaigns();
  const [dialog, setDialog] = useState<DialogState>({ kind: "closed" });
  const close = () => setDialog({ kind: "closed" });
  const current =
    dialog.kind === "detail" ? (campaigns.data?.find((c) => c.id === dialog.id) ?? null) : null;

  return (
    <div className="space-y-4">
      {canWrite ? (
        <div className="flex justify-end">
          <Button
            size="sm"
            variant="primary"
            onClick={() => setDialog({ kind: "edit", campaign: null })}
          >
            <Plus /> Campaign
          </Button>
        </div>
      ) : null}

      {campaigns.isPending ? (
        <Skeleton className="h-48" />
      ) : campaigns.isError ? (
        <LoadError
          what="campaigns"
          error={campaigns.error}
          retry={() => void campaigns.refetch()}
        />
      ) : campaigns.data.length === 0 ? (
        <Card>
          <EmptyState
            icon={Target}
            title="No campaigns yet"
            description="A campaign groups content around one objective, with optional dates and budget."
          />
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead className="border-b border-border bg-bg-subtle text-left text-fg-secondary">
              <tr>
                <th className={TH}>Campaign</th>
                <th className={TH}>Status</th>
                <th className={TH}>Dates</th>
                <th className={`${TH} text-right`}>Budget</th>
                <th className={`${TH} text-right`}>Content</th>
                <th className={`${TH} text-right`}>Recorded spend</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {campaigns.data.map((c) => (
                <tr key={c.id}>
                  <td className={TD}>
                    <button
                      type="button"
                      className="font-medium text-fg hover:underline"
                      onClick={() => setDialog({ kind: "detail", id: c.id })}
                    >
                      {c.name}
                    </button>
                  </td>
                  <td className={TD}>
                    <CampaignStatusBadge status={c.status} />
                  </td>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    <CampaignDates campaign={c} />
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {c.budget_minor === null ? (
                      <span className="text-fg-muted">—</span>
                    ) : (
                      formatMoney(c.budget_minor, c.currency)
                    )}
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {Object.values(c.content_counts).reduce((a, b) => a + b, 0)}
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {c.results.spend.length === 0 ? (
                      <span className="text-fg-muted">—</span>
                    ) : (
                      c.results.spend.map((s) => (
                        <span key={s.currency} className="block">
                          {formatMoney(s.amount_minor, s.currency)}
                        </span>
                      ))
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Dialog open={dialog.kind !== "closed"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="top-[5vh] max-w-2xl">
          {dialog.kind === "edit" ? (
            <CampaignForm campaign={dialog.campaign} onSaved={close} />
          ) : current ? (
            <CampaignDetail
              campaign={current}
              canWrite={canWrite}
              isAdmin={isAdmin}
              onEdit={() => setDialog({ kind: "edit", campaign: current })}
              onDeleted={close}
            />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function CampaignDates({ campaign }: { campaign: Campaign }) {
  if (!campaign.start_on && !campaign.end_on) return <span className="text-fg-muted">—</span>;
  return (
    <>
      {campaign.start_on ? formatCalendarDate(campaign.start_on) : "…"} –{" "}
      {campaign.end_on ? formatCalendarDate(campaign.end_on) : "…"}
    </>
  );
}

function CampaignDetail({
  campaign,
  canWrite,
  isAdmin,
  onEdit,
  onDeleted,
}: {
  campaign: Campaign;
  canWrite: boolean;
  isAdmin: boolean;
  onEdit: () => void;
  onDeleted: () => void;
}) {
  const remove = useDeleteCampaign();
  const contentTotal = Object.values(campaign.content_counts).reduce((a, b) => a + b, 0);
  return (
    <div className="flex max-h-[85vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <div className="flex items-center gap-2">
          <DialogTitle className="text-[15px] font-semibold text-fg">{campaign.name}</DialogTitle>
          <CampaignStatusBadge status={campaign.status} />
        </div>
        <DialogDescription className="text-[13px] text-fg-secondary">
          <CampaignDates campaign={campaign} />
          {campaign.budget_minor !== null
            ? ` · budget ${formatMoney(campaign.budget_minor, campaign.currency)}`
            : ""}
          {campaign.owner ? ` · owner ${campaign.owner.full_name}` : ""}
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-[13px]">
        {campaign.objective ? (
          <p className="whitespace-pre-wrap text-fg">{campaign.objective}</p>
        ) : (
          <p className="text-fg-muted">No objective written yet.</p>
        )}
        <section className="space-y-1.5">
          <h3 className="font-medium text-fg">Content</h3>
          {contentTotal === 0 ? (
            <p className="text-fg-muted">No content in this campaign yet.</p>
          ) : (
            <p className="text-fg-secondary">
              {contentStatusSchema.options
                .filter((s) => (campaign.content_counts[s] ?? 0) > 0)
                .map(
                  (s) => `${campaign.content_counts[s]} ${CONTENT_STATUS_LABEL[s].toLowerCase()}`,
                )
                .join(" · ")}
            </p>
          )}
        </section>
        <section className="space-y-1.5">
          <h3 className="font-medium text-fg">Recorded results</h3>
          <ResultFigures totals={campaign.results} />
        </section>
        {remove.error ? <FormAlert>{remove.error.message}</FormAlert> : null}
      </div>
      {canWrite ? (
        <div className="flex justify-end gap-2 border-t border-border px-5 py-4">
          {isAdmin ? (
            <Button
              variant="ghost"
              disabled={remove.isPending || contentTotal > 0}
              title={contentTotal > 0 ? "Remove or move its content first" : undefined}
              onClick={() => remove.mutate(campaign.id, { onSuccess: onDeleted })}
            >
              <Trash2 /> Delete
            </Button>
          ) : null}
          <Button onClick={onEdit}>
            <Pencil /> Edit
          </Button>
        </div>
      ) : null}
    </div>
  );
}

function CampaignForm({ campaign, onSaved }: { campaign: Campaign | null; onSaved: () => void }) {
  const save = useSaveCampaign(campaign?.id ?? null);
  const [name, setName] = useState(campaign?.name ?? "");
  const [objective, setObjective] = useState(campaign?.objective ?? "");
  const [status, setStatus] = useState<CampaignStatus>(campaign?.status ?? "planned");
  const [startOn, setStartOn] = useState(campaign?.start_on ?? "");
  const [endOn, setEndOn] = useState(campaign?.end_on ?? "");
  const [currency, setCurrency] = useState(campaign?.currency ?? DEFAULT_CURRENCY);
  const [budget, setBudget] = useState(
    campaign?.budget_minor != null ? minorToDecimal(campaign.budget_minor, campaign.currency) : "",
  );
  const [errors, setErrors] = useState<Record<string, string>>({});

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    const code = currencyCodeSchema.safeParse(currency.trim().toUpperCase());
    const budgetMinor =
      budget.trim() === "" || !code.success ? null : parseMoney(budget, code.data);
    if (!name.trim()) next.name = "Give the campaign a name.";
    if (!code.success) next.currency = "A three-letter code like INR.";
    if (budget.trim() !== "" && code.success && (budgetMinor === null || budgetMinor < 0)) {
      next.budget = "An amount like 2500.00, or leave it empty.";
    }
    if (startOn && endOn && endOn < startOn) next.end = "The end can't be before the start.";
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success) return;
    save.mutate(
      {
        name: name.trim(),
        objective: objective.trim(),
        status,
        start_on: startOn || null,
        end_on: endOn || null,
        budget_minor: budgetMinor,
        currency: code.data,
      },
      { onSuccess: onSaved },
    );
  };

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-h-[85vh] flex-col">
      <div className="border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {campaign ? "Edit campaign" : "New campaign"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          The budget is your plan. Spend comes only from results your team records.
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <Field id="c-name" label="Name" error={errors.name}>
          <Input
            {...fieldControlProps("c-name", errors.name)}
            maxLength={160}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </Field>
        <Field id="c-objective" label="Objective">
          <Textarea
            id="c-objective"
            rows={3}
            maxLength={5000}
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field id="c-status" label="Status">
            <Select
              id="c-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as CampaignStatus)}
            >
              {campaignStatusSchema.options.map((s) => (
                <option key={s} value={s}>
                  {CAMPAIGN_STATUS_LABEL[s]}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="c-start" label="Starts">
            <Input
              id="c-start"
              type="date"
              value={startOn}
              onChange={(e) => setStartOn(e.target.value)}
            />
          </Field>
          <Field id="c-end" label="Ends" error={errors.end}>
            <Input
              {...fieldControlProps("c-end", errors.end)}
              type="date"
              value={endOn}
              onChange={(e) => setEndOn(e.target.value)}
            />
          </Field>
        </div>
        <div className="grid gap-3 sm:grid-cols-[1fr_8rem]">
          <Field id="c-budget" label="Budget (optional)" error={errors.budget}>
            <Input
              {...fieldControlProps("c-budget", errors.budget)}
              inputMode="decimal"
              placeholder="2500.00"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </Field>
          <Field id="c-currency" label="Currency" error={errors.currency}>
            <Input
              {...fieldControlProps("c-currency", errors.currency)}
              maxLength={3}
              value={currency}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
            />
          </Field>
        </div>
        {save.error ? <FormAlert>{save.error.message}</FormAlert> : null}
      </div>
      <div className="flex justify-end gap-2 border-t border-border px-5 py-4">
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? <Loader2 className="animate-spin" /> : null}
          {campaign ? "Save" : "Create campaign"}
        </Button>
      </div>
    </form>
  );
}
