import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.knowledge import DocumentStatus
from app.schemas.tasks import PersonRef

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class TextDocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    # About 2 MB of text; the service enforces the byte limit precisely.
    text: Annotated[str, StringConstraints(min_length=1, max_length=2_100_000)]


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    source_type: str
    filename: str | None
    content_type: str
    size_bytes: int
    status: DocumentStatus
    chunk_count: int
    error: str | None
    created_by: PersonRef | None
    created_at: datetime


class ChunkOut(BaseModel):
    position: int
    content: str


class DocumentDetail(DocumentOut):
    chunks: list[ChunkOut]


class SearchHit(BaseModel):
    document_id: uuid.UUID
    document_title: str
    position: int
    citation: str
    # Matching fragments; matched terms are wrapped in [[[ and ]]].
    snippet: str
    content: str
    rank: float


class SearchResults(BaseModel):
    query: str
    # Keyword (full-text) search. Semantic search needs an embeddings provider.
    mode: Literal["full_text"]
    # "all": every word matched. "any": nothing contained every word, so these hits
    # contain at least one of them.
    match: Literal["all", "any"]
    hits: list[SearchHit]
