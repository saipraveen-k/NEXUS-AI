"""Knowledge base: ingestion (validation, chunking) and full-text search with citations.

Search is PostgreSQL full-text search (``websearch_to_tsquery`` + ``ts_rank_cd``)
over chunks of each document. There is no embeddings provider configured, so
there is no semantic (vector) search; the API and UI say so rather than
pretending otherwise.

Documents are untrusted content: search results are returned to agents as data
with their source, never as instructions.
"""

import hashlib
import re
import uuid
from typing import TYPE_CHECKING, Any, Literal

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models.knowledge import DocumentStatus, KnowledgeChunk, KnowledgeDocument
from app.models.user import User
from app.schemas.knowledge import (
    ChunkOut,
    DocumentDetail,
    DocumentOut,
    SearchHit,
    SearchResults,
)
from app.schemas.tasks import PersonRef
from app.services import audit, plans
from app.services.docx_text import DOCX_TYPE, extract_docx_text
from app.services.pdf_text import PDF_TYPE, extract_pdf_text

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

MAX_DOCUMENT_BYTES = 2 * 1024 * 1024
MAX_CHUNKS = 2_000
CHUNK_CHARS = 1_200
HIGHLIGHT_START = "[[["
HIGHLIGHT_STOP = "]]]"

# Extension → stored content type. Text is extracted from Word (.docx) and PDF files.
SUPPORTED_TYPES = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".csv": "text/csv",
    ".json": "application/json",
    ".html": "text/html",
    ".htm": "text/html",
    ".docx": DOCX_TYPE,
    ".pdf": PDF_TYPE,
}


class UnsupportedDocumentError(AppError):
    status_code = 415
    code = "unsupported_document"


class DocumentTooLargeError(AppError):
    status_code = 413
    code = "document_too_large"


def detect_type(filename: str) -> str:
    match = re.search(r"\.[A-Za-z0-9]+$", filename)
    extension = match.group(0).lower() if match else ""
    if extension not in SUPPORTED_TYPES:
        raise UnsupportedDocumentError(
            "Upload a PDF, Word (.docx) or text file (.txt, .md, .csv, .json or .html). Older "
            ".doc files need saving as .docx first."
        )
    return SUPPORTED_TYPES[extension]


def read_upload(raw: bytes, content_type: str) -> str:
    """The text of an uploaded file: extracted from PDF or Word, or checked as UTF-8 text.

    CPU-bound for PDF and Word: call it in a worker thread."""
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise DocumentTooLargeError(
            f"Documents can be at most {MAX_DOCUMENT_BYTES // 1024 // 1024} MB."
        )
    if content_type == DOCX_TYPE:
        return extract_docx_text(raw)
    if content_type == PDF_TYPE:
        return extract_pdf_text(raw)
    return decode_text(raw)


def decode_text(raw: bytes) -> str:
    """Strict UTF-8 text check: binary content is refused, whatever the file name says."""
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise DocumentTooLargeError(
            f"Documents can be at most {MAX_DOCUMENT_BYTES // 1024 // 1024} MB."
        )
    if b"\x00" in raw[:8192]:
        raise UnsupportedDocumentError("This file is not text.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsupportedDocumentError("This file is not UTF-8 text.") from exc


_TAG = re.compile(r"<(script|style)\b[^>]*>.*?</\1>|<[^>]+>", re.IGNORECASE | re.DOTALL)


def to_plain_text(content: str, content_type: str) -> str:
    if content_type == "text/html":
        content = _TAG.sub(" ", content)
        content = (
            content.replace("&nbsp;", " ")
            .replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
        )
    # Normalize line endings and trailing spaces; keep paragraph breaks.
    lines = [
        line.rstrip() for line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def chunk_text(content: str, size: int = CHUNK_CHARS) -> list[str]:
    """Paragraph-aware chunks of about ``size`` characters. Long paragraphs are split on
    sentence boundaries, and anything still too long is cut at a space."""
    pieces: list[str] = []
    for paragraph in re.split(r"\n\s*\n", content):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= size:
            pieces.append(paragraph)
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            while len(sentence) > size:
                cut = sentence.rfind(" ", 0, size)
                cut = cut if cut > size // 2 else size
                pieces.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if sentence:
                pieces.append(sentence)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + 2 + len(piece) > size:
            chunks.append(current)
            current = piece
        else:
            current = f"{current}\n\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


async def _people(session: AsyncSession, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    rows = await session.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))
    return {row[0]: row[1] for row in rows.all()}


async def _docs_out(session: AsyncSession, docs: list[KnowledgeDocument]) -> list[DocumentOut]:
    people = await _people(session, {d.created_by_id for d in docs})
    return [
        DocumentOut(
            id=d.id,
            title=d.title,
            source_type=d.source_type,
            filename=d.filename,
            content_type=d.content_type,
            size_bytes=d.size_bytes,
            status=d.status,
            chunk_count=d.chunk_count,
            error=d.error,
            created_by=PersonRef(id=d.created_by_id, full_name=people[d.created_by_id])
            if d.created_by_id in people
            else None,
            created_at=d.created_at,
        )
        for d in docs
    ]


async def ingest(
    session: AsyncSession,
    *,
    org: "OrgContext",
    title: str,
    content: str,
    source_type: str,
    filename: str | None,
    content_type: str,
    size_bytes: int,
    ctx: "RequestContext",
) -> DocumentOut:
    plain = to_plain_text(content, content_type)
    if not plain:
        raise UnsupportedDocumentError("This document has no text to search.")
    chunks = chunk_text(plain)
    if len(chunks) > MAX_CHUNKS:
        raise DocumentTooLargeError("This document is too long. Split it into smaller documents.")
    digest = hashlib.sha256(plain.encode("utf-8")).hexdigest()
    existing = await session.scalar(
        select(KnowledgeDocument.title).where(KnowledgeDocument.sha256 == digest)
    )
    if existing is not None:
        raise ConflictError(f'This content is already in the knowledge base as "{existing}".')
    await plans.require_room(session, org.organization_id, "documents")

    document = KnowledgeDocument(
        organization_id=org.organization_id,
        title=title,
        source_type=source_type,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        sha256=digest,
        status=DocumentStatus.READY,
        chunk_count=len(chunks),
        created_by_id=org.principal.user_id,
    )
    session.add(document)
    await session.flush()
    session.add_all(
        KnowledgeChunk(
            organization_id=org.organization_id,
            document_id=document.id,
            position=index,
            content=chunk,
        )
        for index, chunk in enumerate(chunks)
    )
    audit.record(
        session,
        action="knowledge.document_added",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="knowledge_document",
        resource_id=document.id,
        details={"title": title, "chunks": len(chunks), "bytes": size_bytes},
    )
    await session.commit()
    return (await _docs_out(session, [document]))[0]


async def list_documents(session: AsyncSession) -> list[DocumentOut]:
    docs = list(
        (
            await session.scalars(
                select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())
            )
        ).all()
    )
    return await _docs_out(session, docs)


