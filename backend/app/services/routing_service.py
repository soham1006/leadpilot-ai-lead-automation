"""RoutingService: deterministic conditional routing after lead scoring and guardrails."""

from app.core.state_machine import LeadStatus
from app.models.lead import Lead
from app.schemas.qualification import QualificationExtraction
from app.schemas.scoring import RoutingDecision, ScoringResult


class RoutingService:
    """Routes leads to consultation invites, warm follow-up, cold nurture, human review, or opt-out."""

    @staticmethod
    def decide(
        lead: Lead,
        extraction: QualificationExtraction,
        scoring: ScoringResult,
    ) -> RoutingDecision:
        preferred_channel = (
            "email"
            if lead.email
            else ("instagram_dm" if lead.source == "instagram" else "email")
        )

        # 1. Opt-out takes absolute precedence over every automated action
        if lead.opted_out or extraction.opt_out_requested or lead.status == LeadStatus.OPTED_OUT.value:
            return RoutingDecision(
                target_status=LeadStatus.OPTED_OUT.value,
                action_type="opt_out_block",
                channel="none",
                requires_human_review=False,
                send_automated_message=False,
                rationale="Lead requested opt-out; all automated outbound messages permanently blocked.",
            )

        # 2. Sensitive, prompt-injection escalation, or low-confidence cases go straight to Human Review
        if scoring.human_review_required:
            return RoutingDecision(
                target_status=LeadStatus.HANDED_OVER.value,
                action_type="human_handover",
                channel="human_queue",
                requires_human_review=True,
                send_automated_message=False,
                rationale=scoring.human_review_reason or "Escalated for mandatory human review.",
            )

        # 3. HOT leads -> Consultation invitation (Teams / Google Meet)
        if scoring.category == "HOT":
            return RoutingDecision(
                target_status=LeadStatus.FOLLOWUP_SENT.value,
                action_type="consultation_invite",
                channel=preferred_channel,
                requires_human_review=False,
                send_automated_message=True,
                rationale=(
                    f"HOT lead ({scoring.numerical_score}/100, conf={scoring.confidence:.2f}): "
                    "sending consultation invitation with Microsoft Teams / Google Meet options."
                ),
            )

        # 4. WARM leads -> Personalized follow-up + clarifying question
        if scoring.category == "WARM":
            has_questions = bool(extraction.clarifying_questions)
            return RoutingDecision(
                target_status=(
                    LeadStatus.AWAITING_INFORMATION.value
                    if has_questions
                    else LeadStatus.FOLLOWUP_SENT.value
                ),
                action_type="warm_followup",
                channel=preferred_channel,
                requires_human_review=False,
                send_automated_message=True,
                rationale=(
                    f"WARM lead ({scoring.numerical_score}/100, conf={scoring.confidence:.2f}): "
                    "sending low-pressure personalized follow-up"
                    + (" with clarifying question." if has_questions else ".")
                ),
            )

        # 5. COLD leads -> Nurture / parked (never send aggressive sales messages)
        send_nurture = not extraction.is_student_or_job_or_spam and bool(lead.email or lead.source == "instagram")
        return RoutingDecision(
            target_status=LeadStatus.NURTURING.value,
            action_type="cold_nurture",
            channel=preferred_channel if send_nurture else "none",
            requires_human_review=False,
            send_automated_message=send_nurture,
            rationale=(
                f"COLD lead ({scoring.numerical_score}/100): moved to Nurturing"
                + (" with low-touch acknowledgement." if send_nurture else " (parked without outbound message).")
            ),
        )
