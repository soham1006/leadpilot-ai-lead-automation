"""API response and request schemas for Leads, Workflow Runs, Human Review, Evaluation, and Settings."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class LeadSummaryOut(BaseModel):
    id: str
    source: str
    source_event_type: str | None
    source_external_id: str | None
    username: str | None
    name: str | None
    email: str | None
    phone: str | None
    company: str | None
    location: str | None
    latest_message: str
    score_category: str | None
    numerical_score: int | None
    confidence: float | None
    qualification_completeness: float
    status: str
    assigned_owner: str
    opted_out: bool
    followup_count: int
    human_review_required: bool
    prompt_version: str
    model_version: str
    created_at: datetime
    updated_at: datetime
    last_contacted_at: datetime | None


class FollowUpOut(BaseModel):
    id: str
    lead_id: str
    message_type: str
    channel: str
    content: str
    booking_options: dict | None
    delivery_status: str
    retry_attempts: int
    is_simulated: bool
    error_message: str | None
    created_at: datetime
    delivered_at: datetime | None


class HumanReviewOut(BaseModel):
    id: str
    lead_id: str
    workflow_run_id: str | None
    reason: str
    escalation_category: str
    status: str
    assigned_to: str
    reviewer_notes: str | None
    overridden_category: str | None
    decision_history: list[dict]
    created_at: datetime
    resolved_at: datetime | None
    lead_name: str | None = None
    lead_source: str | None = None
    lead_message: str | None = None
    lead_score_category: str | None = None
    lead_numerical_score: int | None = None
    lead_confidence: float | None = None
    lead_extracted_fields: dict | None = None
    lead_score_reason: str | None = None


class AuditLogOut(BaseModel):
    id: str
    execution_id: str | None
    lead_id: str | None
    event_type: str
    actor: str
    masked_input: dict | None
    model_output: dict | None
    validation_result: dict | None
    score_and_reason: dict | None
    routing_decision: dict | None
    action_taken: dict | None
    model_version: str
    prompt_version: str
    details: dict
    created_at: datetime


class WorkflowRunOut(BaseModel):
    id: str
    execution_id: str
    idempotency_key: str
    lead_id: str | None
    source: str
    status: str
    raw_payload: dict
    normalized_payload: dict | None
    stage_statuses: dict
    stage_traces: list[dict]
    ai_extraction: dict | None
    validation_result: dict | None
    scoring_decision: dict | None
    routing_decision: dict | None
    actions_taken: list[dict]
    dedup_matched: bool
    dedup_reason: str | None
    retry_count: int
    error_details: str | None
    prompt_version: str
    model_version: str
    llm_mode: str
    total_latency_ms: float
    estimated_cost_usd: float
    created_at: datetime
    completed_at: datetime | None


class LeadDetailOut(LeadSummaryOut):
    raw_input: dict
    extracted_fields: dict
    missing_fields: list[str]
    questions_asked: list[str]
    answers_received: list[str]
    clarification_attempts: int
    score_reason: str | None
    score_signals: list[dict]
    human_review_reason: str | None
    followups: list[FollowUpOut]
    workflow_runs: list[WorkflowRunOut]
    human_reviews: list[HumanReviewOut]
    audit_logs: list[AuditLogOut]


class LeadStatusUpdateRequest(BaseModel):
    target_status: str
    actor: str = "Human Operator"
    note: str | None = None


class ClarificationReplyRequest(BaseModel):
    reply_message: str = Field(..., min_length=1, max_length=4000)


class HumanReviewDecisionRequest(BaseModel):
    action: Literal["approve", "reject", "reassign"]
    assigned_to: str | None = None
    notes: str | None = None
    override_category: Literal["HOT", "WARM", "COLD"] | None = None
    actor: str = "Senior Sales Reviewer"


class FailedExecutionOut(BaseModel):
    id: str
    workflow_run_id: str | None
    lead_id: str | None
    error_type: str
    failed_stage: str
    retry_count: int
    error_message: str
    payload: dict
    resolution_status: str
    created_at: datetime
    resolved_at: datetime | None


class SystemSettingsOut(BaseModel):
    app_env: str
    llm_provider: str
    llm_model: str
    llm_mode: str
    api_key_configured: bool
    prompt_version: str
    available_prompt_versions: list[str]
    hot_score_threshold: int
    warm_score_threshold: int
    low_confidence_threshold: float
    max_followups_per_lead: int


class SystemSettingsUpdateRequest(BaseModel):
    prompt_version: str | None = None
    llm_model: str | None = None
    hot_score_threshold: int | None = Field(default=None, ge=50, le=95)
    warm_score_threshold: int | None = Field(default=None, ge=15, le=74)
    low_confidence_threshold: float | None = Field(default=None, ge=0.1, le=0.95)
    max_followups_per_lead: int | None = Field(default=None, ge=1, le=10)


class IngestionResponse(BaseModel):
    execution_id: str
    workflow_run_id: str
    lead_id: str | None
    status: str
    idempotent_replay: bool = False
    dedup_matched: bool = False
    dedup_reason: str | None = None
    score_category: str | None = None
    numerical_score: int | None = None
    confidence: float | None = None
    human_review_required: bool = False
    routing_action: str | None = None
    clarifying_questions: list[str] = Field(default_factory=list)
    followup_message: str | None = None
    error_details: str | None = None
    workflow_run: WorkflowRunOut | None = None
