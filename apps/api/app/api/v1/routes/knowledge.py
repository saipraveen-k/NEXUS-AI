"""Knowledge base: add documents (pasted text, or a PDF, Word or text file), browse, delete
and search.

Organization: X-Organization-ID. Everyone reads and searches; members and above add
documents; admins and owners delete them.

Uploads send the file itself as the request body (not multipart), with its name in
the ``filename`` query parameter. Only UTF-8 text formats are accepted, checked by
content as well as by extension, up to 2 MB.
"""

import asyncio
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.deps import OrgContext, OrgContextDep, OrgDbDep, RequestContextDep, require_role
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.knowledge import DocumentDetail, DocumentOut, SearchResults, TextDocumentCreate
from app.services import knowledge

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]


@router.get("/documents", response_model=list[DocumentOut], responses=error_responses(401, 404))
async def list_documents(_org: OrgContextDep, session: OrgDbDep) -> list[DocumentOut]:
    return await knowledge.list_documents(session)


@router.post(
    "/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 409, 413, 415, 422),
    summary="Add a document from pasted text",
)
async def add_text_document(
    body: TextDocumentCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> DocumentOut:
    raw = body.text.encode("utf-8")
    knowledge.decode_text(raw)  # size and content checks
    return await knowledge.ingest(
        session,
        org=org,
        title=body.title,
        content=body.text,
        source_type="text",
        filename=None,
        content_type="text/plain",
        size_bytes=len(raw),
        ctx=ctx,
    )


@router.post(
    "/documents/upload",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403, 409, 413, 415, 422),
    summary="Upload a PDF, Word (.docx) or text file (request body is the file)",
)
async def upload_document(
    request: Request,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
    title: Annotated[str | None, Query(max_length=200)] = None,
) -> DocumentOut:
    content_type = knowledge.detect_type(filename)
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > knowledge.MAX_DOCUMENT_BYTES:
        raise knowledge.DocumentTooLargeError("Documents can be at most 2 MB.")
    raw = bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw) > knowledge.MAX_DOCUMENT_BYTES:
            raise knowledge.DocumentTooLargeError("Documents can be at most 2 MB.")
    content = await asyncio.to_thread(knowledge.read_upload, bytes(raw), content_type)
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    return await knowledge.ingest(
        session,
        org=org,
        title=(title or "").strip() or name.rsplit(".", 1)[0][:200] or name,
        content=content,
        source_type="upload",
        filename=name,
        content_type=content_type,
        size_bytes=len(raw),
        ctx=ctx,
    )


@router.get(
    "/documents/{document_id}",
    response_model=DocumentDetail,
    responses=error_responses(401, 404),
)
async def read_document(
    document_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep
) -> DocumentDetail:
    return await knowledge.get_document(session, document_id)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(401, 403, 404),
)
async def delete_document(
    document_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await knowledge.delete_document(session, org=org, document_id=document_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/search",
    response_model=SearchResults,
    responses=error_responses(401, 404),
    summary="Keyword search across the organization's documents, with citations",
)
async def search(
    _org: OrgContextDep,
    session: OrgDbDep,
    q: Annotated[str, Query(min_length=1, max_length=300)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> SearchResults:
    return await knowledge.search(session, query=q, limit=limit)
