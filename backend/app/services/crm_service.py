"""CRMService: persistent lead records, state transitions, and masked audit logging."""

from sqlalchemy.orm import Session

from app.core.logging import mask_pii_in_dict
from app.core.state_machine import LeadStatus, validate_transition
from app.database.session import run_with_db_retry
from app.models.lead import AuditLog, Lead, utc_now
from app.schemas.ingestion import NormalizedLeadInput
from app.schemas.qualification import QualificationExtraction, ValidationResult
from app.schemas.scoring import RoutingDecision, ScoringResult
from app.services.dedup_service import DeduplicationService


class CRMService:
    """Manages persistent CRM Lead records, validated status transitions, and audit logs."""

    @staticmethod
    def transition_status(
        db: Session,
        lead: Lead,
        target_status: LeadStatus | str,
        actor: str = "workflow_engine",
        execution_id: str | None = None,
        note: str | None = None,
    ) -> LeadStatus:
        previous = lead.status
        validated = validate_transition(previous, target_status)
        if previous != validated.value:
            lead.status = validated.value
            lead.updated_at = utc_now()
            CRMService.record_audit(
                db=db,
                execution_id=execution_id,
                lead_id=lead.id,
                event_type="status_transition",
                actor=actor,
                model_version=lead.model_version,
                prompt_version=lead.prompt_version,
                details={
                    "from_status": previous,
                    "to_status": validated.value,
                    "note": note,
                },
            )
        return validated

    @staticmethod
    def upsert_lead(
        db: Session,
        existing_lead: Lead | None,
        lead_input: NormalizedLeadInput,
        extraction: QualificationExtraction,
        validation: ValidationResult,
        execution_id: str,
    ) -> tuple[Lead, bool]:
        """Create a new Lead or merge new qualification data into an existing deduplicated Lead."""

        def _op() -> tuple[Lead, bool]:
            if existing_lead is None:
                lead = Lead(
                    source=lead_input.source,
                    source_event_type=lead_input.event_type,
                    source_external_id=lead_input.external_id,
                    username=lead_input.username,
                    name=extraction.full_name or lead_input.full_name,
                    email=extraction.email or lead_input.email,
                    phone=extraction.phone or lead_input.phone,
                    company=extraction.company or lead_input.company,
                    location=extraction.location or lead_input.location,
                    raw_input=lead_input.raw_payload,
                    latest_message=lead_input.message,
                    extracted_fields=extraction.model_dump(mode="json"),
                    qualification_completeness=extraction.qualification_completeness,
                    missing_fields=extraction.missing_critical_info,
                    questions_asked=list(extraction.clarifying_questions),
                    answers_received=[],
                    clarification_attempts=1 if extraction.clarifying_questions else 0,
                    status=LeadStatus.NEW.value,
                    opted_out=extraction.opt_out_requested,
                    prompt_version=validation.prompt_version,
                    model_version=validation.model_version,
                )
                db.add(lead)
                db.flush()
                DeduplicationService.register_identity(
                    db,
                    lead,
                    lead_input,
                    extracted_email=extraction.email,
                    extracted_phone=extraction.phone,
                )
                CRMService.transition_status(
                    db, lead, LeadStatus.QUALIFYING, actor="workflow_engine", execution_id=execution_id
                )
                return lead, True

            # Merge into existing deduplicated lead
            lead = existing_lead
            lead.name = lead.name or extraction.full_name or lead_input.full_name
            lead.email = lead.email or extraction.email or lead_input.email
            lead.phone = lead.phone or extraction.phone or lead_input.phone
            lead.company = lead.company or extraction.company or lead_input.company
            lead.location = lead.location or extraction.location or lead_input.location
            lead.username = lead.username or lead_input.username
            lead.latest_message = lead_input.message
            lead.raw_input = lead_input.raw_payload
            lead.prompt_version = validation.prompt_version
            lead.model_version = validation.model_version
            lead.updated_at = utc_now()

            if extraction.opt_out_requested:
                lead.opted_out = True

            # Merge extracted fields preserving prior non-null facts
            merged_ext = dict(lead.extracted_fields or {})
            for k, v in extraction.model_dump(mode="json").items():
                if v is not None and v != [] and v != "":
                    merged_ext[k] = v
            lead.extracted_fields = merged_ext
            lead.qualification_completeness = max(
                lead.qualification_completeness or 0.0,
                extraction.qualification_completeness,
            )
            lead.missing_fields = extraction.missing_critical_info

            # Track non-duplicate clarifying questions
            existing_q = list(lead.questions_asked or [])
            existing_lower = {q.strip().lower() for q in existing_q}
            new_q = [q for q in extraction.clarifying_questions if q.strip().lower() not in existing_lower]
            if new_q:
                lead.questions_asked = [*existing_q, *new_q]
                lead.clarification_attempts = (lead.clarification_attempts or 0) + 1

            DeduplicationService.register_identity(
                db,
                lead,
                lead_input,
                extracted_email=extraction.email,
                extracted_phone=extraction.phone,
            )
            if lead.status != LeadStatus.OPTED_OUT.value:
                CRMService.transition_status(
                    db, lead, LeadStatus.QUALIFYING, actor="workflow_engine", execution_id=execution_id
                )
            return lead, False

        return run_with_db_retry(_op)

    @staticmethod
    def apply_scoring(
        db: Session,
        lead: Lead,
        scoring: ScoringResult,
        execution_id: str,
    ) -> None:
        lead.score_category = scoring.category
        lead.numerical_score = scoring.numerical_score
        lead.score_reason = scoring.reason
        lead.confidence = scoring.confidence
        lead.score_signals = [s.model_dump(mode="json") for s in scoring.signals]
        lead.human_review_required = scoring.human_review_required
        lead.human_review_reason = scoring.human_review_reason
        if not lead.opted_out and lead.status != LeadStatus.OPTED_OUT.value:
            CRMService.transition_status(
                db, lead, LeadStatus.SCORED, actor="scoring_service", execution_id=execution_id
            )

    @staticmethod
    def record_audit(
        db: Session,
        execution_id: str | None,
        lead_id: str | None,
        event_type: str,
        actor: str = "system",
        masked_input: dict | None = None,
        model_output: dict | None = None,
        validation_result: dict | None = None,
        score_and_reason: dict | None = None,
        routing_decision: dict | None = None,
        action_taken: dict | None = None,
        model_version: str = "deterministic-fallback",
        prompt_version: str = "v2",
        details: dict | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            execution_id=execution_id,
            lead_id=lead_id,
            event_type=event_type,
            actor=actor,
            masked_input=mask_pii_in_dict(masked_input) if masked_input else None,
            model_output=mask_pii_in_dict(model_output) if model_output else None,
            validation_result=validation_result,
            score_and_reason=score_and_reason,
            routing_decision=routing_decision,
            action_taken=mask_pii_in_dict(action_taken) if action_taken else None,
            model_version=model_version,
            prompt_version=prompt_version,
            details=mask_pii_in_dict(details or {}),
        )
        db.add(entry)
        return entry
