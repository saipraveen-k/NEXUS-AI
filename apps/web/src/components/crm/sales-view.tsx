"use client";

import {
  DEAL_STAGE_LABEL,
  type Deal,
  type DealStage,
  dealStageSchema,
  formatMoney,
  OPEN_DEAL_STAGES,
  REFERRAL_STATUS_LABEL,
  type ReferralStatus,
  referralStatusSchema,
  roleAtLeast,
} from "@nexus/shared-types";
import { Handshake, KanbanSquare, Pencil, Plus, Trash2, Users } from "lucide-react";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useConfirm } from "@/components/ui/confirm-dialog";
import {
  useContacts,
  useDeals,
  useDeleteDeal,
  useDeleteReferral,
  usePipeline,
  useReferrals,
  useReferralSummary,
  useSaveDeal,
  useUpdateReferral,
} from "@/hooks/use-crm";

import { ContactDetail } from "./contact-detail";
import { ContactForm } from "./contact-form";
import { ContactsTable } from "./contacts-table";
import { DealForm } from "./deal-form";
import { ReferralForm } from "./referral-form";
import {
  DealStageBadge,
  formatCalendarDate,
  LoadError,
  MoneyTotals,
  ReferralStatusBadge,
  Stat,
  TD,
  TH,
} from "./shared";

type DialogState =
  | { kind: "closed" }
  | { kind: "contact"; id: string }
  | { kind: "new-contact" }
  | { kind: "deal"; deal: Deal | null }
  | { kind: "referral" };

