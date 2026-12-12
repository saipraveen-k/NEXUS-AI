"use client";

import {
  CHANNEL_LABEL,
  type Channel,
  channelSchema,
  CONTENT_STATUS_LABEL,
  type ContentDetail,
  type ContentStatus,
  contentStatusSchema,
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  formatMoney,
  parseCount,
  parseMoney,
} from "@nexus/shared-types";
import { ExternalLink, FileText, Loader2, Pencil, Plus, Trash2 } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  type ContentFilters,
  useAddResult,
  useCampaigns,
  useContentAction,
  useContentDetail,
  useContentList,
  useDeleteContent,
  useDeleteResult,
  useSaveContent,
} from "@/hooks/use-marketing";

import {
  AgentBadge,
  ContentStatusBadge,
  formatCalendarDate,
  formatDateTime,
  fromLocalInput,
  LoadError,
  localToday,
  ResultFigures,
  TD,
  TH,
  toLocalInput,
} from "./shared";

export type ContentDialogState =
  | { kind: "closed" }
  | { kind: "detail"; id: string }
  | { kind: "edit"; content: ContentDetail | null };

export function ContentTab({ canWrite, isAdmin }: { canWrite: boolean; isAdmin: boolean }) {
  const [filters, setFilters] = useState<ContentFilters>({});
  const content = useContentList(filters);
  const campaigns = useCampaigns();
  const [dialog, setDialog] = useState<ContentDialogState>({ kind: "closed" });
  const filtered = Boolean(filters.campaignId || filters.status || filters.channel || filters.q);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Input
            aria-label="Search content"
            placeholder="Search title or text"
            className="w-56"
            value={filters.q ?? ""}
            onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          />
          <Select
            aria-label="Campaign"
            className="w-44"
            value={filters.campaignId ?? ""}
            onChange={(e) => setFilters({ ...filters, campaignId: e.target.value })}
          >
            <option value="">All campaigns</option>
            {campaigns.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Status"
            className="w-36"
            value={filters.status ?? ""}
            onChange={(e) => setFilters({ ...filters, status: e.target.value as ContentStatus })}
          >
            <option value="">All statuses</option>
            {contentStatusSchema.options.map((s) => (
              <option key={s} value={s}>
                {CONTENT_STATUS_LABEL[s]}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Channel"
            className="w-36"
            value={filters.channel ?? ""}
            onChange={(e) => setFilters({ ...filters, channel: e.target.value as Channel })}
          >
            <option value="">All channels</option>
            {channelSchema.options.map((c) => (
              <option key={c} value={c}>
                {CHANNEL_LABEL[c]}
              </option>
            ))}
          </Select>
        </div>
        {canWrite ? (
          <Button
            size="sm"
            variant="primary"
            onClick={() => setDialog({ kind: "edit", content: null })}
          >
            <Plus /> Content
          </Button>
        ) : null}
      </div>

      {content.isPending ? (
        <Skeleton className="h-48" />
      ) : content.isError ? (
        <LoadError what="content" error={content.error} retry={() => void content.refetch()} />
      ) : content.data.length === 0 ? (
        <Card>
          <EmptyState
            icon={FileText}
            title={filtered ? "No content matches these filters" : "No content yet"}
            description="Write a draft yourself, or ask the Marketing Agent to draft one. Every piece needs an admin's approval of its exact text before it can be scheduled."
          />
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead className="border-b border-border bg-bg-subtle text-left text-fg-secondary">
              <tr>
                <th className={TH}>Title</th>
                <th className={TH}>Channel</th>
                <th className={TH}>Campaign</th>
                <th className={TH}>Status</th>
                <th className={TH}>When</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {content.data.map((item) => (
                <tr key={item.id}>
                  <td className={TD}>
                    <button
                      type="button"
                      className="text-left font-medium text-fg hover:underline"
                      onClick={() => setDialog({ kind: "detail", id: item.id })}
                    >
                      {item.title}
                    </button>
                    {item.agent_name ? (
                      <span className="ml-2">
                        <AgentBadge name={item.agent_name} />
                      </span>
                    ) : null}
                  </td>
                  <td className={`${TD} text-fg-secondary`}>{CHANNEL_LABEL[item.channel]}</td>
                  <td className={`${TD} text-fg-secondary`}>
                    {item.campaign?.name ?? <span className="text-fg-muted">—</span>}
                  </td>
                  <td className={TD}>
                    <ContentStatusBadge status={item.status} />
                  </td>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    {item.published_at
                      ? formatDateTime(item.published_at)
                      : item.scheduled_for
                        ? formatDateTime(item.scheduled_for)
                        : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <ContentDialog state={dialog} onChange={setDialog} canWrite={canWrite} isAdmin={isAdmin} />
    </div>
  );
}

/** Detail and edit dialog for one piece of content; shared by the list and the calendar. */
export function ContentDialog({
  state,
  onChange,
  canWrite,
  isAdmin,
}: {
  state: ContentDialogState;
  onChange: (next: ContentDialogState) => void;
  canWrite: boolean;
  isAdmin: boolean;
}) {
  const close = () => onChange({ kind: "closed" });
  return (
    <Dialog open={state.kind !== "closed"} onOpenChange={(open) => !open && close()}>
      <DialogContent className="top-[5vh] max-w-2xl">
        {state.kind === "edit" ? (
          <ContentForm content={state.content} onSaved={(id) => onChange({ kind: "detail", id })} />
        ) : state.kind === "detail" ? (
          <ContentDetailView
            id={state.id}
            canWrite={canWrite}
            isAdmin={isAdmin}
            onEdit={(content) => onChange({ kind: "edit", content })}
            onDeleted={close}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

type Panel = "none" | "review" | "schedule" | "publish" | "result";

function ContentDetailView({
  id,
  canWrite,
  isAdmin,
  onEdit,
  onDeleted,
}: {
  id: string;
  canWrite: boolean;
  isAdmin: boolean;
  onEdit: (content: ContentDetail) => void;
  onDeleted: () => void;
}) {
  const detail = useContentDetail(id);
  const action = useContentAction();
  const remove = useDeleteContent();
  const removeResult = useDeleteResult();
  const [panel, setPanel] = useState<Panel>("none");

  if (detail.isPending) {
    return (
      <div className="p-5">
        <DialogTitle className="sr-only">Loading content</DialogTitle>
        <Skeleton className="h-48" />
      </div>
    );
  }
  if (detail.isError) {
    return (
      <div className="p-5">
        <DialogTitle className="sr-only">Content</DialogTitle>
        <LoadError what="this content" error={detail.error} retry={() => void detail.refetch()} />
      </div>
    );
  }
  const c = detail.data;
  const error = action.error ?? remove.error ?? removeResult.error;
  const editable = !["published", "cancelled"].includes(c.status);
  const done = () => setPanel("none");

  return (
    <div className="flex max-h-[85vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <div className="flex flex-wrap items-center gap-2">
          <DialogTitle className="text-[15px] font-semibold text-fg">{c.title}</DialogTitle>
          <ContentStatusBadge status={c.status} />
          {c.agent_name ? <AgentBadge name={c.agent_name} /> : null}
        </div>
        <DialogDescription className="text-[13px] text-fg-secondary">
          {CHANNEL_LABEL[c.channel]}
          {c.campaign ? ` · ${c.campaign.name}` : ""}
          {c.created_by ? ` · created by ${c.created_by.full_name}` : ""}
        </DialogDescription>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-[13px]">
        {c.body ? (
          <div className="rounded-md border border-border bg-bg-subtle px-3 py-2 whitespace-pre-wrap text-fg">
            {c.body}
          </div>
        ) : (
          <p className="text-fg-muted">No text yet. Add it before submitting for review.</p>
        )}

        <StatusNote content={c} />

        {panel === "review" ? (
          <ReviewPanel content={c} onDone={done} onCancel={done} />
        ) : panel === "schedule" ? (
          <SchedulePanel content={c} onDone={done} onCancel={done} />
        ) : panel === "publish" ? (
          <PublishPanel content={c} onDone={done} onCancel={done} />
        ) : panel === "result" ? (
          <ResultPanel content={c} onDone={done} onCancel={done} />
        ) : null}

        {c.status === "published" ? (
          <section className="space-y-2">
            <h3 className="font-medium text-fg">Recorded results</h3>
            <ResultFigures totals={c.totals} />
            {c.results.length > 0 ? (
              <table className="w-full">
                <thead className="text-left text-xs text-fg-secondary">
                  <tr>
                    <th className="pb-1 font-medium">Period</th>
                    <th className="pb-1 pl-3 text-right font-medium">Impr.</th>
                    <th className="pb-1 pl-3 text-right font-medium">Clicks</th>
                    <th className="pb-1 pl-3 text-right font-medium">Conv.</th>
                    <th className="pb-1 pl-3 text-right font-medium">Spend</th>
                    <th className="pb-1 pl-3 font-medium">Source</th>
                    {isAdmin ? <th className="sr-only">Actions</th> : null}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {c.results.map((r) => (
                    <tr key={r.id}>
                      <td className="py-1.5 whitespace-nowrap">
                        {formatCalendarDate(r.period_start)} – {formatCalendarDate(r.period_end)}
                      </td>
                      <td className="py-1.5 pl-3 text-right tabular">{fmtCount(r.impressions)}</td>
                      <td className="py-1.5 pl-3 text-right tabular">{fmtCount(r.clicks)}</td>
                      <td className="py-1.5 pl-3 text-right tabular">{fmtCount(r.conversions)}</td>
                      <td className="py-1.5 pl-3 text-right tabular">
                        {r.spend_minor === null ? "—" : formatMoney(r.spend_minor, r.currency)}
                      </td>
                      <td className="py-1.5 pl-3 text-fg-secondary" title={r.note || undefined}>
                        {r.source}
                        {r.created_by ? ` · ${r.created_by.full_name}` : ""}
                      </td>
                      {isAdmin ? (
                        <td className="py-1.5 text-right">
                          <Button
                            size="icon-sm"
                            variant="ghost"
                            aria-label="Delete this result"
                            title="Delete this result (to correct it, delete and re-enter)"
                            disabled={removeResult.isPending}
                            onClick={() => removeResult.mutate(r.id)}
                          >
                            <Trash2 />
                          </Button>
                        </td>
                      ) : null}
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : null}
          </section>
        ) : null}

        {error ? <FormAlert>{error.message}</FormAlert> : null}
      </div>

      {panel === "none" && (canWrite || isAdmin) ? (
        <div className="flex flex-wrap justify-end gap-2 border-t border-border px-5 py-4">
          {isAdmin && c.status !== "published" ? (
            <Button
              variant="ghost"
              disabled={remove.isPending}
              onClick={() => remove.mutate(c.id, { onSuccess: onDeleted })}
            >
              <Trash2 /> Delete
            </Button>
          ) : null}
          {canWrite && editable ? (
            <>
              <Button
                variant="ghost"
                disabled={action.isPending}
                onClick={() => action.mutate({ id: c.id, action: "cancel" })}
              >
                Cancel content
              </Button>
              <Button onClick={() => onEdit(c)}>
                <Pencil /> Edit
              </Button>
            </>
          ) : null}
          {canWrite && (c.status === "idea" || c.status === "draft") ? (
            <Button
              variant="primary"
              disabled={action.isPending || !c.body.trim()}
              title={!c.body.trim() ? "Add text first" : undefined}
              onClick={() => action.mutate({ id: c.id, action: "submit" })}
            >
              Submit for review
            </Button>
          ) : null}
          {isAdmin && c.status === "in_review" ? (
            <Button variant="primary" onClick={() => setPanel("review")}>
              Review
            </Button>
          ) : null}
          {canWrite && (c.status === "approved" || c.status === "scheduled") ? (
            <>
              <Button onClick={() => setPanel("schedule")}>
                {c.status === "scheduled" ? "Change schedule" : "Schedule"}
              </Button>
              <Button variant="primary" onClick={() => setPanel("publish")}>
                Record as published
              </Button>
            </>
          ) : null}
          {canWrite && c.status === "published" ? (
            <Button variant="primary" onClick={() => setPanel("result")}>
              <Plus /> Record results
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

const fmtCount = (value: number | null) => (value === null ? "—" : value.toLocaleString());

function StatusNote({ content: c }: { content: ContentDetail }) {
  const lines: string[] = [];
  if (c.status === "in_review") lines.push("Waiting for an admin to approve or send it back.");
  if (c.review_note && (c.status === "draft" || c.status === "idea")) {
    lines.push(`Sent back: ${c.review_note}`);
  }
  if (c.approved_by && c.approved_at && ["approved", "scheduled", "published"].includes(c.status)) {
    lines.push(
      `Approved by ${c.approved_by.full_name} on ${formatDateTime(c.approved_at)} — for exactly this text.`,
    );
  }
  if (c.approval_outdated) {
    lines.push("This text changed after it was approved, so that approval no longer applies.");
  }
  if (c.status === "approved" || c.status === "scheduled") {
    lines.push("Editing it now returns it to draft and needs a new approval.");
  }
  if (c.status === "scheduled" && c.scheduled_for) {
    lines.push(
      `Planned for ${formatDateTime(c.scheduled_for)}. NEXUS doesn't post it: publish it on ${
        CHANNEL_LABEL[c.channel]
      } yourself, then record it here.`,
    );
  }
  if (c.status === "published" && c.published_at) {
    lines.push(`Published ${formatDateTime(c.published_at)}.`);
  }
  if (lines.length === 0 && !c.published_url) return null;
  return (
    <div className="space-y-1 text-fg-secondary">
      {lines.map((line) => (
        <p key={line}>{line}</p>
      ))}
      {c.published_url ? (
        <a
          href={c.published_url}
          target="_blank"
          rel="noopener noreferrer nofollow"
          className="inline-flex items-center gap-1 text-accent hover:underline"
        >
          {c.published_url} <ExternalLink className="size-3.5" aria-hidden />
        </a>
      ) : null}
    </div>
  );
}

interface PanelProps {
  content: ContentDetail;
  onDone: () => void;
  onCancel: () => void;
}

function PanelFrame({
  title,
  children,
  onCancel,
  submit,
}: {
  title: string;
  children: ReactNode;
  onCancel: () => void;
  submit: ReactNode;
}) {
  return (
    <section className="space-y-3 rounded-md border border-border p-3">
      <h3 className="font-medium text-fg">{title}</h3>
      {children}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onCancel}>
          Back
        </Button>
        {submit}
      </div>
    </section>
  );
}

function ReviewPanel({ content: c, onDone, onCancel }: PanelProps) {
  const action = useContentAction();
  const [note, setNote] = useState("");
  const decide = (approve: boolean) =>
    // The hash of the text on screen: if it changed meanwhile, the server refuses the approval.
    action.mutate(
      { id: c.id, action: "review", approve, content_hash: c.content_hash, note: note.trim() },
      { onSuccess: onDone },
    );
  return (
    <PanelFrame
      title="Review"
      onCancel={onCancel}
      submit={
        <>
          <Button
            disabled={action.isPending || !note.trim()}
            title={!note.trim() ? "Say what needs to change" : undefined}
            onClick={() => decide(false)}
          >
            Send back
          </Button>
          <Button variant="primary" disabled={action.isPending} onClick={() => decide(true)}>
            {action.isPending ? <Loader2 className="animate-spin" /> : null}
            Approve this text
          </Button>
        </>
      }
    >
      <p className="text-fg-secondary">
        Approval covers exactly the channel, title and text shown above. Any later edit needs a new
        approval.
      </p>
      <Field id="r-note" label="Note (required to send back)">
        <Textarea
          id="r-note"
          rows={2}
          maxLength={1000}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </Field>
      {action.error ? <FormAlert>{action.error.message}</FormAlert> : null}
    </PanelFrame>
  );
}

function SchedulePanel({ content: c, onDone, onCancel }: PanelProps) {
  const action = useContentAction();
  // When the panel opened; the server re-checks "in the future" when saving.
  const [openedAt] = useState(() => Date.now());
  const [when, setWhen] = useState(() =>
    c.scheduled_for
      ? toLocalInput(new Date(c.scheduled_for))
      : toLocalInput(new Date(openedAt + 24 * 3600_000)),
  );
  const iso = fromLocalInput(when);
  const future = iso !== null && new Date(iso).getTime() > openedAt;
  return (
    <PanelFrame
      title="Schedule"
      onCancel={onCancel}
      submit={
        <>
          {c.status === "scheduled" ? (
            <Button
              disabled={action.isPending}
              onClick={() =>
                action.mutate(
                  { id: c.id, action: "schedule", scheduled_for: null },
                  { onSuccess: onDone },
                )
              }
            >
              Unschedule
            </Button>
          ) : null}
          <Button
            variant="primary"
            disabled={action.isPending || !future}
            onClick={() =>
              action.mutate(
                { id: c.id, action: "schedule", scheduled_for: iso },
                { onSuccess: onDone },
              )
            }
          >
            Save schedule
          </Button>
        </>
      }
    >
      <p className="text-fg-secondary">
        A plan for your calendar. NEXUS won&apos;t post it at this time; whoever publishes it
        records that here.
      </p>
      <Field
        id="s-when"
        label="Planned for (your time zone)"
        error={!future ? "Choose a time in the future." : undefined}
      >
        <Input
          {...fieldControlProps("s-when", !future ? "x" : undefined)}
          type="datetime-local"
          value={when}
          onChange={(e) => setWhen(e.target.value)}
        />
      </Field>
      {action.error ? <FormAlert>{action.error.message}</FormAlert> : null}
    </PanelFrame>
  );
}

function PublishPanel({ content: c, onDone, onCancel }: PanelProps) {
  const action = useContentAction();
  const [when, setWhen] = useState(toLocalInput(new Date()));
  const [url, setUrl] = useState("");
  const iso = fromLocalInput(when);
  const validUrl = url.trim() === "" || /^https?:\/\/\S+$/i.test(url.trim());
  return (
    <PanelFrame
      title="Record as published"
      onCancel={onCancel}
      submit={
        <Button
          variant="primary"
          disabled={action.isPending || iso === null || !validUrl}
          onClick={() =>
            action.mutate(
              { id: c.id, action: "published", published_at: iso, url: url.trim() || null },
              { onSuccess: onDone },
            )
          }
        >
          Record
        </Button>
      }
    >
      <p className="text-fg-secondary">
        Confirm that someone published this approved text on {CHANNEL_LABEL[c.channel]}. Afterwards
        only admins can change it.
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field id="p-when" label="Published at">
          <Input
            id="p-when"
            type="datetime-local"
            value={when}
            onChange={(e) => setWhen(e.target.value)}
          />
        </Field>
        <Field
          id="p-url"
          label="Link (optional)"
          error={validUrl ? undefined : "A full link starting with https://"}
        >
          <Input
            {...fieldControlProps("p-url", validUrl ? undefined : "x")}
            type="url"
            placeholder="https://"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </Field>
      </div>
      {action.error ? <FormAlert>{action.error.message}</FormAlert> : null}
    </PanelFrame>
  );
}

function ResultPanel({ content: c, onDone, onCancel }: PanelProps) {
  const add = useAddResult(c.id);
  const publishedDay = c.published_at ? toLocalInput(new Date(c.published_at)).slice(0, 10) : "";
  const [start, setStart] = useState(publishedDay || localToday());
  const [end, setEnd] = useState(localToday());
  const [impressions, setImpressions] = useState("");
  const [clicks, setClicks] = useState("");
  const [conversions, setConversions] = useState("");
  const [spend, setSpend] = useState("");
  const [currency, setCurrency] = useState(DEFAULT_CURRENCY);
  const [source, setSource] = useState("");
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    const values = {
      impressions: parseCount(impressions),
      clicks: parseCount(clicks),
      conversions: parseCount(conversions),
    };
    for (const [key, value] of Object.entries(values)) {
      if (value === undefined) next[key] = "A whole number, or leave it empty.";
    }
    const code = currencyCodeSchema.safeParse(currency.trim().toUpperCase());
    const spendMinor = spend.trim() === "" || !code.success ? null : parseMoney(spend, code.data);
    if (!code.success) next.currency = "A three-letter code.";
    if (spend.trim() !== "" && code.success && spendMinor === null) {
      next.spend = "An amount like 120.00.";
    }
    if (!start || !end || end < start) next.period = "The period must end on or after it starts.";
    if (!source.trim()) next.source = "Where these figures come from, e.g. LinkedIn analytics.";
    const { impressions: i, clicks: k, conversions: v } = values;
    if (i === null && k === null && v === null && spendMinor === null && !next.spend) {
      next.form = "Enter at least one figure.";
    }
    if (typeof i === "number" && typeof k === "number" && k > i) {
      next.clicks = "Clicks can't exceed impressions.";
    }
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success) return;
    add.mutate(
      {
        period_start: start,
        period_end: end,
        impressions: i ?? null,
        clicks: k ?? null,
        conversions: v ?? null,
        spend_minor: spendMinor,
        currency: code.data,
        source: source.trim(),
        note: note.trim(),
      },
      { onSuccess: onDone },
    );
  };

  const countField = (id: string, label: string, value: string, set: (v: string) => void) => (
    <Field id={`res-${id}`} label={label} error={errors[id]}>
      <Input
        {...fieldControlProps(`res-${id}`, errors[id])}
        inputMode="numeric"
        value={value}
        onChange={(e) => set(e.target.value)}
      />
    </Field>
  );

  return (
    <form onSubmit={submit} noValidate>
      <PanelFrame
        title="Record results"
        onCancel={onCancel}
        submit={
          <Button type="submit" variant="primary" disabled={add.isPending}>
            {add.isPending ? <Loader2 className="animate-spin" /> : null}
            Save results
          </Button>
        }
      >
        <p className="text-fg-secondary">
          Copy figures from the channel&apos;s own analytics. Leave a measure empty if you
          don&apos;t have it — it stays blank rather than counting as zero.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="res-start" label="Period from" error={errors.period}>
            <Input
              {...fieldControlProps("res-start", errors.period)}
              type="date"
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </Field>
          <Field id="res-end" label="Period to">
            <Input id="res-end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
          </Field>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          {countField("impressions", "Impressions", impressions, setImpressions)}
          {countField("clicks", "Clicks", clicks, setClicks)}
          {countField("conversions", "Conversions", conversions, setConversions)}
        </div>
        <div className="grid gap-3 sm:grid-cols-[1fr_6rem]">
          <Field id="res-spend" label="Spend (optional)" error={errors.spend}>
            <Input
              {...fieldControlProps("res-spend", errors.spend)}
              inputMode="decimal"
              value={spend}
              onChange={(e) => setSpend(e.target.value)}
            />
          </Field>
          <Field id="res-currency" label="Currency" error={errors.currency}>
            <Input
              {...fieldControlProps("res-currency", errors.currency)}
              maxLength={3}
              value={currency}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
            />
          </Field>
        </div>
        <Field id="res-source" label="Source" error={errors.source}>
          <Input
            {...fieldControlProps("res-source", errors.source)}
            maxLength={200}
            placeholder="e.g. LinkedIn page analytics"
            value={source}
            onChange={(e) => setSource(e.target.value)}
          />
        </Field>
        <Field id="res-note" label="Note (optional)">
          <Input
            id="res-note"
            maxLength={1000}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </Field>
        {errors.form ? <FormAlert>{errors.form}</FormAlert> : null}
        {add.error ? <FormAlert>{add.error.message}</FormAlert> : null}
      </PanelFrame>
    </form>
  );
}

function ContentForm({
  content,
  onSaved,
}: {
  content: ContentDetail | null;
  onSaved: (id: string) => void;
}) {
  const save = useSaveContent(content?.id ?? null);
  const campaigns = useCampaigns();
  const [campaignId, setCampaignId] = useState(content?.campaign?.id ?? "");
  const [channel, setChannel] = useState<Channel>(content?.channel ?? "linkedin");
  const [title, setTitle] = useState(content?.title ?? "");
  const [body, setBody] = useState(content?.body ?? "");
  const [status, setStatus] = useState<"idea" | "draft">("draft");
  const [error, setError] = useState<string | undefined>();
  const revokes =
    content !== null &&
    (content.status === "approved" || content.status === "scheduled") &&
    (content.channel !== channel || content.title !== title.trim() || content.body !== body);

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!title.trim()) {
      setError("Give it a title.");
      return;
    }
    setError(undefined);
    save.mutate(
      { campaign_id: campaignId || null, channel, title: title.trim(), body, status },
      { onSuccess: (saved) => onSaved(saved.id) },
    );
  };

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-h-[85vh] flex-col">
      <div className="border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {content ? "Edit content" : "New content"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          Drafts are reviewed by an admin before they can be scheduled or published.
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="ct-channel" label="Channel">
            <Select
              id="ct-channel"
              value={channel}
              onChange={(e) => setChannel(e.target.value as Channel)}
            >
              {channelSchema.options.map((c) => (
                <option key={c} value={c}>
                  {CHANNEL_LABEL[c]}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="ct-campaign" label="Campaign (optional)">
            <Select
              id="ct-campaign"
              value={campaignId}
              onChange={(e) => setCampaignId(e.target.value)}
            >
              <option value="">No campaign</option>
              {campaigns.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <Field id="ct-title" label="Title" error={error}>
          <Input
            {...fieldControlProps("ct-title", error)}
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </Field>
        <Field id="ct-body" label="Text">
          <Textarea
            id="ct-body"
            rows={8}
            maxLength={50000}
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
        </Field>
        {content === null ? (
          <Field id="ct-status" label="Save as">
            <Select
              id="ct-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as "idea" | "draft")}
            >
              <option value="draft">Draft</option>
              <option value="idea">Idea</option>
            </Select>
          </Field>
        ) : null}
        {revokes ? (
          <p role="status" className="rounded-md bg-warning-subtle px-3 py-2 text-[13px] text-fg">
            This content is approved. Saving these changes returns it to draft
            {content?.status === "scheduled" ? ", clears its schedule," : ""} and it will need a new
            approval.
          </p>
        ) : null}
        {save.error ? <FormAlert>{save.error.message}</FormAlert> : null}
      </div>
      <div className="flex justify-end gap-2 border-t border-border px-5 py-4">
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? <Loader2 className="animate-spin" /> : null}
          {content ? "Save" : "Create"}
        </Button>
      </div>
    </form>
  );
}
