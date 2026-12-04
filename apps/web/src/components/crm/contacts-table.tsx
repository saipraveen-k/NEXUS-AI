"use client";

import { CONTACT_STAGE_LABEL, type ContactStage, contactStageSchema } from "@nexus/shared-types";
import { Search, Users } from "lucide-react";
import { useDeferredValue, useState } from "react";

import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useContacts } from "@/hooks/use-crm";
import { formatRelative } from "@/lib/format";

import { ContactStageBadge, formatCalendarDate, LoadError, TD, TH } from "./shared";

/** Searchable contact list. Search and filtering run on the server, per organization. */
export function ContactsTable({
  onOpen,
  fixedStage,
  emptyHint,
}: {
  onOpen: (id: string) => void;
  fixedStage?: ContactStage;
  emptyHint: string;
}) {
  const [query, setQuery] = useState("");
  const [stage, setStage] = useState<ContactStage | "">(fixedStage ?? "");
  const deferredQuery = useDeferredValue(query);
  const contacts = useContacts({ q: deferredQuery, stage });
  const filtered = deferredQuery.trim() !== "" || (stage !== "" && !fixedStage);

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 p-3">
        <div className="relative min-w-48 flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-fg-muted"
            aria-hidden
          />
          <Input
            aria-label="Search contacts"
            className="pl-8"
            placeholder="Search name, email or company"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        {fixedStage ? null : (
          <Select
            aria-label="Stage"
            className="w-44"
            value={stage}
            onChange={(e) => setStage(e.target.value as ContactStage | "")}
          >
            <option value="">All stages</option>
            {contactStageSchema.options.map((s) => (
              <option key={s} value={s}>
                {CONTACT_STAGE_LABEL[s]}
              </option>
            ))}
          </Select>
        )}
        {contacts.data ? (
          <span className="text-xs text-fg-muted tabular">
            {contacts.data.total} {contacts.data.total === 1 ? "contact" : "contacts"}
          </span>
        ) : null}
      </div>
      {contacts.isPending ? (
        <Skeleton className="m-3 h-32" />
      ) : contacts.isError ? (
        <LoadError what="contacts" error={contacts.error} retry={() => void contacts.refetch()} />
      ) : contacts.data.items.length === 0 ? (
        <EmptyState
          size="sm"
          icon={Users}
          title={filtered ? "No matching contacts" : "No contacts yet"}
          description={filtered ? "Try a different search or stage." : emptyHint}
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
              <tr>
                <th scope="col" className={TH}>
                  Name
                </th>
                <th scope="col" className={TH}>
                  Company
                </th>
                <th scope="col" className={TH}>
                  Stage
                </th>
                <th scope="col" className={TH}>
                  Last contact
                </th>
                <th scope="col" className={TH}>
                  Follow-up
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Open deals
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {contacts.data.items.map((c) => (
                <tr key={c.id} className="hover:bg-surface-hover">
                  <td className={TD}>
                    <button
                      type="button"
                      className="font-medium text-fg hover:underline"
                      onClick={() => onOpen(c.id)}
                    >
                      {c.full_name}
                    </button>
                    {c.email ? <p className="text-xs text-fg-muted">{c.email}</p> : null}
                  </td>
                  <td className={`${TD} text-fg-secondary`}>{c.company ?? "—"}</td>
                  <td className={TD}>
                    <ContactStageBadge stage={c.stage} />
                  </td>
                  <td className={`${TD} text-fg-secondary`}>
                    {c.last_interaction_at ? formatRelative(c.last_interaction_at) : "—"}
                  </td>
                  <td className={`${TD} text-fg-secondary`}>
                    {c.next_follow_up_on ? formatCalendarDate(c.next_follow_up_on) : "—"}
                  </td>
                  <td className={`${TD} text-right tabular`}>{c.open_deal_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