export function SalesView() {
  const { organization } = useSession();
  const canWrite = roleAtLeast(organization.role, "member");
  const [dialog, setDialog] = useState<DialogState>({ kind: "closed" });
  const [tab, setTab] = useState("pipeline");
  const close = () => setDialog({ kind: "closed" });
  // Every contact, for the deal and referral pickers.
  const allContacts = useContacts({});
  const contactOptions = allContacts.data?.items ?? [];

  return (
    <div className="space-y-4">
      <Tabs value={tab} onValueChange={setTab}>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <TabsList>
            <TabsTrigger value="pipeline">
              <KanbanSquare aria-hidden /> Pipeline
            </TabsTrigger>
            <TabsTrigger value="contacts">
              <Users aria-hidden /> Contacts
            </TabsTrigger>
            <TabsTrigger value="referrals">
              <Handshake aria-hidden /> Referrals
            </TabsTrigger>
          </TabsList>
          {canWrite ? (
            <div className="flex gap-2 pb-1.5">
              <Button size="sm" onClick={() => setDialog({ kind: "new-contact" })}>
                <Plus /> Contact
              </Button>
              {tab === "referrals" ? (
                <Button
                  size="sm"
                  variant="primary"
                  disabled={contactOptions.length < 2}
                  onClick={() => setDialog({ kind: "referral" })}
                >
                  <Plus /> Referral
                </Button>
              ) : (
                <Button
                  size="sm"
                  variant="primary"
                  disabled={contactOptions.length === 0}
                  onClick={() => setDialog({ kind: "deal", deal: null })}
                >
                  <Plus /> Deal
                </Button>
              )}
            </div>
          ) : null}
        </div>
        <TabsContent value="pipeline">
          <PipelineTab
            canWrite={canWrite}
            onEdit={(deal) => setDialog({ kind: "deal", deal })}
            onOpenContact={(id) => setDialog({ kind: "contact", id })}
            hasContacts={contactOptions.length > 0}
          />
        </TabsContent>
        <TabsContent value="contacts">
          <ContactsTable
            onOpen={(id) => setDialog({ kind: "contact", id })}
            emptyHint="Add the people you sell to and work with. Agents can read them but never create them."
          />
        </TabsContent>
        <TabsContent value="referrals">
          <ReferralsTab
            canWrite={canWrite}
            onOpenContact={(id) => setDialog({ kind: "contact", id })}
          />
        </TabsContent>
      </Tabs>

      <Dialog open={dialog.kind !== "closed"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="top-[6vh] max-w-2xl">
          {dialog.kind === "contact" ? (
            <ContactDetail contactId={dialog.id} onDeleted={close} />
          ) : dialog.kind === "new-contact" ? (
            <ContactForm
              contact={null}
              defaultStage={tab === "referrals" ? "partner" : "lead"}
              onSaved={close}
            />
          ) : dialog.kind === "deal" ? (
            <DealForm deal={dialog.deal} contacts={contactOptions} onSaved={close} />
          ) : dialog.kind === "referral" ? (
            <ReferralForm contacts={contactOptions} onSaved={close} />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function PipelineTab({
  canWrite,
  onEdit,
  onOpenContact,
  hasContacts,
}: {
  canWrite: boolean;
  onEdit: (deal: Deal) => void;
  onOpenContact: (id: string) => void;
  hasContacts: boolean;
}) {
  const pipeline = usePipeline();
  const deals = useDeals();

  if (pipeline.isPending || deals.isPending) return <Skeleton className="h-64" />;
  if (pipeline.isError) {
    return (
      <LoadError what="the pipeline" error={pipeline.error} retry={() => void pipeline.refetch()} />
    );
  }
  if (deals.isError) {
    return <LoadError what="deals" error={deals.error} retry={() => void deals.refetch()} />;
  }
  const p = pipeline.data;
  const unpricedOpen = p.stages
    .filter((s) => OPEN_DEAL_STAGES.includes(s.stage))
    .reduce((sum, s) => sum + s.unpriced, 0);

  if (deals.data.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={KanbanSquare}
          title="No deals yet"
          description={
            hasContacts
              ? "Add a deal to a contact to start tracking your pipeline. Totals are exact sums of what you enter."
              : "Add a contact first, then the deals you're working on with them."
          }
        />
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat
          label="Open deals"
          value={p.open_count}
          caption={unpricedOpen ? `${unpricedOpen} without an amount` : "All have an amount"}
        />
        <Stat
          label="Open pipeline value"
          value={<MoneyTotals totals={p.open_totals} className="text-xl" />}
          caption="Exact totals per currency, not converted"
        />
        <Stat
          label="Win rate"
          value={p.win_rate === null ? "—" : `${Math.round(p.win_rate * 100)}%`}
          caption={
            p.win_rate === null ? "No closed deals yet" : `${p.won_count} won, ${p.lost_count} lost`
          }
        />
      </div>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {OPEN_DEAL_STAGES.map((stage) => {
          const summary = p.stages.find((s) => s.stage === stage);
          const items = deals.data.filter((d) => d.stage === stage);
          return (
            <section
              key={stage}
              aria-label={DEAL_STAGE_LABEL[stage]}
              className="flex flex-col rounded-lg border border-border bg-bg-subtle"
            >
              <header className="flex items-baseline justify-between gap-2 border-b border-border px-3 py-2">
                <h3 className="text-[13px] font-semibold text-fg">
                  {DEAL_STAGE_LABEL[stage]}{" "}
                  <span className="font-normal text-fg-muted tabular">{items.length}</span>
                </h3>
                <MoneyTotals
                  totals={summary?.totals ?? []}
                  empty=""
                  className="text-right text-xs text-fg-secondary tabular"
                />
              </header>
              <ul className="space-y-2 p-2">
                {items.length === 0 ? (
                  <li className="px-1 py-2 text-xs text-fg-muted">No deals</li>
                ) : (
                  items.map((deal) => (
                    <DealCard
                      key={deal.id}
                      deal={deal}
                      canWrite={canWrite}
                      onEdit={() => onEdit(deal)}
                      onOpenContact={() => onOpenContact(deal.contact_id)}
                    />
                  ))
                )}
              </ul>
            </section>
          );
        })}
      </div>

      <ClosedDeals deals={deals.data.filter((d) => !OPEN_DEAL_STAGES.includes(d.stage))} />
    </div>
  );
}

function DealCard({
  deal,
  canWrite,
  onEdit,
  onOpenContact,
}: {
  deal: Deal;
  canWrite: boolean;
  onEdit: () => void;
  onOpenContact: () => void;
}) {
  const move = useSaveDeal(deal.id);
  return (
    <li className="space-y-1.5 rounded-md border border-border bg-surface p-2.5">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[13px] font-medium text-fg">{deal.title}</p>
        {canWrite ? (
          <Button size="icon-sm" variant="ghost" aria-label={`Edit ${deal.title}`} onClick={onEdit}>
            <Pencil />
          </Button>
        ) : null}
      </div>
      <button
        type="button"
        className="text-xs text-fg-secondary hover:underline"
        onClick={onOpenContact}
      >
        {deal.contact_name}
      </button>
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="text-fg tabular">
          {deal.amount_minor != null ? (
            formatMoney(deal.amount_minor, deal.currency)
          ) : (
            <span className="text-fg-muted">No amount</span>
          )}
        </span>
        {deal.expected_close_on ? (
          <span className="text-fg-muted">Close {formatCalendarDate(deal.expected_close_on)}</span>
        ) : null}
      </div>
      {canWrite ? (
        <Select
          aria-label={`Stage of ${deal.title}`}
          className="h-7 text-xs"
          value={deal.stage}
          disabled={move.isPending}
          onChange={(e) => move.mutate({ stage: e.target.value as DealStage })}
        >
          {dealStageSchema.options.map((s) => (
            <option key={s} value={s}>
              {DEAL_STAGE_LABEL[s]}
            </option>
          ))}
        </Select>
      ) : null}
      {move.isError ? <p className="text-xs text-danger">{move.error.message}</p> : null}
    </li>
  );
}

function ClosedDeals({ deals }: { deals: Deal[] }) {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const confirm = useConfirm();
  const remove = useDeleteDeal();
  if (deals.length === 0) return null;
  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle>Closed deals</CardTitle>
        <CardDescription>Won and lost deals, most recent first.</CardDescription>
      </CardHeader>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-[13px]">
          <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
            <tr>
              <th scope="col" className={TH}>
                Deal
              </th>
              <th scope="col" className={TH}>
                Contact
              </th>
              <th scope="col" className={TH}>
                Result
              </th>
              <th scope="col" className={`${TH} text-right`}>
                Amount
              </th>
              {isAdmin ? (
                <th scope="col" className={TH}>
                  <span className="sr-only">Actions</span>
                </th>
              ) : null}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {deals.map((d) => (
              <tr key={d.id}>
                <td className={TD}>
                  {d.title}
                  {d.lost_reason ? <p className="text-xs text-fg-muted">{d.lost_reason}</p> : null}
                </td>
                <td className={`${TD} text-fg-secondary`}>{d.contact_name}</td>
                <td className={TD}>
                  <DealStageBadge stage={d.stage} />
                </td>
                <td className={`${TD} text-right tabular`}>
                  {d.amount_minor != null ? formatMoney(d.amount_minor, d.currency) : "—"}
                </td>
                {isAdmin ? (
                  <td className={`${TD} w-10`}>
                    <Button
                      size="icon-sm"
                      variant="ghost"
                      aria-label={`Delete ${d.title}`}
                      disabled={remove.isPending}
                      onClick={async () => {
                        const ok = await confirm({
                          title: "Delete this deal?",
                          description: `"${d.title}" will be deleted. This can't be undone.`,
                          confirmLabel: "Delete deal",
                        });
                        if (ok) remove.mutate(d.id);
                      }}
                    >
                      <Trash2 />
                    </Button>
                  </td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function ReferralsTab({
  canWrite,
  onOpenContact,
}: {
  canWrite: boolean;
  onOpenContact: (id: string) => void;
}) {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const summary = useReferralSummary();
  const referrals = useReferrals();
  const update = useUpdateReferral();
  const confirm = useConfirm();
  const remove = useDeleteReferral();

  if (summary.isPending || referrals.isPending) return <Skeleton className="h-64" />;
  if (summary.isError) {
    return (
      <LoadError what="referrals" error={summary.error} retry={() => void summary.refetch()} />
    );
  }
  if (referrals.isError) {
    return (
      <LoadError what="referrals" error={referrals.error} retry={() => void referrals.refetch()} />
    );
  }
  const s = summary.data;
  if (referrals.data.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={Handshake}
          title="No referrals recorded"
          description="Record referrals you give and receive, for example in your BNI chapter. Add both people as contacts first; mark the partner's stage as Partner."
        />
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Received" value={s.received} caption={`${s.converted_received} converted`} />
        <Stat label="Given" value={s.given} caption={`${s.converted_given} converted`} />
        <Stat
          label="Business from referrals received"
          value={<MoneyTotals totals={s.business_from_received} className="text-xl" />}
          caption="Converted referrals with a recorded value"
        />
        <Stat
          label="Business from referrals given"
          value={<MoneyTotals totals={s.business_from_given} className="text-xl" />}
          caption="As recorded by you for your partners"
        />
      </div>

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>Partners</CardTitle>
          <CardDescription>Who you exchange referrals with, from your records.</CardDescription>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
              <tr>
                <th scope="col" className={TH}>
                  Partner
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Received from
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Converted
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Given to
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {s.partners.map((p) => (
                <tr key={p.partner.id}>
                  <td className={TD}>
                    <button
                      type="button"
                      className="font-medium text-fg hover:underline"
                      onClick={() => onOpenContact(p.partner.id)}
                    >
                      {p.partner.full_name}
                    </button>
                    {p.partner.company ? (
                      <span className="ml-2 text-fg-muted">{p.partner.company}</span>
                    ) : null}
                  </td>
                  <td className={`${TD} text-right tabular`}>{p.received}</td>
                  <td className={`${TD} text-right tabular`}>{p.converted_received}</td>
                  <td className={`${TD} text-right tabular`}>{p.given}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>All referrals</CardTitle>
        </CardHeader>
        {update.isError ? (
          <p className="px-4 pb-2 text-xs text-danger">{update.error.message}</p>
        ) : null}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
              <tr>
                <th scope="col" className={TH}>
                  Date
                </th>
                <th scope="col" className={TH}>
                  Referral
                </th>
                <th scope="col" className={TH}>
                  Chapter
                </th>
                <th scope="col" className={TH}>
                  Status
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Value
                </th>
                {isAdmin ? (
                  <th scope="col" className={TH}>
                    <span className="sr-only">Actions</span>
                  </th>
                ) : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {referrals.data.map((r) => (
                <tr key={r.id}>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    {formatCalendarDate(r.referred_on)}
                  </td>
                  <td className={TD}>
                    {r.direction === "received" ? (
                      <>
                        <span className="text-fg-muted">From</span> {r.partner.full_name}:{" "}
                        {r.referred.full_name}
                      </>
                    ) : (
                      <>
                        <span className="text-fg-muted">To</span> {r.partner.full_name}:{" "}
                        {r.referred.full_name}
                      </>
                    )}
                  </td>
                  <td className={`${TD} text-fg-secondary`}>{r.chapter ?? "—"}</td>
                  <td className={TD}>
                    {canWrite ? (
                      <Select
                        aria-label={`Status of referral of ${r.referred.full_name}`}
                        className="h-7 w-44 text-xs"
                        value={r.status}
                        disabled={update.isPending}
                        onChange={(e) =>
                          update.mutate({ id: r.id, status: e.target.value as ReferralStatus })
                        }
                      >
                        {referralStatusSchema.options.map((status) => (
                          <option key={status} value={status}>
                            {REFERRAL_STATUS_LABEL[status]}
                          </option>
                        ))}
                      </Select>
                    ) : (
                      <ReferralStatusBadge status={r.status} />
                    )}
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {r.amount_minor != null ? formatMoney(r.amount_minor, r.currency) : "—"}
                  </td>
                  {isAdmin ? (
                    <td className={`${TD} w-10`}>
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        aria-label={`Delete referral of ${r.referred.full_name}`}
                        disabled={remove.isPending}
                        onClick={async () => {
                          const ok = await confirm({
                            title: "Delete this referral?",
                            description: "This can't be undone.",
                            confirmLabel: "Delete referral",
                          });
                          if (ok) remove.mutate(r.id);
                        }}
                      >
                        <Trash2 />
                      </Button>
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
