import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.core.money import format_minor as format_minor
from app.core.money import minor_unit_exponent as minor_unit_exponent
from app.models.crm import (
    ContactStage,
    DealStage,
    InteractionKind,
    ReferralDirection,
    ReferralStatus,
)
from app.schemas.tasks import PersonRef


def _text(max_length: int, min_length: int = 0) -> object:
    return StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)


Name = Annotated[str, _text(160, 1)]
Short = Annotated[str, _text(160)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
# Integer minor units (cents). Up to 10^13 = 100 billion in a 2-decimal currency.
AmountMinor = Annotated[int, Field(ge=0, le=10_000_000_000_000)]


def _blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Contacts -------------------------------------------------------------


class ContactCreate(_Strict):
    full_name: Name
    email: EmailStr | None = None
    phone: Annotated[str, _text(40)] | None = None
    company: Short | None = None
    job_title: Annotated[str, _text(120)] | None = None
    stage: ContactStage = ContactStage.LEAD
    source: Annotated[str, _text(60, 1)] = "manual"
    notes: Annotated[str, _text(10_000)] = ""
    next_follow_up_on: date | None = None
    owner_id: uuid.UUID | None = None

    _blanks = field_validator("email", "phone", "company", "job_title", mode="before")(
        _blank_to_none
    )

    @field_validator("email", mode="after")
    @classmethod
    def _lower(cls, value: str | None) -> str | None:
        return value.lower() if value else None


class ContactUpdate(_Strict):
    full_name: Name | None = None
    email: EmailStr | None = None
    phone: Annotated[str, _text(40)] | None = None
    company: Short | None = None
    job_title: Annotated[str, _text(120)] | None = None
    stage: ContactStage | None = None
    source: Annotated[str, _text(60, 1)] | None = None
    notes: Annotated[str, _text(10_000)] | None = None
    next_follow_up_on: date | None = None
    owner_id: uuid.UUID | None = None

    _blanks = field_validator("email", "phone", "company", "job_title", mode="before")(
        _blank_to_none
    )

    @field_validator("email", mode="after")
    @classmethod
    def _lower(cls, value: str | None) -> str | None:
        return value.lower() if value else None


class ContactOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str | None
    phone: str | None
    company: str | None
    job_title: str | None
    stage: ContactStage
    source: str
    notes: str
    next_follow_up_on: date | None
    owner: PersonRef | None
    last_interaction_at: datetime | None
    open_deal_count: int
    created_at: datetime
    updated_at: datetime


class ContactPage(BaseModel):
    items: list[ContactOut]
    total: int


# --- Interactions ---------------------------------------------------------


class InteractionCreate(_Strict):
    kind: InteractionKind = InteractionKind.NOTE
    occurred_at: datetime | None = None
    summary: Annotated[str, _text(5_000, 1)]


class InteractionOut(BaseModel):
    id: uuid.UUID
    contact_id: uuid.UUID
    kind: InteractionKind
    occurred_at: datetime
    summary: str
    recorded_by_agent: str | None
    task_id: uuid.UUID | None
    created_by: PersonRef | None
    created_at: datetime


# --- Deals ----------------------------------------------------------------


class DealCreate(_Strict):
    contact_id: uuid.UUID
    title: Name
    stage: DealStage = DealStage.NEW
    amount_minor: AmountMinor | None = None
    currency: Currency = "INR"
    expected_close_on: date | None = None
    owner_id: uuid.UUID | None = None


class DealUpdate(_Strict):
    title: Name | None = None
    stage: DealStage | None = None
    amount_minor: AmountMinor | None = None
    currency: Currency | None = None
    expected_close_on: date | None = None
    lost_reason: Annotated[str, _text(300)] | None = None
    owner_id: uuid.UUID | None = None


class DealOut(BaseModel):
    id: uuid.UUID
    contact_id: uuid.UUID
    contact_name: str
    title: str
    stage: DealStage
    amount_minor: int | None
    currency: str
    expected_close_on: date | None
    closed_at: datetime | None
    lost_reason: str | None
    owner: PersonRef | None
    created_at: datetime
    updated_at: datetime


class MoneyTotal(BaseModel):
    """An exact sum in one currency. Amounts in different currencies are never added."""

    currency: str
    amount_minor: int


class StageSummary(BaseModel):
    stage: DealStage
    count: int
    unpriced: int
    totals: list[MoneyTotal]


class PipelineSummary(BaseModel):
    stages: list[StageSummary]
    open_count: int
    open_totals: list[MoneyTotal]
    won_count: int
    lost_count: int
    # won / (won + lost) over closed deals; None until a deal has closed.
    win_rate: float | None


# --- Referrals ------------------------------------------------------------


class ReferralCreate(_Strict):
    direction: ReferralDirection
    partner_contact_id: uuid.UUID
    referred_contact_id: uuid.UUID
    chapter: Annotated[str, _text(120)] | None = None
    status: ReferralStatus = ReferralStatus.OPEN
    amount_minor: AmountMinor | None = None
    currency: Currency = "INR"
    referred_on: date
    notes: Annotated[str, _text(5_000)] = ""

    _blanks = field_validator("chapter", mode="before")(_blank_to_none)


class ReferralUpdate(_Strict):
    status: ReferralStatus | None = None
    chapter: Annotated[str, _text(120)] | None = None
    amount_minor: AmountMinor | None = None
    currency: Currency | None = None
    notes: Annotated[str, _text(5_000)] | None = None


class ContactRef(BaseModel):
    id: uuid.UUID
    full_name: str
    company: str | None


class ReferralOut(BaseModel):
    id: uuid.UUID
    direction: ReferralDirection
    partner: ContactRef
    referred: ContactRef
    chapter: str | None
    status: ReferralStatus
    amount_minor: int | None
    currency: str
    referred_on: date
    notes: str
    created_by: PersonRef | None
    created_at: datetime
    updated_at: datetime


class PartnerTally(BaseModel):
    partner: ContactRef
    given: int
    received: int
    converted_received: int


class ReferralSummary(BaseModel):
    given: int
    received: int
    converted_given: int
    converted_received: int
    # Closed business from referrals marked converted, by direction and currency.
    business_from_received: list[MoneyTotal]
    business_from_given: list[MoneyTotal]
    partners: list[PartnerTally]


class ContactDetail(ContactOut):
    interactions: list[InteractionOut]
    deals: list[DealOut]
    referrals: list[ReferralOut]


class FollowUp(BaseModel):
    contact: ContactOut
    due_on: date
    overdue: bool
