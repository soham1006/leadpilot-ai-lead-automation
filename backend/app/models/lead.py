"""SQLAlchemy ORM models for LeadPilot CRM, workflow executions, human reviews, and audit trails."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str = "") -> str:
    uid = uuid4().hex[:12]
    return f"{prefix}_{uid}" if prefix else uid


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("lead"))
    source: Mapped[str] = mapped_column(String(32), index=True)  # instagram | website
    source_event_type: Mapped[str | None] = mapped_column(String(32), nullable=True)  # dm | comment | lead_form | form
    source_external_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    username: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)

    # Canonical contact fields
    name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # Raw & extracted qualification payloads
    raw_input: Mapped[dict] = mapped_column(JSON, default=dict)
    latest_message: Mapped[str] = mapped_column(Text, default="")
    extracted_fields: Mapped[dict] = mapped_column(JSON, default=dict)
    qualification_completeness: Mapped[float] = mapped_column(Float, default=0.0)
    missing_fields: Mapped[list] = mapped_column(JSON, default=list)
    questions_asked: Mapped[list] = mapped_column(JSON, default=list)
    answers_received: Mapped[list] = mapped_column(JSON, default=list)
    clarification_attempts: Mapped[int] = mapped_column(Integer, default=0)

    # Scoring & explainability
    score_category: Mapped[str | None] = mapped_column(String(16), index=True, nullable=True)  # HOT | WARM | COLD
    numerical_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    score_signals: Mapped[list] = mapped_column(JSON, default=list)

    # Lifecycle & ownership
    status: Mapped[str] = mapped_column(String(32), index=True, default="New")
    assigned_owner: Mapped[str] = mapped_column(String(120), default="AI Qualification Agent")
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    followup_count: Mapped[int] = mapped_column(Integer, default=0)
    human_review_required: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    human_review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, default=False)

    # Metadata & versioning
    prompt_version: Mapped[str] = mapped_column(String(32), default="v2")
    model_version: Mapped[str] = mapped_column(String(64), default="deterministic-fallback")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    last_contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    identities: Mapped[list["LeadIdentity"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan"
    )
    workflow_runs: Mapped[list["WorkflowRun"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="desc(WorkflowRun.created_at)"
    )
    followups: Mapped[list["FollowUpMessage"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="desc(FollowUpMessage.created_at)"
    )
    human_reviews: Mapped[list["HumanReviewTask"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="desc(HumanReviewTask.created_at)"
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="desc(AuditLog.created_at)"
    )


class LeadIdentity(Base):
    """Cross-channel identity keys linked to a canonical Lead for deterministic deduplication."""

    __tablename__ = "lead_identities"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_identity_source_external"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(32))
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    normalized_email: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    normalized_phone: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    username: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    lead: Mapped["Lead"] = relationship(back_populates="identities")


class WorkflowRun(Base):
    """Persisted stage-by-stage execution record for every ingestion/retry run."""

    __tablename__ = "workflow_runs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("wfr"))
    execution_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=lambda: new_id("exec"))
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"), index=True, nullable=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True, default="running")  # running | completed | failed | handed_over | duplicate_skipped

    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    normalized_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    stage_statuses: Mapped[dict] = mapped_column(JSON, default=dict)
    stage_traces: Mapped[list] = mapped_column(JSON, default=list)
    ai_extraction: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validation_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    scoring_decision: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    routing_decision: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    actions_taken: Mapped[list] = mapped_column(JSON, default=list)

    dedup_matched: Mapped[bool] = mapped_column(Boolean, default=False)
    dedup_reason: Mapped[str | None] = mapped_column(String(160), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)

    prompt_version: Mapped[str] = mapped_column(String(32), default="v2")
    model_version: Mapped[str] = mapped_column(String(64), default="deterministic-fallback")
    llm_mode: Mapped[str] = mapped_column(String(32), default="deterministic_fallback")
    total_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead: Mapped["Lead | None"] = relationship(back_populates="workflow_runs")


class FollowUpMessage(Base):
    """Outbound automated follow-up and consultation invite log (simulated or real)."""

    __tablename__ = "followup_messages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("msg"))
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    workflow_run_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True, index=True)

    message_type: Mapped[str] = mapped_column(String(40))  # consultation_invite | warm_followup | clarifying_question | cold_nurture
    channel: Mapped[str] = mapped_column(String(32))  # instagram_dm | email | teams_meet_invite
    content: Mapped[str] = mapped_column(Text)
    booking_options: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    delivery_status: Mapped[str] = mapped_column(String(32), default="simulated_sent")  # simulated_sent | failed | blocked_opt_out | blocked_rate_limit
    retry_attempts: Mapped[int] = mapped_column(Integer, default=0)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead: Mapped["Lead"] = relationship(back_populates="followups")


class HumanReviewTask(Base):
    """Human-in-the-loop escalation queue with decision history and feedback loop."""

    __tablename__ = "human_review_tasks"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("rev"))
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    workflow_run_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    escalation_category: Mapped[str] = mapped_column(String(64), index=True)  # low_confidence | sensitive_case | prompt_injection | hot_approval | manual
    status: Mapped[str] = mapped_column(String(32), index=True, default="pending")  # pending | approved | rejected | reassigned
    assigned_to: Mapped[str] = mapped_column(String(120), default="Sales Lead Triage")
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    overridden_category: Mapped[str | None] = mapped_column(String(16), nullable=True)
    decision_history: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead: Mapped["Lead"] = relationship(back_populates="human_reviews")


class FailedExecution(Base):
    """Persisted error queue for failed LLM, database, or delivery steps with safe retry."""

    __tablename__ = "failed_executions"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("err"))
    workflow_run_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"), nullable=True)
    error_type: Mapped[str] = mapped_column(String(64), index=True)
    failed_stage: Mapped[str] = mapped_column(String(64), index=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    resolution_status: Mapped[str] = mapped_column(String(32), index=True, default="open")  # open | retried | resolved | dismissed

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """Immutable audit log recording masked inputs, model outputs, decisions, and transitions."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_lead_created", "lead_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: new_id("aud"))
    execution_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"), index=True, nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    actor: Mapped[str] = mapped_column(String(80), default="system")

    masked_input: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    model_output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validation_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    score_and_reason: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    routing_decision: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    action_taken: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    model_version: Mapped[str] = mapped_column(String(64), default="deterministic-fallback")
    prompt_version: Mapped[str] = mapped_column(String(32), default="v2")
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    lead: Mapped["Lead | None"] = relationship(back_populates="audit_logs")


class SystemSetting(Base):
    """Runtime-configurable non-secret platform settings."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
