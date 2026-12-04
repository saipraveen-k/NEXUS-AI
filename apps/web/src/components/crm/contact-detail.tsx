"use client";

import { formatMoney, type InteractionKind, roleAtLeast } from "@nexus/shared-types";
import { Bot, Loader2, Pencil, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { FormAlert } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useContact, useDeleteContact, useLogInteraction } from "@/hooks/use-crm";
import { formatDateTime } from "@/lib/format";

import { ContactForm } from "./contact-form";
import {
  ContactStageBadge,
  DealStageBadge,
  formatCalendarDate,
  LoadError,
  ReferralStatusBadge,
} from "./shared";

const KIND_LABEL: Record<InteractionKind, string> = {
  note: "Note",
  call: "Call",
  meeting: "Meeting",
  email: "Email",
  referral: "Referral",
};

/** One contact: details, history (append-only), deals and referrals. */
export function ContactDetail({
  contactId,
  onDeleted,
}: {
  contactId: string;
  onDeleted: () => void;
}) {
  const { organization } = useSession();
  const canWrite = roleAtLeast(organization.role, "member");
  const isAdmin = roleAtLeast(organization.role, "admin");
  const contact = useContact(contactId);
  const remove = useDeleteContact();
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);

  if (contact.isPending) return <Skeleton className="m-5 h-64" />;
  if (contact.isError) {
    return (
      <div className="p-5">
        <DialogTitle className="sr-only">Contact</DialogTitle>
        <LoadError what="this contact" error={contact.error} retry={() => void contact.refetch()} />
      </div>
    );
  }
  const c = contact.data;
  if (editing) return <ContactForm contact={c} onSaved={() => setEditing(false)} />;

  const facts: Array<[string, string | null]> = [
    ["Email", c.email],
    ["Phone", c.phone],
    ["Company", c.company],
    ["Job title", c.job_title],
    ["Source", c.source],
    ["Owner", c.owner?.full_name ?? null],
    ["Next follow-up", c.next_follow_up_on ? formatCalendarDate(c.next_follow_up_on) : null],
  ];

  return (
    <div className="flex max-h-[85vh] flex-col">
      <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4 pr-12">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <DialogTitle className="text-[15px] font-semibold text-fg">{c.full_name}</DialogTitle>
            <ContactStageBadge stage={c.stage} />
          </div>
          <DialogDescription className="text-[13px] text-fg-secondary">
            Added {formatDateTime(c.created_at)}
          </DialogDescription>
        </div>
        <div className="flex shrink-0 gap-1.5">
          {canWrite ? (
            <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
              <Pencil /> Edit
            </Button>
          ) : null}
          {isAdmin ? (
            <Button
              size="sm"
              variant="ghost"
              aria-label={`Delete ${c.full_name}`}
              onClick={() => setConfirming(true)}
            >
              <Trash2 />
            </Button>
          ) : null}
        </div>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
        {confirming ? (
          <div className="space-y-2 rounded-md border border-danger/30 bg-danger-subtle p-3 text-[13px] text-fg">
            <p>
              Delete {c.full_name}? Their history and deals are deleted too. This can&apos;t be
              undone.
            </p>
            {remove.isError ? <p className="text-danger">{remove.error.message}</p> : null}
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="danger"
                disabled={remove.isPending}
                onClick={() => remove.mutate(c.id, { onSuccess: onDeleted })}
              >
                Delete contact
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirming(false)}>
                Cancel
              </Button>
            </div>
          </div>
        ) : null}

        <dl className="grid gap-x-6 gap-y-2 text-[13px] sm:grid-cols-2">
          {facts.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-3 sm:block">
              <dt className="text-fg-muted">{label}</dt>
              <dd className="text-fg">{value ?? <span className="text-fg-muted">—</span>}</dd>
            </div>
          ))}
        </dl>
        {c.notes ? (
          <p className="rounded-md bg-bg-subtle p-3 text-[13px] whitespace-pre-wrap text-fg-secondary">
            {c.notes}
          </p>
        ) : null}

        <section className="space-y-2">
          <h3 className="text-[13px] font-semibold text-fg">Deals</h3>
          {c.deals.length === 0 ? (
            <p className="text-[13px] text-fg-muted">No deals.</p>
          ) : (
            <ul className="divide-y divide-border rounded-md border border-border">
              {c.deals.map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-3 px-3 py-2">
                  <span className="text-[13px] text-fg">{d.title}</span>
                  <span className="flex items-center gap-2 text-[13px] tabular">
                    {d.amount_minor != null ? formatMoney(d.amount_minor, d.currency) : null}
                    <DealStageBadge stage={d.stage} />
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {c.referrals.length > 0 ? (
          <section className="space-y-2">
            <h3 className="text-[13px] font-semibold text-fg">Referrals</h3>
            <ul className="divide-y divide-border rounded-md border border-border">
              {c.referrals.map((r) => (
                <li key={r.id} className="flex items-center justify-between gap-3 px-3 py-2">
                  <span className="text-[13px] text-fg">
                    {r.direction === "received"
                      ? `${r.partner.full_name} referred ${r.referred.full_name}`
                      : `Referred ${r.referred.full_name} to ${r.partner.full_name}`}
                    <span className="ml-2 text-fg-muted">{formatCalendarDate(r.referred_on)}</span>
                  </span>
                  <ReferralStatusBadge status={r.status} />
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        <section className="space-y-2">
          <h3 className="text-[13px] font-semibold text-fg">History</h3>
          {canWrite ? <LogInteraction contactId={c.id} /> : null}
          {c.interactions.length === 0 ? (
            <p className="text-[13px] text-fg-muted">Nothing recorded yet.</p>
          ) : (
            <ol className="space-y-2">
              {c.interactions.map((i) => (
                <li key={i.id} className="rounded-md border border-border px-3 py-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-fg-muted">
                    <Badge>{KIND_LABEL[i.kind]}</Badge>
                    <span>{formatDateTime(i.occurred_at)}</span>
                    {i.recorded_by_agent ? (
                      <Badge tone="accent" title="Written by an AI agent">
                        <Bot aria-hidden /> Agent: {i.recorded_by_agent}
                      </Badge>
                    ) : i.created_by ? (
                      <span>by {i.created_by.full_name}</span>
                    ) : null}
                  </div>
                  <p className="mt-1 text-[13px] whitespace-pre-wrap text-fg">{i.summary}</p>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </div>
  );
}

function LogInteraction({ contactId }: { contactId: string }) {
  const log = useLogInteraction(contactId);
  const [kind, setKind] = useState<InteractionKind>("note");
  const [summary, setSummary] = useState("");

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!summary.trim()) return;
    log.mutate({ kind, summary: summary.trim() }, { onSuccess: () => setSummary("") });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-2 rounded-md border border-border p-3">
      <label htmlFor="log-summary" className="sr-only">
        What happened?
      </label>
      <Textarea
        id="log-summary"
        rows={2}
        value={summary}
        onChange={(e) => setSummary(e.target.value)}
        placeholder="Log a call, meeting, email or note…"
      />
      {log.isError ? <FormAlert>{log.error.message}</FormAlert> : null}
      <div className="flex items-center justify-between gap-2">
        <Select
          aria-label="Kind"
          className="w-32"
          value={kind}
          onChange={(e) => setKind(e.target.value as InteractionKind)}
        >
          {(["note", "call", "meeting", "email"] as const).map((k) => (
            <option key={k} value={k}>
              {KIND_LABEL[k]}
            </option>
          ))}
        </Select>
        <Button type="submit" size="sm" disabled={log.isPending || !summary.trim()}>
          {log.isPending ? <Loader2 className="animate-spin" /> : null}
          Log
        </Button>
      </div>
    </form>
  );
}
