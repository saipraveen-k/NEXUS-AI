import { z } from "zod";

/** Mirrors apps/api/app/schemas/knowledge.py. */

const isoDateTime = z.iso.datetime({ offset: true });

export const KNOWLEDGE_MAX_BYTES = 2 * 1024 * 1024;
export const KNOWLEDGE_EXTENSIONS = [
  ".pdf",
  ".docx",
  ".txt",
  ".md",
  ".markdown",
  ".csv",
  ".json",
  ".html",
  ".htm",
];
export const HIGHLIGHT_START = "[[[";
export const HIGHLIGHT_STOP = "]]]";

export const documentStatusSchema = z.enum(["ready", "failed"]);
export type DocumentStatus = z.infer<typeof documentStatusSchema>;

export const knowledgeDocumentSchema = z.object({
  id: z.uuid(),
  title: z.string(),
  source_type: z.string(),
  filename: z.string().nullable(),
  content_type: z.string(),
  size_bytes: z.number().int(),
  status: documentStatusSchema,
  chunk_count: z.number().int(),
  error: z.string().nullable(),
  created_by: z.object({ id: z.uuid(), full_name: z.string() }).nullable(),
  created_at: isoDateTime,
});
export type KnowledgeDocument = z.infer<typeof knowledgeDocumentSchema>;

export const knowledgeDocumentDetailSchema = knowledgeDocumentSchema.extend({
  chunks: z.array(z.object({ position: z.number().int(), content: z.string() })),
});
export type KnowledgeDocumentDetail = z.infer<typeof knowledgeDocumentDetailSchema>;

export const searchHitSchema = z.object({
  document_id: z.uuid(),
  document_title: z.string(),
  position: z.number().int(),
  citation: z.string(),
  snippet: z.string(),
  content: z.string(),
  rank: z.number(),
});
export type SearchHit = z.infer<typeof searchHitSchema>;

export const searchResultsSchema = z.object({
  query: z.string(),
  mode: z.literal("full_text"),
  /** "any": no section had every word, so these contain at least one of them. */
  match: z.enum(["all", "any"]),
  hits: z.array(searchHitSchema),
});
export type SearchResults = z.infer<typeof searchResultsSchema>;

export const textDocumentFormSchema = z.object({
  title: z.string().trim().min(1, "Give the document a title.").max(200),
  text: z.string().trim().min(1, "Paste some text.").max(2_100_000),
});
export type TextDocumentFormValues = z.infer<typeof textDocumentFormSchema>;

/** Split a search snippet into plain and highlighted parts (no HTML involved). */
export function splitHighlights(snippet: string): Array<{ text: string; match: boolean }> {
  const parts: Array<{ text: string; match: boolean }> = [];
  let rest = snippet;
  while (rest.length > 0) {
    const start = rest.indexOf(HIGHLIGHT_START);
    if (start === -1) {
      parts.push({ text: rest, match: false });
      break;
    }
    const stop = rest.indexOf(HIGHLIGHT_STOP, start + HIGHLIGHT_START.length);
    if (stop === -1) {
      parts.push({ text: rest, match: false });
      break;
    }
    if (start > 0) parts.push({ text: rest.slice(0, start), match: false });
    parts.push({ text: rest.slice(start + HIGHLIGHT_START.length, stop), match: true });
    rest = rest.slice(stop + HIGHLIGHT_STOP.length);
  }
  return parts;
}

export function isSupportedDocument(filename: string): boolean {
  const lower = filename.toLowerCase();
  return KNOWLEDGE_EXTENSIONS.some((ext) => lower.endsWith(ext));
}
