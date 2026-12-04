import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.money import MAX_AMOUNT_MINOR
from app.models.marketing import CampaignStatus, Channel, ContentStatus
from app.schemas.crm import Currency, MoneyTotal
from app.schemas.tasks import PersonRef

Count = Annotated[int, Field(ge=0, le=10**15)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Body = Annotated[str, StringConstraints(max_length=50_000)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- campaigns --------------------------------------------------------------------


class CampaignCreate(_Strict):
    name: Name
    objective: Annotated[str, StringConstraints(max_length=5_000)] = ""
    status: CampaignStatus = CampaignStatus.PLANNED
    start_on: date | None = None
    end_on: date | None = None
    budget_minor: Annotated[int, Field(ge=0, le=MAX_AMOUNT_MINOR)] | None = None
    currency: Currency = "USD"
    owner_id: uuid.UUID | None = None


class CampaignUpdate(_Strict):
    name: Name | None = None
    objective: Annotated[str, StringConstraints(max_length=5_000)] | None = None
    status: CampaignStatus | None = None
    start_on: date | None = None
    end_on: date | None = None
    budget_minor: Annotated[int, Field(ge=0, le=MAX_AMOUNT_MINOR)] | None = None
    currency: Currency | None = None
    owner_id: uuid.UUID | None = None


class ResultTotals(BaseModel):
    """Sums of results people recorded. ``None`` means nobody recorded that measure."""

    entries: int
    impressions: int | None
    clicks: int | None
    conversions: int | None
    # clicks / impressions in basis points, only when both were recorded for the same entries
    click_through_bps: int | None
    spend: list[MoneyTotal]


class CampaignOut(BaseModel):
    id: uuid.UUID
    name: str
    objective: str
    status: CampaignStatus
    start_on: date | None
    end_on: date | None
    budget_minor: int | None
    currency: str
    owner: PersonRef | None
    content_counts: dict[str, int]
    results: ResultTotals
    created_at: datetime
    updated_at: datetime


class CampaignRef(BaseModel):
    id: uuid.UUID
    name: str


# --- content ------------------------------------------------------------------------


class ContentCreate(_Strict):
    campaign_id: uuid.UUID | None = None
    channel: Channel
    title: Title
    body: Body = ""
    status: ContentStatus = ContentStatus.DRAFT

    @field_validator("status")
    @classmethod
    def _starts_early(cls, value: ContentStatus) -> ContentStatus:
        if value not in (ContentStatus.IDEA, ContentStatus.DRAFT):
            raise ValueError("New content starts as an idea or a draft.")
        return value


class ContentUpdate(_Strict):
    """Editing channel, title or body of approved or scheduled content returns it to draft."""

    campaign_id: uuid.UUID | None = None
    channel: Channel | None = None
    title: Title | None = None
    body: Body | None = None


class ReviewDecision(_Strict):
    approve: bool
    # The hash the reviewer saw. Approving fails if the content changed since.
    content_hash: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    note: Note = ""


class ScheduleRequest(_Strict):
    scheduled_for: datetime | None

    @field_validator("scheduled_for")
    @classmethod
    def _aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Include a time zone offset.")
        return value


class PublishRecord(_Strict):
    """Record that a person published the approved content on its channel."""

    published_at: datetime | None = None
    url: AnyHttpUrl | None = None


class ResultCreate(_Strict):
    period_start: date
    period_end: date
    impressions: Count | None = None
    clicks: Count | None = None
    conversions: Count | None = None
    spend_minor: Annotated[int, Field(ge=0, le=MAX_AMOUNT_MINOR)] | None = None
    currency: Currency = "USD"
    source: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    note: Note = ""


class ResultOut(BaseModel):
    id: uuid.UUID
    content_id: uuid.UUID
    period_start: date
    period_end: date
    impressions: int | None
    clicks: int | None
    conversions: int | None
    spend_minor: int | None
    currency: str
    source: str
    note: str
    created_by: PersonRef | None
    created_at: datetime


class ContentOut(BaseModel):
    id: uuid.UUID
    campaign: CampaignRef | None
    channel: Channel
    title: str
    body: str
    status: ContentStatus
    content_hash: str
    approved_by: PersonRef | None
    approved_at: datetime | None
    # True when an approval exists but the content changed after it was given.
    approval_outdated: bool
    review_note: str | None
    scheduled_for: datetime | None
    published_at: datetime | None
    published_url: str | None
    agent_name: str | None
    created_by: PersonRef | None
    created_at: datetime
    updated_at: datetime


class ContentDetail(ContentOut):
    results: list[ResultOut]
    totals: ResultTotals


class MarketingOverview(BaseModel):
    campaigns_by_status: dict[str, int]
    content_by_status: dict[str, int]
    awaiting_review: int
    scheduled_next_7_days: int
    published_last_30_days: int
    results: ResultTotals
