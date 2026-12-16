"""Pydantic v2 schemas for explainable deterministic scoring and routing."""

from typing import Literal

from pydantic import BaseModel, Field

ScoreCategory = Literal["HOT", "WARM", "COLD"]


class ScoreSignal(BaseModel):
    name: str
    key: str
    score: int = Field(ge=0)
    max_score: int = Field(gt=0)
    evidence: str
    is_missing: bool = False


class ScoringResult(BaseModel):
    category: ScoreCategory
    numerical_score: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_explanation: str
    reason: str
    signals: list[ScoreSignal]
    missing_info: list[str] = Field(default_factory=list)
    human_review_required: bool = False
    human_review_reason: str | None = None
    escalation_category: str | None = None
    cap_applied: str | None = None


class RoutingDecision(BaseModel):
    target_status: str
    action_type: str  # consultation_invite | warm_followup | cold_nurture | human_handover | opt_out_block
    channel: str
    requires_human_review: bool = False
    send_automated_message: bool = False
    rationale: str
