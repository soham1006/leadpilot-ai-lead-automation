"""Pydantic v2 schemas for multi-source lead ingestion and canonical normalization."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class InstagramWebhookPayload(BaseModel):
    source: Literal["instagram"] = "instagram"
    event_type: Literal["dm", "comment", "lead_form"] = "dm"
    external_id: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=128)
    name: str | None = Field(default=None, max_length=160)
    username: str | None = Field(default=None, max_length=128)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=160)
    message: str = Field(..., min_length=1, max_length=8000)
    timestamp: datetime | None = None
    simulate_delivery_failure: bool = False
    simulate_malformed_llm: bool = False


class WebsiteEnquiryPayload(BaseModel):
    source: Literal["website"] = "website"
    external_id: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=160)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=160)
    service_required: str | None = Field(default=None, max_length=200)
    budget: str | None = Field(default=None, max_length=120)
    timeline: str | None = Field(default=None, max_length=120)
    message: str = Field(..., min_length=1, max_length=8000)
    timestamp: datetime | None = None
    simulate_delivery_failure: bool = False
    simulate_malformed_llm: bool = False

    @field_validator("email")
    @classmethod
    def normalize_blank_email(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            return None
        return v.strip() if v else None


class NormalizedLeadInput(BaseModel):
    """Canonical normalized schema shared across Instagram, Website, and evaluation cases."""

    source: Literal["instagram", "website"]
    event_type: str
    external_id: str | None = None
    idempotency_key: str
    full_name: str | None = None
    username: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    location: str | None = None
    service_required: str | None = None
    stated_budget: str | None = None
    stated_timeline: str | None = None
    message: str
    timestamp: datetime
    raw_payload: dict
    simulate_delivery_failure: bool = False
    simulate_malformed_llm: bool = False
