"""FastAPI REST API routes for LeadPilot."""

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import EVALUATION_DIR, PROMPTS_DIR, get_settings
from app.core.state_machine import InvalidStateTransitionError, LeadStatus
from app.database.session import get_db
from app.models.lead import (
    AuditLog,
    FailedExecution,
    FollowUpMessage,
    HumanReviewTask,
    Lead,
    SystemSetting,
    WorkflowRun,
    utc_now,
)
from app.schemas.api import (
    AuditLogOut,
    ClarificationReplyRequest,
    FailedExecutionOut,
    FollowUpOut,
    HumanReviewDecisionRequest,
    HumanReviewOut,
    IngestionResponse,
    LeadDetailOut,
    LeadStatusUpdateRequest,
    LeadSummaryOut,
    SystemSettingsOut,
    SystemSettingsUpdateRequest,
    WorkflowRunOut,
)
from app.schemas.ingestion import (
    InstagramWebhookPayload,
    NormalizedLeadInput,
    WebsiteEnquiryPayload,
)
from app.services.crm_service import CRMService
from app.services.llm_service import get_available_prompt_versions
from app.services.workflow_engine import WorkflowEngine, load_runtime_overrides

router = APIRouter(prefix="/api")


def _engine() -> WorkflowEngine:
    return WorkflowEngine()


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "llm_mode": settings.active_llm_mode,
        "prompt_version": settings.prompt_version,
    }


