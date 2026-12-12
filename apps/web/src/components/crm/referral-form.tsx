"use client";

import {
  type Contact,
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  parseMoney,
  REFERRAL_STATUS_LABEL,
  type ReferralDirection,
  type ReferralStatus,
  referralStatusSchema,
} from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useCreateReferral } from "@/hooks/use-crm";

import { localToday, toNull } from "./shared";

type ContactOption = Pick<Contact, "id" | "full_name" | "company" | "stage">;

function label(c: ContactOption) {
  return c.company ? `${c.full_name} (${c.company})` : c.full_name;
}

/** Record a referral given to or received from a partner (for example in a BNI chapter). */
export function ReferralForm({
  contacts,
  onSaved,
}: {
  contacts: ContactOption[];
  onSaved: () => void;
}) {
  const create = useCreateReferral();
  const partners = [...contacts].sort(
    (a, b) => Number(b.stage === "partner") - Number(a.stage === "partner"),
  );
  const [direction, setDirection] = useState<ReferralDirection>("received");
  const [partnerId, setPartnerId] = useState("");
  const [referredId, setReferredId] = useState("");
  const [chapter, setChapter] = useState("");
  const [status, setStatus] = useState<ReferralStatus>("open");
  const [referredOn, setReferredOn] = useState(localToday());
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState(DEFAULT_CURRENCY);
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    const code = currencyCodeSchema.safeParse(currency);
    if (!partnerId) next.partner = "Choose the partner.";
    if (!referredId) next.referred = "Choose who was referred.";
    if (partnerId && partnerId === referredId) next.referred = "Choose a different person.";
    if (!referredOn) next.date = "Enter the date.";
    else if (referredOn > localToday()) next.date = "The date can't be in the future.";
    if (!code.success) next.currency = code.error.issues[0]?.message ?? "Invalid currency.";
    const amountMinor =
      amount.trim() === "" || !code.success ? null : parseMoney(amount, code.data);
    if (amount.trim() !== "" && code.success && amountMinor === null) {
      next.amount = "Enter an amount like 1250.00.";
    }
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success) return;
    create.mutate(
      {
        direction,
        partner_contact_id: partnerId,
        referred_contact_id: referredId,
        chapter: toNull(chapter),
        status,
        amount_minor: amountMinor,
        currency: code.data,
        referred_on: referredOn,
        notes: notes.trim(),
      },
      { onSuccess: onSaved },
    );
  };

  return (
    <form onSubmit={onSubmit} className="flex max-h-[80vh] flex-col" noValidate>
      <div className="space-y-1 border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">Record a referral</DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          Both people must already be contacts. Only people record referrals; agents can&apos;t.
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <fieldset className="space-y-1.5">
          <legend className="text-[13px] font-medium text-fg">Direction</legend>
          <div className="flex gap-4 text-[13px] text-fg">
            {(["received", "given"] as const).map((d) => (
              <label key={d} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="direction"
                  value={d}
                  checked={direction === d}
                  onChange={() => setDirection(d)}
                />
                {d === "received" ? "Received from a partner" : "Given to a partner"}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="r-partner" label="Partner" error={errors.partner}>
            <Select
              value={partnerId}
              onChange={(e) => setPartnerId(e.target.value)}
              {...fieldControlProps("r-partner", errors.partner)}
            >
              <option value="">Choose…</option>
              {partners.map((c) => (
                <option key={c.id} value={c.id}>
                  {label(c)}
                </option>
              ))}
            </Select>
          </Field>
          <Field
            id="r-referred"
            label={direction === "received" ? "Referred to you" : "You referred"}
            error={errors.referred}
          >
            <Select
              value={referredId}
              onChange={(e) => setReferredId(e.target.value)}
              {...fieldControlProps("r-referred", errors.referred)}
            >
              <option value="">Choose…</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>
                  {label(c)}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="r-chapter" label="Chapter or group (optional)">
            <Input
              id="r-chapter"
              value={chapter}
              onChange={(e) => setChapter(e.target.value)}
              placeholder="BNI Downtown"
            />
          </Field>
          <Field id="r-date" label="Date" error={errors.date}>
            <Input
              type="date"
              value={referredOn}
              max={localToday()}
              onChange={(e) => setReferredOn(e.target.value)}
              {...fieldControlProps("r-date", errors.date)}
            />
          </Field>
          <Field id="r-status" label="Status">
            <Select
              id="r-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as ReferralStatus)}
            >
              {referralStatusSchema.options.map((s) => (
                <option key={s} value={s}>
                  {REFERRAL_STATUS_LABEL[s]}
                </option>
              ))}
            </Select>
          </Field>
          <div className="grid grid-cols-[1fr_5rem] gap-2">
            <Field id="r-amount" label="Business value (optional)" error={errors.amount}>
              <Input
                inputMode="decimal"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="0.00"
                {...fieldControlProps("r-amount", errors.amount)}
              />
            </Field>
            <Field id="r-currency" label="Currency" error={errors.currency}>
              <Input
                value={currency}
                maxLength={3}
                onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                {...fieldControlProps("r-currency", errors.currency)}
              />
            </Field>
          </div>
        </div>
        <Field id="r-notes" label="Notes (optional)">
          <Textarea
            id="r-notes"
            rows={3}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </Field>
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {create.isError ? <FormAlert>{create.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={create.isPending}>
            {create.isPending ? <Loader2 className="animate-spin" /> : null}
            Record referral
          </Button>
        </div>
      </div>
    </form>
  );
}
