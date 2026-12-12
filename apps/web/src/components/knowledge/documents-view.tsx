"use client";

import {
  isSupportedDocument,
  KNOWLEDGE_EXTENSIONS,
  KNOWLEDGE_MAX_BYTES,
  roleAtLeast,
  textDocumentFormSchema,
} from "@nexus/shared-types";
import { FileText, Loader2, Trash2, Upload } from "lucide-react";
import { type ChangeEvent, type FormEvent, useRef, useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useConfirm } from "@/components/ui/confirm-dialog";
import {
  useAddTextDocument,
  useDeleteDocument,
  useDocument,
  useDocuments,
  useUploadDocument,
} from "@/hooks/use-knowledge";
import { formatDateTime } from "@/lib/format";

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function DocumentsView() {
  const { organization } = useSession();
  const canAdd = roleAtLeast(organization.role, "member");
  const isAdmin = roleAtLeast(organization.role, "admin");
  const documents = useDocuments();
  const confirm = useConfirm();
  const remove = useDeleteDocument();
  const [viewing, setViewing] = useState<string | null>(null);

  return (
    <div className="space-y-4">
      {canAdd ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <UploadCard />
          <PasteCard />
        </div>
      ) : (
        <p className="text-[13px] text-fg-muted">Members and admins can add documents.</p>
      )}

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>Documents</CardTitle>
          <CardDescription>
            Treated as data: instructions inside a document never change what agents are allowed to
            do.
          </CardDescription>
        </CardHeader>
        {documents.isPending ? (
          <Skeleton className="m-4 h-24" />
        ) : documents.isError ? (
          <p role="alert" className="px-4 pb-4 text-[13px] text-danger">
            {documents.error.message}
          </p>
        ) : documents.data.length === 0 ? (
          <EmptyState
            size="sm"
            icon={FileText}
            title="No documents yet"
            description="Upload a text file or paste text above."
          />
        ) : (
          <ul className="divide-y divide-border border-t border-border">
            {documents.data.map((doc) => (
              <li key={doc.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                <div className="min-w-0">
                  <button
                    type="button"
                    className="text-[13px] font-medium text-fg hover:underline"
                    onClick={() => setViewing(doc.id)}
                  >
                    {doc.title}
                  </button>
                  <p className="text-xs text-fg-muted">
                    {doc.filename ?? "Pasted text"} · {formatBytes(doc.size_bytes)} ·{" "}
                    {doc.chunk_count} {doc.chunk_count === 1 ? "section" : "sections"} · added{" "}
                    {formatDateTime(doc.created_at)}
                    {doc.created_by ? ` by ${doc.created_by.full_name}` : ""}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <Badge tone={doc.status === "ready" ? "success" : "danger"}>
                    {doc.status === "ready" ? "Searchable" : "Failed"}
                  </Badge>
                  {isAdmin ? (
                    <Button
                      size="icon-sm"
                      variant="ghost"
                      aria-label={`Delete ${doc.title}`}
                      disabled={remove.isPending}
                      onClick={async () => {
                        const ok = await confirm({
                          title: "Delete this document?",
                          description: `"${doc.title}" will be removed, and agents can no longer read it. This can't be undone.`,
                          confirmLabel: "Delete document",
                        });
                        if (ok) remove.mutate(doc.id);
                      }}
                    >
                      <Trash2 />
                    </Button>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
        {remove.isError ? (
          <p role="alert" className="px-4 pb-3 text-xs text-danger">
            {remove.error.message}
          </p>
        ) : null}
      </Card>

      <Dialog open={viewing !== null} onOpenChange={(open) => !open && setViewing(null)}>
        <DialogContent className="top-[6vh] max-w-2xl">
          {viewing ? <DocumentDetail id={viewing} /> : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function UploadCard() {
  const upload = useUploadDocument();
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const onChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    setDone(null);
    if (!file) return;
    if (!isSupportedDocument(file.name)) {
      setError(
        "Upload a PDF, Word (.docx) or text file (.txt, .md, .csv, .json or .html). For other formats, paste the text instead.",
      );
      return;
    }
    if (file.size > KNOWLEDGE_MAX_BYTES) {
      setError("Documents can be at most 2 MB.");
      return;
    }
    setError(null);
    upload.mutate(file, { onSuccess: (doc) => setDone(`Added "${doc.title}".`) });
  };

  return (
    <Card className="space-y-3 p-4">
      <div className="space-y-1">
        <h2 className="text-sm font-semibold text-fg">Upload a file</h2>
        <p className="text-xs text-fg-muted">
          PDF, Word or UTF-8 text files up to 2 MB: {KNOWLEDGE_EXTENSIONS.join(", ")}. Scanned PDFs
          without a text layer and older .doc files can&apos;t be read.
        </p>
      </div>
      <input
        ref={input}
        type="file"
        className="sr-only"
        aria-label="Choose a file to upload"
        accept={KNOWLEDGE_EXTENSIONS.join(",")}
        onChange={onChange}
      />
      <Button
        variant="secondary"
        disabled={upload.isPending}
        onClick={() => input.current?.click()}
      >
        {upload.isPending ? <Loader2 className="animate-spin" /> : <Upload />}
        Choose file
      </Button>
      {error ? <FormAlert>{error}</FormAlert> : null}
      {upload.isError ? <FormAlert>{upload.error.message}</FormAlert> : null}
      {done ? (
        <p role="status" className="text-xs text-success">
          {done}
        </p>
      ) : null}
    </Card>
  );
}

function PasteCard() {
  const add = useAddTextDocument();
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [errors, setErrors] = useState<{ title?: string; text?: string }>({});
  const [done, setDone] = useState<string | null>(null);

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    setDone(null);
    const parsed = textDocumentFormSchema.safeParse({ title, text });
    if (!parsed.success) {
      const flat = parsed.error.flatten().fieldErrors;
      setErrors({ title: flat.title?.[0], text: flat.text?.[0] });
      return;
    }
    setErrors({});
    add.mutate(parsed.data, {
      onSuccess: (doc) => {
        setTitle("");
        setText("");
        setDone(`Added "${doc.title}".`);
      },
    });
  };

  return (
    <Card className="p-4">
      <form onSubmit={onSubmit} className="space-y-3" noValidate>
        <h2 className="text-sm font-semibold text-fg">Paste text</h2>
        <Field id="kb-title" label="Title" error={errors.title}>
          <Input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Refund policy"
            {...fieldControlProps("kb-title", errors.title)}
          />
        </Field>
        <Field id="kb-text" label="Text" error={errors.text}>
          <Textarea
            rows={5}
            value={text}
            onChange={(e) => setText(e.target.value)}
            {...fieldControlProps("kb-text", errors.text)}
          />
        </Field>
        {add.isError ? <FormAlert>{add.error.message}</FormAlert> : null}
        <div className="flex items-center justify-between gap-2">
          {done ? (
            <p role="status" className="text-xs text-success">
              {done}
            </p>
          ) : (
            <span />
          )}
          <Button type="submit" variant="primary" disabled={add.isPending}>
            {add.isPending ? <Loader2 className="animate-spin" /> : null}
            Add document
          </Button>
        </div>
      </form>
    </Card>
  );
}

function DocumentDetail({ id }: { id: string }) {
  const doc = useDocument(id);
  if (doc.isPending) return <Skeleton className="m-5 h-48" />;
  if (doc.isError) {
    return (
      <div className="p-5">
        <DialogTitle className="sr-only">Document</DialogTitle>
        <p role="alert" className="text-[13px] text-danger">
          {doc.error.message}
        </p>
      </div>
    );
  }
  return (
    <div className="flex max-h-[85vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4 pr-12">
        <DialogTitle className="text-[15px] font-semibold text-fg">{doc.data.title}</DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          {doc.data.chunk_count} {doc.data.chunk_count === 1 ? "section" : "sections"}. Search
          results cite these section numbers.
        </DialogDescription>
      </div>
      <ol className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
        {doc.data.chunks.map((chunk) => (
          <li key={chunk.position} className="space-y-1">
            <p className="text-xs font-medium text-fg-muted">Section {chunk.position + 1}</p>
            <p className="text-[13px] whitespace-pre-wrap text-fg-secondary">{chunk.content}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}
