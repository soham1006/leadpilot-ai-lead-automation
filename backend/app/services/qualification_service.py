"""QualificationService: coordinates AI extraction, validation, and clarifying-question tracking."""

from app.schemas.ingestion import NormalizedLeadInput
from app.schemas.qualification import QualificationExtraction, ValidationResult
from app.services.guardrail_service import GuardrailAssessment, GuardrailService
from app.services.llm_service import LLMService


class QualificationService:
    """Extracts structured lead qualification data and tracks missing-info questions."""

    def __init__(self, llm_service: LLMService | None = None) -> None:
        self.llm_service = llm_service or LLMService()

    def qualify(
        self,
        lead_input: NormalizedLeadInput,
        prompt_version: str | None = None,
        previously_asked: list[str] | None = None,
        model_override: str | None = None,
    ) -> tuple[QualificationExtraction, ValidationResult, GuardrailAssessment]:
        guardrail = GuardrailService.inspect_inbound(lead_input.message)
        extraction, validation = self.llm_service.extract_qualification(
            lead_input=lead_input,
            prompt_version=prompt_version,
            previously_asked=previously_asked or [],
            guardrail=guardrail,
            model_override=model_override,
        )
        return extraction, validation, guardrail
