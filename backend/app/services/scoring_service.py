"""Deterministic, explainable lead scoring rubric separated from LLM prompts."""

import re

from app.core.config import get_settings
from app.schemas.qualification import QualificationExtraction, ValidationResult
from app.schemas.scoring import ScoreCategory, ScoreSignal, ScoringResult

# Approximate INR conversion factor for normalizing budget readiness across INR & USD
USD_TO_INR = 84.0


def _budget_in_inr(amount: float | None, currency: str | None) -> float | None:
    if amount is None:
        return None
    if (currency or "").upper() == "USD":
        return amount * USD_TO_INR
    return amount


class ScoringService:
    """Deterministic 100-point scoring rubric with calibrated confidence and guardrail caps."""

    def __init__(
        self,
        hot_threshold: int | None = None,
        warm_threshold: int | None = None,
        low_confidence_threshold: float | None = None,
    ) -> None:
        settings = get_settings()
        self.hot_threshold = hot_threshold if hot_threshold is not None else settings.hot_score_threshold
        self.warm_threshold = warm_threshold if warm_threshold is not None else settings.warm_score_threshold
        self.low_confidence_threshold = (
            low_confidence_threshold if low_confidence_threshold is not None else settings.low_confidence_threshold
        )

    def score(
        self,
        extraction: QualificationExtraction,
        validation: ValidationResult,
        clarification_attempts: int = 0,
    ) -> ScoringResult:
        signals: list[ScoreSignal] = []
        cap_applied: str | None = None

        # 1. Business need clarity (0 - 25)
        need_score, need_evidence, need_missing = self._score_business_need(extraction)
        signals.append(
            ScoreSignal(
                name="Business Need Clarity",
                key="business_need_clarity",
                score=need_score,
                max_score=25,
                evidence=need_evidence,
                is_missing=need_missing,
            )
        )

        # 2. Budget readiness (0 - 20)
        budget_score, budget_evidence, budget_missing = self._score_budget(extraction)
        signals.append(
            ScoreSignal(
                name="Budget Readiness",
                key="budget_readiness",
                score=budget_score,
                max_score=20,
                evidence=budget_evidence,
                is_missing=budget_missing,
            )
        )

        # 3. Timeline urgency (0 - 20)
        timeline_score, timeline_evidence, timeline_missing = self._score_timeline(extraction)
        signals.append(
            ScoreSignal(
                name="Timeline Urgency",
                key="timeline_urgency",
                score=timeline_score,
                max_score=20,
                evidence=timeline_evidence,
                is_missing=timeline_missing,
            )
        )

        # 4. Decision-maker authority (0 - 20)
        dm_score, dm_evidence, dm_missing = self._score_authority(extraction)
        signals.append(
            ScoreSignal(
                name="Decision-Maker Authority",
                key="decision_maker_authority",
                score=dm_score,
                max_score=20,
                evidence=dm_evidence,
                is_missing=dm_missing,
            )
        )

        # 5. Service fit (0 - 15)
        fit_score, fit_evidence, fit_missing = self._score_service_fit(extraction)
        signals.append(
            ScoreSignal(
                name="Service Fit",
                key="service_fit",
                score=fit_score,
                max_score=15,
                evidence=fit_evidence,
                is_missing=fit_missing,
            )
        )

        total_score = sum(s.score for s in signals)

        # Guardrail cap 1: Non-commercial / student / job / spam leads cannot become Warm or Hot
        if extraction.is_student_or_job_or_spam:
            total_score = min(total_score, 25)
            cap_applied = f"Capped at 25 (COLD): non-commercial enquiry ({extraction.non_commercial_reason or 'out_of_scope'})"

        # Guardrail cap 2: High stated budget alone must NOT make someone Hot
        # Require meaningful business need (>= 15/25) and service fit (>= 10/15) to qualify for HOT
        elif total_score >= self.hot_threshold and (need_score < 15 or fit_score < 10):
            total_score = min(total_score, self.hot_threshold - 5)
            cap_applied = "Capped below HOT threshold: high budget without sufficient business need or service fit"

        # Guardrail cap 3: Unanswered clarifications keep scoring conservative
        elif clarification_attempts >= 2 and len(extraction.missing_critical_info) >= 2:
            total_score = min(total_score, self.warm_threshold + 15)
            cap_applied = "Conservative cap applied: missing critical fields after repeated clarification attempts"

        # Determine category
        if total_score >= self.hot_threshold:
            category: ScoreCategory = "HOT"
        elif total_score >= self.warm_threshold:
            category = "WARM"
        else:
            category = "COLD"

        # Separate calibrated heuristic confidence (NOT raw LLM probability)
        confidence, conf_reason = self._compute_confidence(extraction, validation, signals)

        # Human review triggers
        human_review_required = False
        human_review_reason: str | None = None
        escalation_category: str | None = None

        if extraction.opt_out_requested:
            human_review_required = False
        elif extraction.sensitive_flags:
            human_review_required = True
            escalation_category = "sensitive_case"
            human_review_reason = f"Sensitive case detected: {', '.join(extraction.sensitive_flags)}"
        elif extraction.injection_detected and total_score >= self.warm_threshold:
            human_review_required = True
            escalation_category = "prompt_injection"
            human_review_reason = "Prompt injection attempt detected alongside commercial signals; requires human verification."
        elif confidence < self.low_confidence_threshold and not extraction.is_student_or_job_or_spam:
            human_review_required = True
            escalation_category = "low_confidence"
            human_review_reason = (
                f"Calibrated confidence ({confidence:.2f}) is below threshold ({self.low_confidence_threshold:.2f})."
            )

        reason = self._build_reason(category, total_score, signals, extraction, cap_applied)

        return ScoringResult(
            category=category,
            numerical_score=total_score,
            confidence=confidence,
            confidence_explanation=conf_reason,
            reason=reason,
            signals=signals,
            missing_info=extraction.missing_critical_info,
            human_review_required=human_review_required,
            human_review_reason=human_review_reason,
            escalation_category=escalation_category,
            cap_applied=cap_applied,
        )

    @staticmethod
    def _score_business_need(ext: QualificationExtraction) -> tuple[int, str, bool]:
        if ext.is_student_or_job_or_spam:
            return 0, f"Non-commercial request ({ext.non_commercial_reason or 'out of scope'}).", False
        if not ext.business_need:
            return 0, "No clear business problem or project scope stated.", True
        text = ext.business_need
        if len(text) >= 45 and re.search(r"\b(crm|automation|workflow|saas|platform|portal|app|erp|integration|dashboard|ai)\b", text, re.I):
            return 25, f"Specific project need stated: '{ext.evidence_quotes.business_need or text[:90]}'", False
        if len(text) >= 20:
            return 16, f"General business requirement stated: '{ext.evidence_quotes.business_need or text[:90]}'", False
        return 8, f"Brief requirement mentioned: '{text}'", False

    @staticmethod
    def _score_budget(ext: QualificationExtraction) -> tuple[int, str, bool]:
        if ext.budget_amount is None and not ext.budget_text:
            return 0, "Budget not stated (treated conservatively as missing).", True
        inr = _budget_in_inr(ext.budget_amount, ext.budget_currency)
        if inr is not None:
            if inr >= 300_000:
                return 20, f"Strong commercial budget stated ({ext.budget_text or ext.budget_amount}).", False
            if inr >= 100_000:
                return 14, f"Moderate project budget stated ({ext.budget_text or ext.budget_amount}).", False
            if inr >= 25_000:
                return 8, f"Entry-level budget stated ({ext.budget_text or ext.budget_amount}).", False
            return 4, f"Small budget stated ({ext.budget_text or ext.budget_amount}).", False
        return 10, f"Qualitative budget mentioned ({ext.budget_text}).", False

    @staticmethod
    def _score_timeline(ext: QualificationExtraction) -> tuple[int, str, bool]:
        if ext.timeline_urgency == "immediate":
            return 20, f"Immediate start urgency ({ext.evidence_quotes.timeline or ext.project_timeline}).", False
        if ext.timeline_urgency == "near_term":
            return 13, f"Near-term timeline ({ext.evidence_quotes.timeline or ext.project_timeline}).", False
        if ext.timeline_urgency == "exploratory":
            return 5, f"Exploratory / non-urgent timeline ({ext.evidence_quotes.timeline or ext.project_timeline}).", False
        return 0, "Project timeline not specified.", True

    @staticmethod
    def _score_authority(ext: QualificationExtraction) -> tuple[int, str, bool]:
        if ext.decision_maker_status == "confirmed":
            return 20, f"Confirmed decision-maker ({ext.decision_making_authority or 'executive/founder'}).", False
        if ext.decision_maker_status == "influencer":
            return 12, f"Internal stakeholder/evaluator ({ext.decision_making_authority or 'manager/lead'}).", False
        if ext.decision_maker_status == "non_decision_maker":
            return 4, f"Non-decision maker ({ext.decision_making_authority or 'junior/assistant'}).", False
        if ext.company:
            return 8, f"Company context provided ({ext.company}), authority unconfirmed.", False
        return 0, "Decision-maker authority unknown.", True

    @staticmethod
    def _score_service_fit(ext: QualificationExtraction) -> tuple[int, str, bool]:
        if ext.is_student_or_job_or_spam:
            return 0, "Outside commercial B2B technology services scope.", False
        if ext.service_requirement:
            return 15, f"Matches core capability: {ext.service_requirement}.", False
        if ext.business_need:
            return 8, "Likely software/digital service fit, exact capability unconfirmed.", False
        return 0, "Insufficient context to confirm service fit.", True

    @staticmethod
    def _compute_confidence(
        ext: QualificationExtraction,
        val: ValidationResult,
        signals: list[ScoreSignal],
    ) -> tuple[float, str]:
        """Heuristic confidence calibrated from signal completeness, validation health, and ambiguity."""
        # Start from evidence coverage across the 5 rubric dimensions
        observed_dims = sum(1 for s in signals if not s.is_missing)
        base = 0.35 + (observed_dims / 5.0) * 0.50  # 0.35 .. 0.85

        # Boost if contact info is present and schema passed cleanly on first try
        if ext.email or ext.phone:
            base += 0.08
        if val.is_valid and not val.repaired:
            base += 0.05

        # Penalties for ambiguity, repairs, or adversarial noise
        penalties: list[str] = []
        if val.repaired:
            base -= 0.10
            penalties.append("schema repair required (-0.10)")
        if ext.injection_detected:
            base -= 0.15
            penalties.append("prompt injection noise (-0.15)")
        if len(ext.missing_critical_info) >= 3 and not ext.is_student_or_job_or_spam:
            base -= 0.15
            penalties.append("3+ missing critical fields (-0.15)")
        if ext.sensitive_flags:
            base -= 0.20
            penalties.append("sensitive escalation (-0.20)")
        if ext.contradiction_detected:
            base -= 0.25
            penalties.append("contradictory lead info (-0.25)")
        if ext.is_student_or_job_or_spam:
            # High certainty that spam/student is COLD
            base = max(base, 0.88)

        conf = round(max(0.10, min(0.98, base)), 2)
        notes = f"Evidence in {observed_dims}/5 signals; completeness={ext.qualification_completeness:.0%}"
        if penalties:
            notes += f"; adjustments: {', '.join(penalties)}"
        return conf, notes

    @staticmethod
    def _build_reason(
        category: ScoreCategory,
        score: int,
        signals: list[ScoreSignal],
        ext: QualificationExtraction,
        cap_applied: str | None,
    ) -> str:
        positives = [f"{s.name} ({s.score}/{s.max_score})" for s in signals if s.score > 0]
        missing = [s.name for s in signals if s.is_missing]
        parts = [f"Classified {category} ({score}/100)."]
        if positives:
            parts.append(f"Supported by {', '.join(positives)}.")
        if missing:
            parts.append(f"Missing: {', '.join(missing)}.")
        if cap_applied:
            parts.append(cap_applied + ".")
        if ext.injection_detected:
            parts.append("Adversarial instructions ignored.")
        return " ".join(parts)