@router.get("/dashboard/overview")
def dashboard_overview(
    source: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    lead_q = select(Lead).where(Lead.created_at >= cutoff)
    if source and source != "all":
        lead_q = lead_q.where(Lead.source == source)
    leads = db.execute(lead_q.order_by(desc(Lead.created_at))).scalars().all()

    total_leads = len(leads)
    hot_leads = sum(1 for l in leads if l.score_category == "HOT")
    warm_leads = sum(1 for l in leads if l.score_category == "WARM")
    cold_leads = sum(1 for l in leads if l.score_category == "COLD")
    opted_out = sum(1 for l in leads if l.opted_out or l.status == LeadStatus.OPTED_OUT.value)

    pending_reviews = (
        db.execute(select(func.count(HumanReviewTask.id)).where(HumanReviewTask.status == "pending")).scalar()
        or 0
    )
    open_failures = (
        db.execute(select(func.count(FailedExecution.id)).where(FailedExecution.resolution_status == "open")).scalar()
        or 0
    )

    msg_q = select(FollowUpMessage).where(FollowUpMessage.created_at >= cutoff)
    followups = db.execute(msg_q).scalars().all()
    followups_sent = sum(1 for m in followups if m.delivery_status == "simulated_sent")

    runs_q = select(WorkflowRun).where(WorkflowRun.created_at >= cutoff)
    if source and source != "all":
        runs_q = runs_q.where(WorkflowRun.source == source)
    runs = db.execute(runs_q.order_by(desc(WorkflowRun.created_at))).scalars().all()

    avg_latency = round(
        sum(r.total_latency_ms for r in runs) / len(runs), 1
    ) if runs else 0.0
    avg_completeness = round(
        (sum(l.qualification_completeness for l in leads) / total_leads) * 100, 1
    ) if total_leads else 0.0
    avg_confidence = round(
        sum((l.confidence or 0.0) for l in leads) / total_leads, 2
    ) if total_leads else 0.0

    # Source breakdown
    ig_count = sum(1 for l in leads if l.source == "instagram")
    web_count = sum(1 for l in leads if l.source == "website")

    # Status distribution
    status_counts: dict[str, int] = {}
    for l in leads:
        status_counts[l.status] = status_counts.get(l.status, 0) + 1

    # Recent activity
    recent_audits = db.execute(
        select(AuditLog).order_by(desc(AuditLog.created_at)).limit(10)
    ).scalars().all()

    return {
        "metrics": {
            "total_leads": total_leads,
            "hot_leads": hot_leads,
            "warm_leads": warm_leads,
            "cold_leads": cold_leads,
            "pending_human_reviews": pending_reviews,
            "followups_sent": followups_sent,
            "opted_out_leads": opted_out,
            "open_failures": open_failures,
            "qualification_completeness_pct": avg_completeness,
            "avg_confidence": avg_confidence,
            "avg_workflow_latency_ms": avg_latency,
            "total_workflow_runs": len(runs),
        },
        "distribution": [
            {"category": "HOT", "count": hot_leads},
            {"category": "WARM", "count": warm_leads},
            {"category": "COLD", "count": cold_leads},
        ],
        "source_breakdown": [
            {"source": "Instagram", "count": ig_count},
            {"source": "Website", "count": web_count},
        ],
        "status_breakdown": [
            {"status": k, "count": v} for k, v in status_counts.items()
        ],
        "workflow_health": {
            "completed": sum(1 for r in runs if r.status == "completed"),
            "handed_over": sum(1 for r in runs if r.status == "handed_over"),
            "failed": sum(1 for r in runs if r.status == "failed"),
            "duplicate_skipped": sum(1 for r in runs if r.status == "duplicate_skipped"),
        },
        "recent_leads": [LeadSummaryOut.model_validate(l, from_attributes=True) for l in leads[:6]],
        "recent_activity": [AuditLogOut.model_validate(a, from_attributes=True) for a in recent_audits],
        "synthetic_demo_notice": "Metrics reflect live database records (initial records are clearly labelled synthetic demo leads).",
    }


@router.post("/webhooks/instagram", response_model=IngestionResponse)
def ingest_instagram(
    payload: InstagramWebhookPayload,
    prompt_version: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return _engine().process_instagram(db, payload, prompt_version=prompt_version)


@router.post("/webhooks/website", response_model=IngestionResponse)
def ingest_website(
    payload: WebsiteEnquiryPayload,
    prompt_version: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return _engine().process_website(db, payload, prompt_version=prompt_version)


@router.get("/leads")
def list_leads(
    search: str | None = Query(default=None),
    source: str | None = Query(default=None),
    score_category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = select(Lead)
    if search:
        term = f"%{search.strip()}%"
        q = q.where(
            or_(
                Lead.name.ilike(term),
                Lead.email.ilike(term),
                Lead.company.ilike(term),
                Lead.username.ilike(term),
                Lead.latest_message.ilike(term),
            )
        )
    if source and source != "all":
        q = q.where(Lead.source == source)
    if score_category and score_category != "all":
        q = q.where(Lead.score_category == score_category)
    if status and status != "all":
        q = q.where(Lead.status == status)

    sort_col_map = {
        "created_at": Lead.created_at,
        "updated_at": Lead.updated_at,
        "numerical_score": Lead.numerical_score,
        "confidence": Lead.confidence,
        "name": Lead.name,
    }
    sort_col = sort_col_map.get(sort_by, Lead.created_at)
    q = q.order_by(desc(sort_col) if sort_dir == "desc" else sort_col)

    all_rows = db.execute(q).scalars().all()
    total = len(all_rows)
    start = (page - 1) * page_size
    items = all_rows[start : start + page_size]

    return {
        "items": [LeadSummaryOut.model_validate(l, from_attributes=True) for l in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/leads/{lead_id}", response_model=LeadDetailOut)
def get_lead_detail(lead_id: str, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return LeadDetailOut(
        **LeadSummaryOut.model_validate(lead, from_attributes=True).model_dump(),
        raw_input=lead.raw_input or {},
        extracted_fields=lead.extracted_fields or {},
        missing_fields=lead.missing_fields or [],
        questions_asked=lead.questions_asked or [],
        answers_received=lead.answers_received or [],
        clarification_attempts=lead.clarification_attempts or 0,
        score_reason=lead.score_reason,
        score_signals=lead.score_signals or [],
        human_review_reason=lead.human_review_reason,
        followups=[FollowUpOut.model_validate(m, from_attributes=True) for m in lead.followups],
        workflow_runs=[WorkflowRunOut.model_validate(r, from_attributes=True) for r in lead.workflow_runs],
        human_reviews=[HumanReviewOut.model_validate(h, from_attributes=True) for h in lead.human_reviews],
        audit_logs=[AuditLogOut.model_validate(a, from_attributes=True) for a in lead.audit_logs],
    )


@router.patch("/leads/{lead_id}/status")
def update_lead_status(
    lead_id: str,
    body: LeadStatusUpdateRequest,
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    try:
        new_status = CRMService.transition_status(
            db, lead, body.target_status, actor=body.actor, note=body.note
        )
        if new_status == LeadStatus.OPTED_OUT:
            lead.opted_out = True
        db.commit()
        return {"id": lead.id, "status": lead.status, "opted_out": lead.opted_out}
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/leads/{lead_id}/clarify", response_model=IngestionResponse)
def submit_clarification_reply(
    lead_id: str,
    body: ClarificationReplyRequest,
    db: Session = Depends(get_db),
):
    """Simulate a lead answering clarifying questions and re-running qualification + scoring."""
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")

    answers = list(lead.answers_received or [])
    answers.append(body.reply_message)
    lead.answers_received = answers
    db.flush()

    combined_message = f"{lead.latest_message}\nFollow-up reply: {body.reply_message}"
    normalized = NormalizedLeadInput(
        source=lead.source if lead.source in {"instagram", "website"} else "website",
        event_type=lead.source_event_type or "clarification_reply",
        external_id=lead.source_external_id,
        idempotency_key=f"clarify_{lead.id}_{len(answers)}_{hash(body.reply_message) & 0xFFFF}",
        full_name=lead.name,
        username=lead.username,
        email=lead.email,
        phone=lead.phone,
        company=lead.company,
        location=lead.location,
        service_required=(lead.extracted_fields or {}).get("service_requirement"),
        stated_budget=(lead.extracted_fields or {}).get("budget_text"),
        stated_timeline=(lead.extracted_fields or {}).get("project_timeline"),
        message=combined_message,
        timestamp=utc_now(),
        raw_payload={"clarification_reply": body.reply_message, "lead_id": lead.id},
    )
    return _engine().execute_normalized(db, normalized)


@router.post("/leads/{lead_id}/opt-out")
def opt_out_lead(lead_id: str, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    lead.opted_out = True
    try:
        CRMService.transition_status(
            db, lead, LeadStatus.OPTED_OUT, actor="compliance_action", note="Manual opt-out requested."
        )
    except InvalidStateTransitionError:
        lead.status = LeadStatus.OPTED_OUT.value
    db.commit()
    return {"id": lead.id, "status": lead.status, "opted_out": lead.opted_out}


@router.get("/workflows", response_model=list[WorkflowRunOut])
def list_workflow_runs(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = select(WorkflowRun).order_by(desc(WorkflowRun.created_at)).limit(limit)
    if status and status != "all":
        q = select(WorkflowRun).where(WorkflowRun.status == status).order_by(desc(WorkflowRun.created_at)).limit(limit)
    runs = db.execute(q).scalars().all()
    return [WorkflowRunOut.model_validate(r, from_attributes=True) for r in runs]


@router.get("/workflows/{run_id}", response_model=WorkflowRunOut)
def get_workflow_run(run_id: str, db: Session = Depends(get_db)):
    run = db.get(WorkflowRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found.")
    return WorkflowRunOut.model_validate(run, from_attributes=True)


@router.get("/reviews", response_model=list[HumanReviewOut])
def list_human_reviews(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = select(HumanReviewTask).order_by(desc(HumanReviewTask.created_at))
    if status and status != "all":
        q = q.where(HumanReviewTask.status == status)
    tasks = db.execute(q).scalars().all()
    out: list[HumanReviewOut] = []
    for t in tasks:
        lead = db.get(Lead, t.lead_id)
        out.append(
            HumanReviewOut(
                id=t.id,
                lead_id=t.lead_id,
                workflow_run_id=t.workflow_run_id,
                reason=t.reason,
                escalation_category=t.escalation_category,
                status=t.status,
                assigned_to=t.assigned_to,
                reviewer_notes=t.reviewer_notes,
                overridden_category=t.overridden_category,
                decision_history=t.decision_history or [],
                created_at=t.created_at,
                resolved_at=t.resolved_at,
                lead_name=lead.name if lead else None,
                lead_source=lead.source if lead else None,
                lead_message=lead.latest_message if lead else None,
                lead_score_category=lead.score_category if lead else None,
                lead_numerical_score=lead.numerical_score if lead else None,
                lead_confidence=lead.confidence if lead else None,
                lead_extracted_fields=lead.extracted_fields if lead else None,
                lead_score_reason=lead.score_reason if lead else None,
            )
        )
    return out


@router.post("/reviews/{review_id}/decide")
def decide_human_review(
    review_id: str,
    body: HumanReviewDecisionRequest,
    db: Session = Depends(get_db),
):
    task = db.get(HumanReviewTask, review_id)
    if not task:
        raise HTTPException(status_code=404, detail="Human review task not found.")
    lead = db.get(Lead, task.lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Associated lead not found.")

    history = list(task.decision_history or [])
    history.append({
        "timestamp": utc_now().isoformat(),
        "actor": body.actor,
        "action": body.action,
        "notes": body.notes,
        "override_category": body.override_category,
        "assigned_to": body.assigned_to,
    })
    task.decision_history = history
    task.reviewer_notes = body.notes

    if body.action == "reassign":
        task.status = "reassigned"
        if body.assigned_to:
            task.assigned_to = body.assigned_to
            lead.assigned_owner = body.assigned_to
    elif body.action == "approve":
        task.status = "approved"
        task.resolved_at = utc_now()
        if body.override_category:
            task.overridden_category = body.override_category
            lead.score_category = body.override_category
        lead.human_review_required = False
        lead.assigned_owner = body.assigned_to or body.actor
        if not lead.opted_out:
            CRMService.transition_status(
                db, lead, LeadStatus.FOLLOWUP_SENT, actor=body.actor,
                note=f"Human review approved: {body.notes or 'Proceeding with manual outreach.'}"
            )
    elif body.action == "reject":
        task.status = "rejected"
        task.resolved_at = utc_now()
        if body.override_category:
            task.overridden_category = body.override_category
            lead.score_category = body.override_category
        lead.human_review_required = False
        lead.assigned_owner = body.actor
        if not lead.opted_out:
            CRMService.transition_status(
                db, lead, LeadStatus.CLOSED, actor=body.actor,
                note=f"Human review rejected/closed: {body.notes or 'Rejected by reviewer.'}"
            )

    CRMService.record_audit(
        db=db,
        execution_id=None,
        lead_id=lead.id,
        event_type="human_review_decision",
        actor=body.actor,
        model_version=lead.model_version,
        prompt_version=lead.prompt_version,
        details={
            "review_id": task.id,
            "action": body.action,
            "override_category": body.override_category,
            "notes": body.notes,
        },
    )
    db.commit()
    return {"id": task.id, "status": task.status, "lead_status": lead.status}


@router.get("/failures", response_model=list[FailedExecutionOut])
def list_failed_executions(db: Session = Depends(get_db)):
    rows = db.execute(select(FailedExecution).order_by(desc(FailedExecution.created_at))).scalars().all()
    return [FailedExecutionOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/failures/{failure_id}/retry", response_model=IngestionResponse)
def retry_failed_execution(failure_id: str, db: Session = Depends(get_db)):
    failure = db.get(FailedExecution, failure_id)
    if not failure:
        raise HTTPException(status_code=404, detail="Failed execution record not found.")

    raw = dict(failure.payload or {})
    # Clear simulated delivery fault on manual recovery retry so operator can confirm recovery
    raw["simulate_delivery_failure"] = False
    raw["simulate_malformed_llm"] = False
    existing_run = db.get(WorkflowRun, failure.workflow_run_id) if failure.workflow_run_id else None

    if raw.get("source") == "instagram":
        from app.services.capture_service import CaptureService

        norm = CaptureService.normalize_instagram(InstagramWebhookPayload(**raw))
    else:
        from app.services.capture_service import CaptureService

        norm = CaptureService.normalize_website(WebsiteEnquiryPayload(**raw))

    failure.retry_count += 1
    result = _engine().execute_normalized(
        db,
        norm,
        skip_idempotency_check=True,
        existing_run_to_retry=existing_run,
    )
    if result.status != "failed":
        failure.resolution_status = "resolved"
        failure.resolved_at = utc_now()
    db.commit()
    return result


@router.post("/failures/{failure_id}/dismiss")
def dismiss_failed_execution(failure_id: str, db: Session = Depends(get_db)):
    failure = db.get(FailedExecution, failure_id)
    if not failure:
        raise HTTPException(status_code=404, detail="Failed execution record not found.")
    failure.resolution_status = "dismissed"
    failure.resolved_at = utc_now()
    db.commit()
    return {"id": failure.id, "resolution_status": failure.resolution_status}


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    event_type: str | None = Query(default=None),
    lead_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)
    if event_type and event_type != "all":
        q = q.where(AuditLog.event_type == event_type)
    if lead_id:
        q = q.where(AuditLog.lead_id == lead_id)
    rows = db.execute(q).scalars().all()
    return [AuditLogOut.model_validate(r, from_attributes=True) for r in rows]


@router.get("/evaluation/report")
def get_evaluation_report():
    """Return latest persisted evaluation report JSONs from evaluation/."""
    results_path = EVALUATION_DIR / "results.json"
    comp_path = EVALUATION_DIR / "comparison_report.json"
    cm_path = EVALUATION_DIR / "confusion_matrix.json"
    clf_path = EVALUATION_DIR / "classification_report.json"
    dataset_path = EVALUATION_DIR / "dataset.json"

    if not results_path.exists():
        return {"available": False, "message": "Evaluation has not been run yet. Click Run Evaluation to execute."}

    return {
        "available": True,
        "results": json.loads(results_path.read_text(encoding="utf-8")),
        "comparison": json.loads(comp_path.read_text(encoding="utf-8")) if comp_path.exists() else None,
        "confusion_matrix": json.loads(cm_path.read_text(encoding="utf-8")) if cm_path.exists() else None,
        "classification_report": json.loads(clf_path.read_text(encoding="utf-8")) if clf_path.exists() else None,
        "dataset_size": len(json.loads(dataset_path.read_text(encoding="utf-8"))) if dataset_path.exists() else 0,
    }


@router.post("/evaluation/run")
def run_evaluation_endpoint():
    """Execute the full end-to-end synthetic evaluation harness and return metrics."""
    from evaluation.run_evaluation import run_full_evaluation

    summary = run_full_evaluation()
    return {"status": "completed", **summary}


@router.get("/settings", response_model=SystemSettingsOut)
def get_system_settings(db: Session = Depends(get_db)):
    settings = get_settings()
    overrides = load_runtime_overrides(db)
    return SystemSettingsOut(
        app_env=settings.app_env,
        llm_provider=settings.effective_llm_provider,
        llm_model=overrides.get("llm_model", settings.llm_model),
        llm_mode=settings.active_llm_mode,
        api_key_configured=bool(settings.llm_api_key.strip()),
        prompt_version=overrides.get("prompt_version", settings.prompt_version),
        available_prompt_versions=get_available_prompt_versions(),
        hot_score_threshold=int(overrides.get("hot_score_threshold", settings.hot_score_threshold)),
        warm_score_threshold=int(overrides.get("warm_score_threshold", settings.warm_score_threshold)),
        low_confidence_threshold=float(
            overrides.get("low_confidence_threshold", settings.low_confidence_threshold)
        ),
        max_followups_per_lead=int(overrides.get("max_followups_per_lead", settings.max_followups_per_lead)),
    )


@router.put("/settings", response_model=SystemSettingsOut)
def update_system_settings(body: SystemSettingsUpdateRequest, db: Session = Depends(get_db)):
    row = db.get(SystemSetting, "runtime_config")
    current = dict(row.value) if row and isinstance(row.value, dict) else {}
    updates = body.model_dump(exclude_none=True)
    current.update(updates)
    if row is None:
        row = SystemSetting(key="runtime_config", value=current)
        db.add(row)
    else:
        row.value = current
    db.commit()
    return get_system_settings(db)


@router.get("/prompts")
def list_prompts():
    meta_file = PROMPTS_DIR / "prompt_versions.json"
    if not meta_file.exists():
        return {"versions": {}}
    return json.loads(meta_file.read_text(encoding="utf-8"))
