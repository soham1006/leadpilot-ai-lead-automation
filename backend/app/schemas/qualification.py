"""Pydantic v2 schemas for structured AI qualification output and validation results."""

from typing import Literal

from pydantic import BaseModel, Field


class EvidenceQuotes(BaseModel):
    business_need: str | None = None
    budget: str | None = None
    timeline: str | None = None
    decision_maker: str | None = None
    service_fit: str | None = None


class QualificationExtraction(BaseModel):
    """Strictly typed schema validated on every LLM/fallback qualification output."""

    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    location: str | None = None
    service_requirement: str | None = None
    business_need: str | None = None
    budget_amount: float | None = Field(default=None, ge=0)
    budget_currency: str | None = None
    budget_text: str | None = None
    project_timeline: str | None = None
    timeline_urgency: Literal["immediate", "near_term", "exploratory", "unspecified"] = "unspecified"
    decision_maker_status: Literal["confirmed", "influencer", "non_decision_maker", "unknown"] = "unknown"
    decision_making_authority: str | None = None
    contact_preference: str | None = None
    additional_context: str | None = None
    missing_critical_info: list[str] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list, max_length=2)
    qualification_completeness: float = Field(default=0.0, ge=0.0, le=1.0)

    # Evidence & guardrail annotations
    evidence_quotes: EvidenceQuotes = Field(default_factory=EvidenceQuotes)
    is_student_or_job_or_spam: bool = False
    non_commercial_reason: str | None = None
    sensitive_flags: list[str] = Field(default_factory=list)
    injection_detected: bool = False
    opt_out_requested: bool = False
    contradiction_detected: bool = False
    contradiction_notes: str | None = None
    language_detected: str = "en"


class ValidationResult(BaseModel):
    is_valid: bool
    attempts: int = 1
    repaired: bool = False
    used_fallback: bool = False
    errors: list[str] = Field(default_factory=list)
    llm_mode: str = "deterministic_fallback"
    model_version: str = "deterministic-fallback"
    prompt_version: str = "v2"
    latency_ms: float = 0.0
    estimated_cost_usd: float = 0.0
