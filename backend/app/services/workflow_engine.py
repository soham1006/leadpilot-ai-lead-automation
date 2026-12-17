"""WorkflowEngine: orchestrates Capture -> Qualify -> Dedup -> Store -> Score -> Route -> Act."""

import time
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.state_machine import LeadStatus
from app.models.lead import FailedExecution, Lead, SystemSetting, WorkflowRun, utc_now
from app.schemas.api import IngestionResponse, WorkflowRunOut
from app.schemas.ingestion import (
    InstagramWebhookPayload,
    NormalizedLeadInput,
    WebsiteEnquiryPayload,
)
from app.services.action_service import ActionService, DeliveryFailedError
from app.services.capture_service import CaptureService
from app.services.crm_service import CRMService
from app.services.dedup_service import DeduplicationService
from app.services.llm_service import LLMService
from app.services.qualification_service import QualificationService
from app.services.routing_service import RoutingService
from app.services.scoring_service import ScoringService

logger = get_logger(__name__)

PIPELINE_STAGES = [
    "capture",
    "qualify",
    "deduplicate",
    "store",
    "score",
    "route",
    "act",
]


def load_runtime_overrides(db: Session) -> dict:
    """Read runtime-configured non-secret settings from SystemSetting table if present."""
    row = db.get(SystemSetting, "runtime_config")
    return dict(row.value) if row and isinstance(row.value, dict) else {}


