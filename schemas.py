from typing import Literal
from datetime import date
from pydantic import BaseModel, Field


class SourceEvidence(BaseModel):

    field: str
    page_number: int | None = None
    excerpt: str


class Opportunity(BaseModel):

    title: str

    opportunity_type: Literal[
        "Grant",
        "Award",
        "Funding",
        "Challenge",
        "Accelerator",
        "Tender",
        "Recruitment",
        "Regulatory",
        "Accreditation",
        "Consultation",
        "Other",
        "Unknown"
    ]

    is_relevant: bool

    organisation: str | None = None

    summary: str

    eligibility: list[str] = Field(
        default_factory=list
    )

    funding_amount: str | None = None

    publication_date: date | None = None

    application_deadline: date | None = None

    application_url: str | None = None

    status: Literal[
        "Open",
        "Closed",
        "Upcoming",
        "Cancelled",
        "Suspended",
        "Unknown",
        "Not Applicable"
    ]

    relevance_reason: str

    source_evidence: list[SourceEvidence] = Field(
        default_factory=list
    )

    review_required: bool

    review_reason: str | None = None