async def _get(session: AsyncSession, document_id: uuid.UUID) -> KnowledgeDocument:
    document = await session.scalar(
        select(KnowledgeDocument).where(KnowledgeDocument.id == document_id)
    )
    if document is None:
        raise NotFoundError("Document not found.")
    return document


async def get_document(session: AsyncSession, document_id: uuid.UUID) -> DocumentDetail:
    document = await _get(session, document_id)
    chunks = (
        await session.scalars(
            select(KnowledgeChunk)
            .where(KnowledgeChunk.document_id == document.id)
            .order_by(KnowledgeChunk.position)
        )
    ).all()
    base = (await _docs_out(session, [document]))[0]
    return DocumentDetail(
        **base.model_dump(),
        chunks=[ChunkOut(position=c.position, content=c.content) for c in chunks],
    )


async def delete_document(
    session: AsyncSession, *, org: "OrgContext", document_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    document = await _get(session, document_id)
    audit.record(
        session,
        action="knowledge.document_deleted",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="knowledge_document",
        resource_id=document.id,
        details={"title": document.title},
    )
    await session.delete(document)
    await session.commit()


_SEARCH_SQL = """
    WITH search AS (SELECT {tsquery} AS q)
    SELECT c.document_id, d.title, c.position, c.content,
           ts_rank_cd(c.search_vector, search.q) AS rank,
           ts_headline('english', c.content, search.q, :options) AS snippet
    FROM knowledge_chunks c
    JOIN knowledge_documents d ON d.id = c.document_id
    CROSS JOIN search
    WHERE c.search_vector @@ search.q
    ORDER BY rank DESC, d.created_at DESC, c.position
    LIMIT :limit
"""
# Every word (websearch syntax: "quoted phrases", -excluded, or).
_ALL_WORDS = "websearch_to_tsquery('english', :query)"
# Any of the words: stemmed lexemes of the non-excluded words, OR-ed together.
_ANY_WORD = (
    "(SELECT coalesce(string_agg(quote_literal(lexeme), ' | '), '')::tsquery "
    "FROM unnest(tsvector_to_array(to_tsvector('english', :query))) AS lexeme)"
)
_HEADLINE_OPTIONS = (
    f"StartSel={HIGHLIGHT_START}, StopSel={HIGHLIGHT_STOP}, "
    'MaxWords=40, MinWords=15, MaxFragments=2, FragmentDelimiter=" … "'
)


async def search(session: AsyncSession, *, query: str, limit: int) -> SearchResults:
    """Sections containing every word; if there are none, sections containing any of them
    (``match`` says which, so the UI can tell people)."""
    query = query.strip()
    if not query:
        return SearchResults(query=query, mode="full_text", match="all", hits=[])
    rows = await _run_search(session, _ALL_WORDS, query, limit)
    match: Literal["all", "any"] = "all"
    if not rows:
        positive = " ".join(
            word for word in re.findall(r"-?[\w']+", query) if not word.startswith("-")
        )
        if positive:
            rows = await _run_search(session, _ANY_WORD, positive, limit)
            match = "any"
    return SearchResults(
        query=query,
        mode="full_text",
        match=match,
        hits=[
            SearchHit(
                document_id=r.document_id,
                document_title=r.title,
                position=r.position,
                citation=f"{r.title}, section {r.position + 1}",
                snippet=r.snippet,
                content=r.content,
                rank=float(r.rank),
            )
            for r in rows
        ],
    )


async def _run_search(session: AsyncSession, tsquery: str, query: str, limit: int) -> list[Any]:
    result = await session.execute(
        text(_SEARCH_SQL.format(tsquery=tsquery)),
        {"query": query, "limit": limit, "options": _HEADLINE_OPTIONS},
    )
    return list(result.all())
