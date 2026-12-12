"use client";

import {
  type Contact,
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  DEAL_STAGE_LABEL,
  type Deal,
  type DealStage,
  dealStageSchema,
  minorToDecimal,
  parseMoney,
} from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useSaveDeal } from "@/hooks/use-crm";

import { toNull } from "./shared";

/**
 * Create or edit a deal. Amounts are typed as decimals and converted to exact
 * integer minor units (no floating point) before they reach the API.
 */
export function DealForm({
  deal,
  contacts,
  defaultContactId,
  onSaved,
}: {
  deal: Deal | null;
  contacts: Pick<Contact, "id" | "full_name" | "company">[];
  defaultContactId?: string;
  onSaved: () => void;
}) {
  const save = useSaveDeal(deal?.id ?? null);
  const [contactId, setContactId] = useState(deal?.contact_id ?? defaultContactId ?? "");
  const [title, setTitle] = useState(deal?.title ?? "");
  const [stage, setStage] = useState<DealStage>(deal?.stage ?? "new");
  const [currency, setCurrency] = useState(deal?.currency ?? DEFAULT_CURRENCY);
  const [amount, setAmount] = useState(
    deal?.amount_minor != null ? minorToDecimal(deal.amount_minor, deal.currency) : "",
  );
  const [closeOn, setCloseOn] = useState(deal?.expected_close_on ?? "");
  const [lostReason, setLostReason] = useState(deal?.lost_reason ?? "");
  const [errors, setErrors] = useState<Record<string, string>>({});

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    const code = currencyCodeSchema.safeParse(currency);
    if (!contactId) next.contact = "Choose a contact.";
    if (!title.trim()) next.title = "Name the deal.";
    if (!code.success) next.currency = code.error.issues[0]?.message ?? "Invalid currency.";
    const amountMinor =
      amount.trim() === "" || !code.success ? null : parseMoney(amount, code.data);
    if (amount.trim() !== "" && code.success && amountMinor === null) {
      next.amount = "Enter an amount like 1250.00, with no more decimals than the currency uses.";
    }
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success) return;
    save.mutate(
      {
        contact_id: contactId,
        title: title.trim(),
        stage,
        amount_minor: amountMinor,
        currency: code.data,
        expected_close_on: toNull(closeOn),
        ...(deal && stage === "lost" ? { lost_reason: lostReason.trim() } : {}),
      },
      { onSuccess: onSaved },
    );
  };

  return (
    <form onSubmit={onSubmit} className="flex max-h-[80vh] flex-col" noValidate>
      <div className="space-y-1 border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {deal ? `Edit ${deal.title}` : "New deal"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          Totals are summed exactly per currency and never converted.
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <Field id="d-contact" label="Contact" error={errors.contact}>
          <Select
            value={contactId}
            disabled={deal !== null}
            onChange={(e) => setContactId(e.target.value)}
            {...fieldControlProps("d-contact", errors.contact)}
          >
            <option value="">Choose…</option>
            {contacts.map((c) => (
              <option key={c.id} value={c.id}>
                {c.company ? `${c.full_name} (${c.company})` : c.full_name}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="d-title" label="Deal" error={errors.title}>
          <Input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Annual support contract"
            {...fieldControlProps("d-title", errors.title)}
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field id="d-amount" label="Amount (optional)" error={errors.amount}>
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="0.00"
              {...fieldControlProps("d-amount", errors.amount)}
            />
          </Field>
          <Field id="d-currency" label="Currency" error={errors.currency}>
            <Input
              value={currency}
              maxLength={3}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
              {...fieldControlProps("d-currency", errors.currency)}
            />
          </Field>
          <Field id="d-stage" label="Stage">
            <Select
              id="d-stage"
              value={stage}
              onChange={(e) => setStage(e.target.value as DealStage)}
            >
              {dealStageSchema.options.map((s) => (
                <option key={s} value={s}>
                  {DEAL_STAGE_LABEL[s]}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field id="d-close" label="Expected close (optional)">
          <Input
            id="d-close"
            type="date"
            value={closeOn}
            onChange={(e) => setCloseOn(e.target.value)}
          />
        </Field>
        {deal && stage === "lost" ? (
          <Field id="d-lost" label="Why was it lost? (optional)">
            <Input id="d-lost" value={lostReason} onChange={(e) => setLostReason(e.target.value)} />
          </Field>
        ) : null}
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            {deal ? "Save changes" : "Add deal"}
          </Button>
        </div>
      </div>
    </form>
  );
}
