"use client";

import { splitHighlights } from "@nexus/shared-types";
import { BookOpen, Info, Search } from "lucide-react";
import Link from "next/link";
import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocuments, useKnowledgeSearch } from "@/hooks/use-knowledge";

/** Highlighted snippet. Text only: document content is never rendered as HTML. */
export function Snippet({ text }: { text: string }) {
  return (
    <>
      {splitHighlights(text).map((part, index) =>
        part.match ? (
          <mark key={index} className="rounded-sm bg-accent-subtle px-0.5 text-fg">
            {part.text}
          </mark>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </>
  );
}

export function KnowledgeSearch() {
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState("");
  const documents = useDocuments();
  const results = useKnowledgeSearch(query);

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    setQuery(draft.trim());
  };

  return (
    <div className="space-y-4">
      <div className="flex gap-2 rounded-md border border-border bg-bg-subtle p-3 text-[13px] text-fg-secondary">
        <Info className="mt-0.5 size-4 shrink-0 text-info" aria-hidden />
        <p>
          Keyword search: results match the words you type (and their variants), ranked by
          relevance. Meaning-based (semantic) search needs an embeddings provider, which is not
          configured. Agents with the Knowledge search tool use this same search and cite the
          section they used.
        </p>
      </div>

      <form onSubmit={onSubmit} className="flex gap-2" role="search">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-fg-muted"
            aria-hidden
          />
          <Input
            aria-label="Search the knowledge base"
            className="pl-8"
            placeholder='Try: refund policy, "exact phrase", pricing -enterprise'
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
        </div>
        <Button type="submit" variant="primary" disabled={!draft.trim()}>
          Search
        </Button>
      </form>

      {documents.data?.length === 0 ? (
        <Card>
          <EmptyState
            icon={BookOpen}
            title="Your knowledge base is empty"
            description="Add documents your team and agents should be able to search: policies, FAQs, product notes."
            action={
              <Button asChild size="sm" variant="primary">
                <Link href="/knowledge/documents">Add documents</Link>
              </Button>
            }
          />
        </Card>
      ) : !query ? (
        <p className="text-[13px] text-fg-muted">
          {documents.data
            ? `Search across ${documents.data.length} ${documents.data.length === 1 ? "document" : "documents"}.`
            : null}
        </p>
      ) : results.isPending ? (
        <Skeleton className="h-40" />
      ) : results.isError ? (
        <p role="alert" className="text-[13px] text-danger">
          {results.error.message}
        </p>
      ) : results.data.hits.length === 0 ? (
        <Card>
          <EmptyState
            size="sm"
            icon={Search}
            title="No matches"
            description="No document contains those words. Try fewer or different words."
          />
        </Card>
      ) : (
        <>
          {results.data.match === "any" ? (
            <p role="status" className="text-[13px] text-fg-secondary">
              No section contains all of those words. Showing sections with any of them.
            </p>
          ) : null}
          <ol className="space-y-3" aria-label="Search results">
            {results.data.hits.map((hit) => (
              <li key={`${hit.document_id}-${hit.position}`}>
                <Card className="space-y-2 p-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="text-[13px] font-semibold text-fg">{hit.document_title}</p>
                    <cite className="text-xs text-fg-muted not-italic">{hit.citation}</cite>
                  </div>
                  <p className="text-[13px] leading-relaxed text-fg-secondary">
                    <Snippet text={hit.snippet} />
                  </p>
                </Card>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}