class WorkflowEngine:
    """End-to-end stateful pipeline with stage tracing, idempotency, and error queue persistence."""

    def __init__(self, llm_service: LLMService | None = None) -> None:
        self.llm_service = llm_service or LLMService()
        self.qualification_service = QualificationService(self.llm_service)

    def process_instagram(
        self,
        db: Session,
        payload: InstagramWebhookPayload,
        prompt_version: str | None = None,
    ) -> IngestionResponse:
        normalized = CaptureService.normalize_instagram(payload)
        return self.execute_normalized(db, normalized, prompt_version=prompt_version)

    def process_website(
        self,
        db: Session,
        payload: WebsiteEnquiryPayload,
        prompt_version: str | None = None,
    ) -> IngestionResponse:
        normalized = CaptureService.normalize_website(payload)
        return self.execute_normalized(db, normalized, prompt_version=prompt_version)

    def execute_normalized(
        self,
        db: Session,
        normalized: NormalizedLeadInput,
        prompt_version: str | None = None,
        skip_idempotency_check: bool = False,
        existing_run_to_retry: WorkflowRun | None = None,
    ) -> IngestionResponse:
        settings = get_settings()
        overrides = load_runtime_overrides(db)
        active_prompt = prompt_version or overrides.get("prompt_version") or settings.prompt_version
        hot_thresh = int(overrides.get("hot_score_threshold", settings.hot_score_threshold))
        warm_thresh = int(overrides.get("warm_score_threshold", settings.warm_score_threshold))
        low_conf = float(overrides.get("low_confidence_threshold", settings.low_confidence_threshold))
        max_followups = int(overrides.get("max_followups_per_lead", settings.max_followups_per_lead))

        # 0. Idempotency check (repeated webhooks must not create duplicate leads or follow-ups)
        if not skip_idempotency_check:
            existing_run = db.execute(
                select(WorkflowRun).where(WorkflowRun.idempotency_key == normalized.idempotency_key)
            ).scalar_one_or_none()
            if existing_run and existing_run.status in {"completed", "handed_over", "duplicate_skipped"}:
                lead = db.get(Lead, existing_run.lead_id) if existing_run.lead_id else None
                CRMService.record_audit(
                    db=db,
                    execution_id=existing_run.execution_id,
                    lead_id=existing_run.lead_id,
                    event_type="idempotent_replay",
                    actor="workflow_engine",
                    masked_input=normalized.raw_payload,
                    model_version=existing_run.model_version,
                    prompt_version=existing_run.prompt_version,
                    details={"idempotency_key": normalized.idempotency_key},
                )
                db.commit()
                return IngestionResponse(
                    execution_id=existing_run.execution_id,
                    workflow_run_id=existing_run.id,
                    lead_id=existing_run.lead_id,
                    status="duplicate_skipped",
                    idempotent_replay=True,
                    dedup_matched=existing_run.dedup_matched,
                    dedup_reason="Idempotency key already processed; skipped duplicate creation & follow-up.",
                    score_category=lead.score_category if lead else None,
                    numerical_score=lead.numerical_score if lead else None,
                    confidence=lead.confidence if lead else None,
                    human_review_required=lead.human_review_required if lead else False,
                    routing_action=(existing_run.routing_decision or {}).get("action_type"),
                    workflow_run=WorkflowRunOut.model_validate(existing_run, from_attributes=True),
                )

        run_start = time.perf_counter()
        stage_statuses = {stage: "pending" for stage in PIPELINE_STAGES}
        stage_traces: list[dict] = []

        if existing_run_to_retry is not None:
            wf_run = existing_run_to_retry
            wf_run.retry_count += 1
            wf_run.status = "running"
            wf_run.error_details = None
        else:
            execution_id = f"exec_{uuid4().hex[:12]}"
            wf_run = WorkflowRun(
                execution_id=execution_id,
                idempotency_key=normalized.idempotency_key,
                source=normalized.source,
                status="running",
                raw_payload=normalized.raw_payload,
                normalized_payload=normalized.model_dump(mode="json"),
                stage_statuses=dict(stage_statuses),
                stage_traces=list(stage_traces),
                prompt_version=active_prompt,
            )
            db.add(wf_run)
            db.flush()

        current_stage = "capture"
        lead: Lead | None = None
        try:
            # Stage 1: Capture
            t0 = time.perf_counter()
            stage_statuses["capture"] = "completed"
            stage_traces.append({
                "stage": "capture",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": f"Normalized {normalized.source}/{normalized.event_type} payload.",
            })

            # Stage 2: Pre-check existing questions if email/phone/external_id matches, then Qualify
            current_stage = "qualify"
            stage_statuses["qualify"] = "running"
            t0 = time.perf_counter()
            pre_match = DeduplicationService.find_existing_lead(db, normalized)
            previously_asked = list(pre_match.lead.questions_asked or []) if pre_match.lead else []

            extraction, validation, _guardrail = self.qualification_service.qualify(
                lead_input=normalized,
                prompt_version=active_prompt,
                previously_asked=previously_asked,
                model_override=overrides.get("llm_model"),
            )
            qual_status = "retried" if validation.repaired else "completed"
            stage_statuses["qualify"] = qual_status
            stage_traces.append({
                "stage": "qualify",
                "status": qual_status,
                "duration_ms": validation.latency_ms,
                "summary": (
                    f"Extracted fields (completeness={extraction.qualification_completeness:.0%}, "
                    f"mode={validation.llm_mode}, repaired={validation.repaired})."
                ),
            })
            wf_run.ai_extraction = extraction.model_dump(mode="json")
            wf_run.validation_result = validation.model_dump(mode="json")
            wf_run.model_version = validation.model_version
            wf_run.llm_mode = validation.llm_mode
            wf_run.estimated_cost_usd = validation.estimated_cost_usd

            # Stage 3: Deduplicate
            current_stage = "deduplicate"
            stage_statuses["deduplicate"] = "running"
            t0 = time.perf_counter()
            dedup = DeduplicationService.find_existing_lead(
                db,
                normalized,
                extracted_email=extraction.email,
                extracted_phone=extraction.phone,
            )
            wf_run.dedup_matched = dedup.lead is not None
            wf_run.dedup_reason = (
                f"Matched existing lead {dedup.lead.id} via {dedup.matched_by}"
                if dedup.lead
                else "New unique lead identity"
            )
            stage_statuses["deduplicate"] = "completed"
            stage_traces.append({
                "stage": "deduplicate",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": wf_run.dedup_reason,
            })

            # Stage 4: Store in CRM
            current_stage = "store"
            stage_statuses["store"] = "running"
            t0 = time.perf_counter()
            lead, is_new = CRMService.upsert_lead(
                db=db,
                existing_lead=dedup.lead,
                lead_input=normalized,
                extraction=extraction,
                validation=validation,
                execution_id=wf_run.execution_id,
            )
            wf_run.lead_id = lead.id
            stage_statuses["store"] = "completed"
            stage_traces.append({
                "stage": "store",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": f"{'Created' if is_new else 'Updated'} CRM lead {lead.id}.",
            })

            # Stage 5: Score
            current_stage = "score"
            stage_statuses["score"] = "running"
            t0 = time.perf_counter()
            scorer = ScoringService(
                hot_threshold=hot_thresh,
                warm_threshold=warm_thresh,
                low_confidence_threshold=low_conf,
            )
            scoring = scorer.score(
                extraction=extraction,
                validation=validation,
                clarification_attempts=lead.clarification_attempts or 0,
            )
            CRMService.apply_scoring(db, lead, scoring, execution_id=wf_run.execution_id)
            wf_run.scoring_decision = scoring.model_dump(mode="json")
            stage_statuses["score"] = "completed"
            stage_traces.append({
                "stage": "score",
                "status": "completed",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": f"{scoring.category} ({scoring.numerical_score}/100, conf={scoring.confidence:.2f}).",
            })

            # Stage 6: Route
            current_stage = "route"
            stage_statuses["route"] = "running"
            t0 = time.perf_counter()
            routing = RoutingService.decide(lead=lead, extraction=extraction, scoring=scoring)
            wf_run.routing_decision = routing.model_dump(mode="json")
            stage_statuses["route"] = "handed_over" if routing.requires_human_review else "completed"
            stage_traces.append({
                "stage": "route",
                "status": stage_statuses["route"],
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": routing.rationale,
            })

            # Stage 7: Act
            current_stage = "act"
            stage_statuses["act"] = "running"
            t0 = time.perf_counter()
            actions_taken = ActionService.execute(
                db=db,
                lead=lead,
                workflow_run_id=wf_run.id,
                execution_id=wf_run.execution_id,
                extraction=extraction,
                scoring=scoring,
                routing=routing,
                max_followups=max_followups,
                simulate_delivery_failure=normalized.simulate_delivery_failure,
            )
            wf_run.actions_taken = actions_taken
            stage_statuses["act"] = "handed_over" if routing.requires_human_review else "completed"
            stage_traces.append({
                "stage": "act",
                "status": stage_statuses["act"],
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "summary": f"Executed {len(actions_taken)} action(s): {actions_taken[0]['type'] if actions_taken else 'none'}.",
            })

            wf_run.stage_statuses = dict(stage_statuses)
            wf_run.stage_traces = list(stage_traces)
            flag_modified(wf_run, "stage_statuses")
            flag_modified(wf_run, "stage_traces")
            wf_run.status = "handed_over" if routing.requires_human_review else "completed"
            wf_run.total_latency_ms = round((time.perf_counter() - run_start) * 1000, 2)
            wf_run.completed_at = utc_now()

            CRMService.record_audit(
                db=db,
                execution_id=wf_run.execution_id,
                lead_id=lead.id,
                event_type="workflow_completed",
                actor="workflow_engine",
                masked_input=normalized.raw_payload,
                model_output=extraction.model_dump(mode="json"),
                validation_result=validation.model_dump(mode="json"),
                score_and_reason={
                    "category": scoring.category,
                    "score": scoring.numerical_score,
                    "confidence": scoring.confidence,
                    "reason": scoring.reason,
                },
                routing_decision=routing.model_dump(mode="json"),
                action_taken={"actions": actions_taken},
                model_version=validation.model_version,
                prompt_version=validation.prompt_version,
            )

            db.commit()
            db.refresh(wf_run)

            followup_text = next(
                (a.get("content") for a in actions_taken if a.get("content")),
                None,
            )
            return IngestionResponse(
                execution_id=wf_run.execution_id,
                workflow_run_id=wf_run.id,
                lead_id=lead.id,
                status=wf_run.status,
                idempotent_replay=False,
                dedup_matched=wf_run.dedup_matched,
                dedup_reason=wf_run.dedup_reason,
                score_category=scoring.category,
                numerical_score=scoring.numerical_score,
                confidence=scoring.confidence,
                human_review_required=scoring.human_review_required,
                routing_action=routing.action_type,
                clarifying_questions=extraction.clarifying_questions,
                followup_message=followup_text,
                workflow_run=WorkflowRunOut.model_validate(wf_run, from_attributes=True),
            )

        except Exception as exc:
            logger.exception("Workflow execution %s failed at stage '%s': %s", wf_run.execution_id, current_stage, exc)
            # Capture scalars before rollback in case DB session was poisoned by OperationalError/IntegrityError
            exec_id = wf_run.execution_id
            run_id = wf_run.id
            idem_key = wf_run.idempotency_key
            wf_source = wf_run.source
            wf_retries = wf_run.retry_count
            wf_prompt_ver = wf_run.prompt_version
            wf_model_ver = wf_run.model_version
            lead_id_val = lead.id if lead else None

            stage_statuses[current_stage] = "failed"
            stage_traces.append({
                "stage": current_stage,
                "status": "failed",
                "duration_ms": 0.0,
                "summary": str(exc),
            })

            err_type = (
                "delivery_failure"
                if isinstance(exc, DeliveryFailedError)
                else ("database_error" if isinstance(exc, SQLAlchemyError) else "workflow_error")
            )

            try:
                db.rollback()
                persisted_run = db.get(WorkflowRun, run_id)
                if persisted_run is None:
                    persisted_run = WorkflowRun(
                        id=run_id,
                        execution_id=exec_id,
                        idempotency_key=idem_key,
                        source=wf_source,
                        raw_payload=normalized.raw_payload,
                        normalized_payload=normalized.model_dump(mode="json"),
                        prompt_version=wf_prompt_ver,
                        model_version=wf_model_ver,
                        retry_count=wf_retries,
                    )
                    db.add(persisted_run)

                persisted_run.lead_id = lead_id_val if (lead_id_val and db.get(Lead, lead_id_val)) else None
                persisted_run.stage_statuses = dict(stage_statuses)
                persisted_run.stage_traces = list(stage_traces)
                flag_modified(persisted_run, "stage_statuses")
                flag_modified(persisted_run, "stage_traces")
                persisted_run.status = "failed"
                persisted_run.error_details = str(exc)
                persisted_run.total_latency_ms = round((time.perf_counter() - run_start) * 1000, 2)
                persisted_run.completed_at = utc_now()
                db.flush()

                if persisted_run.lead_id:
                    persisted_lead = db.get(Lead, persisted_run.lead_id)
                    if persisted_lead is not None and persisted_lead.status != LeadStatus.OPTED_OUT.value:
                        try:
                            CRMService.transition_status(
                                db, persisted_lead, LeadStatus.FAILED, actor="workflow_engine", execution_id=exec_id,
                                note=f"Failed at stage {current_stage}: {exc}"
                            )
                        except Exception:
                            persisted_lead.status = LeadStatus.FAILED.value

                failed_entry = FailedExecution(
                    workflow_run_id=persisted_run.id,
                    lead_id=persisted_run.lead_id,
                    error_type=err_type,
                    failed_stage=current_stage,
                    retry_count=wf_retries,
                    error_message=str(exc),
                    payload=normalized.raw_payload,
                    resolution_status="open",
                )
                db.add(failed_entry)

                CRMService.record_audit(
                    db=db,
                    execution_id=exec_id,
                    lead_id=persisted_run.lead_id,
                    event_type="workflow_failed",
                    actor="workflow_engine",
                    masked_input=normalized.raw_payload,
                    model_version=wf_model_ver,
                    prompt_version=wf_prompt_ver,
                    details={"failed_stage": current_stage, "error_type": err_type, "error": str(exc)},
                )
                db.commit()
                db.refresh(persisted_run)
                wf_run_out = WorkflowRunOut.model_validate(persisted_run, from_attributes=True)
            except Exception as db_exc:
                logger.error("Failed to persist failure record for %s: %s", exec_id, db_exc)
                db.rollback()
                wf_run_out = None

            return IngestionResponse(
                execution_id=exec_id,
                workflow_run_id=run_id,
                lead_id=lead_id_val,
                status="failed",
                error_details=str(exc),
                workflow_run=wf_run_out,
            )
