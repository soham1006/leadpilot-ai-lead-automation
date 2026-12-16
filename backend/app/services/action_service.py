"""ActionService: executes safe outbound follow-ups, booking invites, rate limits, and human handovers."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.state_machine import LeadStatus
from app.models.lead import FollowUpMessage, HumanReviewTask, Lead, utc_now
from app.schemas.qualification import QualificationExtraction
from app.schemas.scoring import RoutingDecision, ScoringResult
from app.services.crm_service import CRMService
from app.services.guardrail_service import GuardrailService


class DeliveryFailedError(RuntimeError):
    """Raised when simulated/external message delivery exhausts retries."""


class ActionService:
    """Executes conditional routing actions with idempotency, rate limits, opt-out guard, and retries."""

    @staticmethod
    def execute(
        db: Session,
        lead: Lead,
        workflow_run_id: str,
        execution_id: str,
        extraction: QualificationExtraction,
        scoring: ScoringResult,
        routing: RoutingDecision,
        max_followups: int | None = None,
        simulate_delivery_failure: bool = False,
    ) -> list[dict]:
        settings = get_settings()
        limit = max_followups if max_followups is not None else settings.max_followups_per_lead
        actions_taken: list[dict] = []

        # Guard 1: Opt-out protection
        if routing.action_type == "opt_out_block" or lead.opted_out or lead.status == LeadStatus.OPTED_OUT.value:
            lead.opted_out = True
            CRMService.transition_status(
                db, lead, LeadStatus.OPTED_OUT, actor="action_service", execution_id=execution_id,
                note="Opt-out honored; automated outbound blocked."
            )
            actions_taken.append({
                "type": "opt_out_enforced",
                "status": "blocked",
                "detail": "Automated messaging disabled for opted-out lead.",
            })
            return actions_taken

        # Guard 2: Human Review escalation
        if routing.requires_human_review:
            review = HumanReviewTask(
                lead_id=lead.id,
                workflow_run_id=workflow_run_id,
                reason=routing.rationale,
                escalation_category=scoring.escalation_category or "manual",
                status="pending",
                assigned_to="Senior Sales Reviewer",
                decision_history=[
                    {
                        "timestamp": utc_now().isoformat(),
                        "actor": "workflow_engine",
                        "action": "escalated",
                        "notes": routing.rationale,
                    }
                ],
            )
            db.add(review)
            lead.assigned_owner = "Human Review Queue"
            CRMService.transition_status(
                db, lead, LeadStatus.HANDED_OVER, actor="routing_service", execution_id=execution_id,
                note=routing.rationale,
            )
            actions_taken.append({
                "type": "human_handover_created",
                "status": "pending_review",
                "escalation_category": review.escalation_category,
                "detail": routing.rationale,
            })
            return actions_taken

        # Guard 3: Outbound Follow-up Execution (with idempotency & rate limits)
        if routing.send_automated_message:
            msg_idem_key = f"msg_{workflow_run_id}_{lead.id}_{routing.action_type}"
            existing_msg = db.execute(
                select(FollowUpMessage).where(FollowUpMessage.idempotency_key == msg_idem_key)
            ).scalar_one_or_none()
            if existing_msg:
                actions_taken.append({
                    "type": routing.action_type,
                    "status": "idempotent_skipped",
                    "message_id": existing_msg.id,
                })
                return actions_taken

            if (lead.followup_count or 0) >= limit:
                blocked_msg = FollowUpMessage(
                    lead_id=lead.id,
                    workflow_run_id=workflow_run_id,
                    idempotency_key=msg_idem_key,
                    message_type=routing.action_type,
                    channel=routing.channel,
                    content="[Blocked by follow-up rate limit]",
                    delivery_status="blocked_rate_limit",
                    is_simulated=True,
                )
                db.add(blocked_msg)
                actions_taken.append({
                    "type": routing.action_type,
                    "status": "blocked_rate_limit",
                    "detail": f"Lead reached max follow-up limit ({limit}).",
                })
                return actions_taken

            content, booking_options = ActionService._compose_constrained_message(
                lead=lead,
                extraction=extraction,
                action_type=routing.action_type,
            )

            # Outbound safety verification
            is_safe, violations = GuardrailService.validate_outbound_message(content)
            if not is_safe:
                raise DeliveryFailedError(
                    f"Outbound message blocked by safety guardrail: {', '.join(violations)}"
                )

            # Simulate bounded retry on delivery
            attempts = 0
            max_delivery_attempts = 2
            while attempts < max_delivery_attempts:
                attempts += 1
                if simulate_delivery_failure:
                    if attempts >= max_delivery_attempts:
                        failed_msg = FollowUpMessage(
                            lead_id=lead.id,
                            workflow_run_id=workflow_run_id,
                            idempotency_key=msg_idem_key,
                            message_type=routing.action_type,
                            channel=routing.channel,
                            content=content,
                            booking_options=booking_options,
                            delivery_status="failed",
                            retry_attempts=attempts,
                            is_simulated=True,
                            error_message="Simulated outbound channel timeout (SMTP/IG Webhook 503).",
                        )
                        db.add(failed_msg)
                        raise DeliveryFailedError(
                            "Simulated outbound delivery failed after retries (503 Service Unavailable)."
                        )
                    continue
                break

            now = utc_now()
            msg = FollowUpMessage(
                lead_id=lead.id,
                workflow_run_id=workflow_run_id,
                idempotency_key=msg_idem_key,
                message_type=routing.action_type,
                channel=routing.channel,
                content=content,
                booking_options=booking_options,
                delivery_status="simulated_sent",
                retry_attempts=attempts - 1,
                is_simulated=True,
                delivered_at=now,
            )
            db.add(msg)
            lead.followup_count = (lead.followup_count or 0) + 1
            lead.last_contacted_at = now

            if routing.action_type == "consultation_invite":
                lead.assigned_owner = "Solutions Architect (Pending Booking)"
            elif routing.action_type == "cold_nurture":
                lead.assigned_owner = "Nurture Pool"

            CRMService.transition_status(
                db, lead, routing.target_status, actor="action_service", execution_id=execution_id,
                note=routing.rationale,
            )
            actions_taken.append({
                "type": routing.action_type,
                "status": "simulated_sent",
                "channel": routing.channel,
                "is_simulated": True,
                "content": content,
                "booking_options": booking_options,
            })
            return actions_taken

        # Parked Cold lead without outbound message
        CRMService.transition_status(
            db, lead, routing.target_status, actor="action_service", execution_id=execution_id,
            note=routing.rationale,
        )
        actions_taken.append({
            "type": routing.action_type,
            "status": "parked_no_message",
            "detail": routing.rationale,
        })
        return actions_taken

    @staticmethod
    def _compose_constrained_message(
        lead: Lead,
        extraction: QualificationExtraction,
        action_type: str,
    ) -> tuple[str, dict | None]:
        """Approved, constrained template composition that never invents prices or slot availability."""
        first_name = (lead.name or lead.username or "there").split()[0]
        service_label = extraction.service_requirement or "software and automation needs"

        if action_type == "consultation_invite":
            booking_options = {
                "platforms": ["Microsoft Teams", "Google Meet"],
                "booking_mode": "simulated_consultation_scheduler",
                "availability_note": "No live calendar slots assumed; lead asked to share preferred window.",
            }
            content = (
                f"Hi {first_name}, thank you for reaching out to Prewise Digital regarding your "
                f"{service_label}. Based on your goals and timeline, we would love to schedule a "
                f"30-minute discovery consultation via Microsoft Teams or Google Meet. "
                f"Please reply with your preferred platform and two time windows that work best for you."
            )
            return content, booking_options

        if action_type == "warm_followup":
            question = (
                extraction.clarifying_questions[0]
                if extraction.clarifying_questions
                else "Could you share any key goals or target timeline you have in mind?"
            )
            content = (
                f"Hi {first_name}, thanks for connecting with Prewise Digital about {service_label}. "
                f"To help us prepare relevant examples for your team, {question[0].lower() + question[1:]}"
            )
            return content, None

        # cold_nurture (low-touch, non-pushy)
        content = (
            f"Hi {first_name}, thank you for reaching out to Prewise Digital. "
            f"We have noted your enquiry and will keep your details on file—feel free to reach back "
            f"out whenever you are ready to explore a project."
        )
        return content, None
