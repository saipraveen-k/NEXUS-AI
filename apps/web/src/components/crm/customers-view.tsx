"use client";

import { roleAtLeast } from "@nexus/shared-types";
import { CalendarCheck, Plus } from "lucide-react";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useFollowUps } from "@/hooks/use-crm";

import { ContactDetail } from "./contact-detail";
import { ContactForm } from "./contact-form";
import { ContactsTable } from "./contacts-table";
import { ContactStageBadge, formatCalendarDate, LoadError } from "./shared";

type DialogState = { kind: "closed" } | { kind: "contact"; id: string } | { kind: "new" };

export function CustomersView() {
  const { organization } = useSession();
  const canWrite = roleAtLeast(organization.role, "member");
  const [dialog, setDialog] = useState<DialogState>({ kind: "closed" });
  const close = () => setDialog({ kind: "closed" });
  const open = (id: string) => setDialog({ kind: "contact", id });

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs text-fg-muted">
          Everything here comes from your own records. Agent-written notes are labelled.
        </p>
        {canWrite ? (
          <Button size="sm" variant="primary" onClick={() => setDialog({ kind: "new" })}>
            <Plus /> Customer
          </Button>
        ) : null}
      </div>
      <FollowUps onOpen={open} />
      <section className="space-y-2">
        <h2 className="text-sm font-semibold text-fg">Customers</h2>
        <ContactsTable
          fixedStage="customer"
          onOpen={open}
          emptyHint="Contacts with the Customer stage appear here. Add one, or change a contact's stage on the Sales page."
        />
      </section>

      <Dialog open={dialog.kind !== "closed"} onOpenChange={(o) => !o && close()}>
        <DialogContent className="top-[6vh] max-w-2xl">
          {dialog.kind === "contact" ? (
            <ContactDetail contactId={dialog.id} onDeleted={close} />
          ) : dialog.kind === "new" ? (
            <ContactForm contact={null} defaultStage="customer" onSaved={close} />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function FollowUps({ onOpen }: { onOpen: (id: string) => void }) {
  const [days, setDays] = useState(7);
  const followUps = useFollowUps(days);

  return (
    <Card className="overflow-hidden">
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1">
          <CardTitle>Follow-ups</CardTitle>
          <CardDescription>
            Contacts with a follow-up date in this window, overdue first.
          </CardDescription>
        </div>
        <Select
          aria-label="Window"
          className="w-full shrink-0 sm:w-40"
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
        >
          <option value={0}>Due today</option>
          <option value={7}>Next 7 days</option>
          <option value={30}>Next 30 days</option>
          <option value={90}>Next 90 days</option>
        </Select>
      </CardHeader>
      {followUps.isPending ? (
        <Skeleton className="m-4 h-20" />
      ) : followUps.isError ? (
        <LoadError
          what="follow-ups"
          error={followUps.error}
          retry={() => void followUps.refetch()}
        />
      ) : followUps.data.length === 0 ? (
        <EmptyState
          size="sm"
          icon={CalendarCheck}
          title="Nothing due"
          description="Set a follow-up date on a contact and it shows up here when it's near."
        />
      ) : (
        <ul className="divide-y divide-border border-t border-border">
          {followUps.data.map((f) => (
            <li
              key={f.contact.id}
              className="flex flex-col gap-1.5 px-4 py-2.5 sm:flex-row sm:items-center sm:justify-between sm:gap-3"
            >
              <div className="min-w-0">
                <button
                  type="button"
                  className="text-left text-[13px] font-medium text-fg hover:underline"
                  onClick={() => onOpen(f.contact.id)}
                >
                  {f.contact.full_name}
                </button>
                {f.contact.company ? (
                  <span className="block text-xs text-fg-muted sm:ml-2 sm:inline">
                    {f.contact.company}
                  </span>
                ) : null}
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs sm:shrink-0">
                <ContactStageBadge stage={f.contact.stage} />
                {f.overdue ? (
                  <Badge tone="warning">Overdue · {formatCalendarDate(f.due_on)}</Badge>
                ) : (
                  <span className="text-fg-secondary">{formatCalendarDate(f.due_on)}</span>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
