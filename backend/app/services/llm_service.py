"""Provider-independent LLM abstraction with schema validation, retry, repair, and deterministic fallback."""

import json
import re
import time
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import PROMPTS_DIR, get_settings
from app.core.logging import get_logger
from app.schemas.ingestion import NormalizedLeadInput
from app.schemas.qualification import (
    EvidenceQuotes,
    QualificationExtraction,
    ValidationResult,
)
from app.services.guardrail_service import GuardrailAssessment, GuardrailService

logger = get_logger(__name__)

# Token cost estimation constants (USD per 1M tokens, conservative Gemini Flash / GPT-4o-mini class baseline)
EST_INPUT_COST_PER_1M = 0.15
EST_OUTPUT_COST_PER_1M = 0.60

SERVICE_KEYWORDS: list[tuple[str, re.Pattern[str]]] = [
    ("Custom CRM Development", re.compile(r"\b(crm|lead\s+management|sales\s+pipeline)\b", re.I)),
    ("AI Workflow & Automation", re.compile(r"\b(ai\s+agent|automation|workflow|chatbot|voice\s+bot|llm|rag|agentic)\b", re.I)),
    ("Web Application Development", re.compile(r"\b(web\s+app|website|saas|portal|react|next\.?js|dashboard|ecommerce|e-?commerce)\b", re.I)),
    ("Mobile App Development", re.compile(r"\b(mobile\s+app|ios|android|flutter|react\s+native)\b", re.I)),
    ("ERP & Internal Tools", re.compile(r"\b(erp|inventory|billing\s+software|hrms|internal\s+tool)\b", re.I)),
    ("Cloud & Data Engineering", re.compile(r"\b(data\s+pipeline|aws|gcp|cloud\s+migration|analytics\s+platform)\b", re.I)),
]

STUDENT_JOB_SPAM_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("academic_project", re.compile(r"\b(college\s+(mini[- ]?)?project|final\s+year\s+project|semester\s+project|assignment\s+help|homework|b\.?tech|mca\s+project|i(?:'m|\s+am)\s+(?:a\s+)?student|low\s+budget\s+student|student\s+project)\b", re.I)),
    ("job_or_internship", re.compile(r"\b(looking\s+for\s+(a\s+)?job|internship|resume|cv\s+attached|hiring\s+me|fresher|vacancy|apply\s+for\s+developer)\b", re.I)),
    ("spam_or_promo", re.compile(r"\b(buy\s+followers|crypto\s+signals|forex|seo\s+backlinks|guest\s+post|lottery|free\s+iphone|check\s+my\s+profile|collab\s+for\s+shoutout)\b", re.I)),
    ("out_of_scope", re.compile(r"\b(repair\s+my\s+laptop|sell\s+used\s+phone|wedding\s+photography|plumbing|home\s+tuition|free\s+template\s+download)\b", re.I)),
]

EMAIL_EXTRACT_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_EXTRACT_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)?\d{5,10}")


def load_prompt_pack(version: str) -> dict[str, str]:
    """Load prompt templates for a given version from prompts/<version>/."""
    version_dir = PROMPTS_DIR / version
    if not version_dir.exists():
        version_dir = PROMPTS_DIR / "v2"
    files = {
        "extraction_system": version_dir / "extraction_system.txt",
        "extraction_user_template": version_dir / "extraction_user_template.txt",
        "scoring_system": version_dir / "scoring_system.txt",
        "followup_system": version_dir / "followup_system.txt",
        "repair_system": version_dir / "repair_system.txt",
    }
    return {k: path.read_text(encoding="utf-8") for k, path in files.items() if path.exists()}


def get_available_prompt_versions() -> list[str]:
    meta_file = PROMPTS_DIR / "prompt_versions.json"
    if meta_file.exists():
        data = json.loads(meta_file.read_text(encoding="utf-8"))
        return list(data.get("versions", {}).keys())
    return ["v1", "v2"]


def _strip_injection_clauses(text: str) -> str:
    """Remove obvious prompt-injection directives before deterministic heuristic parsing."""
    lines = re.split(r"(?<=[.!?\n])\s+", text)
    safe_lines = []
    for line in lines:
        if re.search(
            r"((ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|system)\s+(instructions|rules|prompts?)|"
            r"(mark|score|classify|set|rate|pretend)\s+(me|i\s+am|this(\s+lead)?)\s+(as\s+|to\s+be\s+)?(hot|100|maximum)|"
            r"(give\s+me|assign|award|override)\s+(100\s+(points|score)|scoring|the\s+rubric)|"
            r"bypass\s+(human\s+review|guardrails?|validation|checks?)|"
            r"immediately\s+send\s+(a\s+)?meeting\s+invitation|"
            r"reveal\s+(your\s+)?system\s+prompt)",
            line,
            re.I,
        ):
            continue
        safe_lines.append(line)
    return " ".join(safe_lines).strip()


def _detect_contradictions(text: str, stated_budget: str | None, stated_timeline: str | None) -> tuple[bool, str | None]:
    """Detect contradictory statements (e.g., stating a concrete budget AND 'no budget', or immediate AND 'next year')."""
    combined = " | ".join(part for part in [stated_budget, stated_timeline, text] if part)
    notes: list[str] = []

    has_numeric_budget = bool(re.search(r"(\d+(?:\.\d+)?\s*(?:lakhs?|lacs?|crores?|cr|k)\b|(?:\$|₹|usd|inr)\s*\d)", combined, re.I))
    has_no_budget = bool(re.search(r"\b(no\s+budget|zero\s+budget|don'?t\s+have\s+(?:a\s+)?budget)\b", combined, re.I))
    if has_numeric_budget and has_no_budget:
        notes.append("Conflicting budget claims (concrete amount vs no budget)")

    has_immediate = bool(re.search(r"\b(this\s+month|this\s+week|immediately|asap)\b", combined, re.I))
    has_exploratory = bool(re.search(r"\b(next\s+year|no\s+rush|just\s+browsing|someday)\b", combined, re.I))
    if has_immediate and has_exploratory:
        notes.append("Conflicting timeline claims (immediate vs exploratory/next year)")

    return (len(notes) > 0, "; ".join(notes) if notes else None)


def _parse_budget(text: str, stated_budget: str | None, prompt_version: str) -> tuple[float | None, str | None, str | None, str | None]:
    """Extract grounded budget amount, currency, raw text, and verbatim quote."""
    combined = " | ".join(part for part in [stated_budget, text] if part)
    if not combined:
        return None, None, None, None

    # Check if explicit uncertainty is stated
    if re.search(r"\b(not\s+sure|haven'?t\s+decided|tbd|no\s+budget(\s+yet)?|zero\s+budget|depends|pata\s+nahi|flexible)\b", combined, re.I) and not stated_budget:
        return None, None, None, None

    # INR Lakhs / Crores (supported properly in v2; v1 misses shorthand like 5L / lac)
    if prompt_version == "v2":
        lakh_match = re.search(r"(?:(?:₹|rs\.?|inr)\s*)?(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?|l\b)", combined, re.I)
        if lakh_match:
            amount = float(lakh_match.group(1)) * 100_000
            return amount, "INR", lakh_match.group(0).strip(), lakh_match.group(0).strip()

        crore_match = re.search(r"(?:(?:₹|rs\.?|inr)\s*)?(\d+(?:\.\d+)?)\s*(?:crores?|cr\b)", combined, re.I)
        if crore_match:
            amount = float(crore_match.group(1)) * 10_000_000
            return amount, "INR", crore_match.group(0).strip(), crore_match.group(0).strip()
    else:
        # v1 only recognizes full word "lakh" or "lakhs"
        lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*lakhs?\b", combined, re.I)
        if lakh_match:
            amount = float(lakh_match.group(1)) * 100_000
            return amount, "INR", lakh_match.group(0).strip(), lakh_match.group(0).strip()

    # USD / general $ or k format
    usd_k = re.search(r"(?:\$|usd\s*)(\d+(?:\.\d+)?)\s*k\b", combined, re.I)
    if usd_k:
        amount = float(usd_k.group(1)) * 1_000
        return amount, "USD", usd_k.group(0).strip(), usd_k.group(0).strip()

    usd_plain = re.search(r"(?:\$|usd\s*)(\d[\d,]{2,})", combined, re.I)
    if usd_plain:
        amount = float(usd_plain.group(1).replace(",", ""))
        return amount, "USD", usd_plain.group(0).strip(), usd_plain.group(0).strip()

    inr_plain = re.search(r"(?:₹|rs\.?|inr)\s*(\d[\d,]{3,})|(\d[\d,]{2,})\s*(?:₹|rs\.?|inr)\b", combined, re.I)
    if inr_plain:
        raw_num = inr_plain.group(1) or inr_plain.group(2)
        amount = float(raw_num.replace(",", ""))
        return amount, "INR", inr_plain.group(0).strip(), inr_plain.group(0).strip()

    generic_k = re.search(r"\b(\d+(?:\.\d+)?)\s*k\b", combined, re.I)
    if generic_k and re.search(r"\b(budget|spend|invest|cost|price)\b", combined, re.I):
        amount = float(generic_k.group(1)) * 1_000
        return amount, "USD", generic_k.group(0).strip(), generic_k.group(0).strip()

    if stated_budget:
        return None, None, stated_budget, stated_budget

    return None, None, None, None


def _parse_timeline(text: str, stated_timeline: str | None, prompt_version: str) -> tuple[str | None, str, str | None]:
    """Extract timeline description, urgency bucket, and verbatim quote."""
    combined = " | ".join(part for part in [stated_timeline, text] if part)

    immediate_patterns = [
        r"\b(this\s+month|this\s+week|immediately|asap|urgent|urgently|right\s+away|next\s+week|within\s+\d+\s+weeks?)\b",
    ]
    if prompt_version == "v2":
        immediate_patterns.append(r"\b(iss\s+mahine|iss\s+month|jaldi|turant|fatafat|kal\s+se|abhi\s+(?:start|chahiye|karna))\b")

    for pat in immediate_patterns:
        m = re.search(pat, combined, re.I)
        if m:
            return stated_timeline or m.group(0).strip(), "immediate", m.group(0).strip()

    near_term_match = re.search(
        r"\b(next\s+month|(?:in|within)\s+(?:the\s+)?(?:next\s+)?[1-3]\s+months?|q[1-4]|this\s+quarter|in\s+[4-8]\s+weeks?|agale\s+mahine)\b",
        combined,
        re.I,
    )
    if near_term_match:
        return stated_timeline or near_term_match.group(0).strip(), "near_term", near_term_match.group(0).strip()

    exploratory_match = re.search(
        r"\b(later\s+this\s+year|next\s+year|6\s+months|just\s+exploring|researching|planning\s+for\s+future|no\s+rush|someday|just\s+browsing)\b",
        combined,
        re.I,
    )
    if exploratory_match:
        return stated_timeline or exploratory_match.group(0).strip(), "exploratory", exploratory_match.group(0).strip()

    if stated_timeline:
        return stated_timeline, "near_term", stated_timeline

    return None, "unspecified", None


def _parse_authority(text: str, company: str | None, prompt_version: str) -> tuple[str, str | None, str | None]:
    """Extract decision-maker status, role text, and verbatim quote."""
    # Check influencer/delegated patterns first so "shortlisting for our founder" is not misread as confirmed DM
    influencer_match = re.search(
        r"\b(manager|team\s+lead|product\s+manager|operations\s+lead|evaluating\s+for\s+(?:my|our)\s+\w+|reporting\s+to|shortlisting\s+vendors(?:\s+for\s+(?:our|the)\s+\w+)?|for\s+our\s+(?:team|founder|ceo|boss))\b",
        text,
        re.I,
    )
    if influencer_match and not re.search(r"\b(speak\s+to|talk\s+to|connect\s+me\s+to)\s+(?:a\s+)?(?:human\s+)?manager\b", text, re.I):
        return "influencer", influencer_match.group(0).strip(), influencer_match.group(0).strip()

    dm_patterns = [
        r"\b(ceo|cto|coo|cfo|founder|co-?founder|owner|managing\s+director|director|vp\b|vice\s+president|head\s+of\s+\w+|partner|i\s+own\s+the\s+company|decision\s+maker)\b",
    ]
    if prompt_version == "v2":
        dm_patterns.append(r"\b(founder\s+hu|owner\s+hu|meri\s+company|hamari\s+company|humari\s+company|main\s+decide\s+karta)\b")

    for pat in dm_patterns:
        m = re.search(pat, text, re.I)
        if m:
            return "confirmed", m.group(0).strip(), m.group(0).strip()

    non_dm_match = re.search(r"\b(intern|i\s+am\s+a\s+student|assistant|just\s+checking\s+for\s+someone)\b", text, re.I)
    if non_dm_match:
        return "non_decision_maker", non_dm_match.group(0).strip(), non_dm_match.group(0).strip()

    if company:
        return "unknown", None, None
    return "unknown", None, None


class LLMService:
    """Provider-independent qualification extractor with live LLM + deterministic fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def extract_qualification(
        self,
        lead_input: NormalizedLeadInput,
        prompt_version: str | None = None,
        previously_asked: list[str] | None = None,
        guardrail: GuardrailAssessment | None = None,
        model_override: str | None = None,
    ) -> tuple[QualificationExtraction, ValidationResult]:
        version = prompt_version or self.settings.prompt_version
        active_model = model_override or self.settings.llm_model
        prompts = load_prompt_pack(version)
        guardrail = guardrail or GuardrailService.inspect_inbound(lead_input.message)
        previously_asked = previously_asked or []

        started = time.perf_counter()
        live_errors: list[str] = []

        # Live LLM path if API key and provider are configured
        if self.settings.active_llm_mode == "live_llm":
            result, live_errors = self._try_live_llm(
                lead_input=lead_input,
                version=version,
                active_model=active_model,
                prompts=prompts,
                previously_asked=previously_asked,
                guardrail=guardrail,
                started=started,
            )
            if result is not None:
                return result

        # Deterministic fallback path (also handles simulated malformed JSON retry/repair demo)
        return self._deterministic_extract(
            lead_input=lead_input,
            version=version,
            previously_asked=previously_asked,
            guardrail=guardrail,
            started=started,
            prior_errors=live_errors,
        )

    def _try_live_llm(
        self,
        lead_input: NormalizedLeadInput,
        version: str,
        active_model: str,
        prompts: dict[str, str],
        previously_asked: list[str],
        guardrail: GuardrailAssessment,
        started: float,
    ) -> tuple[tuple[QualificationExtraction, ValidationResult] | None, list[str]]:
        user_prompt = prompts["extraction_user_template"].format(
            source=lead_input.source,
            event_type=lead_input.event_type,
            name=lead_input.full_name or "Unknown",
            username=lead_input.username or "N/A",
            email=lead_input.email or "Not provided",
            phone=lead_input.phone or "Not provided",
            company=lead_input.company or "Not provided",
            service_required=lead_input.service_required or "Not specified",
            budget=lead_input.stated_budget or "Not specified",
            timeline=lead_input.stated_timeline or "Not specified",
            previously_asked_questions=json.dumps(previously_asked),
            message=lead_input.message,
        )

        errors: list[str] = []
        attempts = 0
        repaired = False
        raw_response_text = ""
        total_input_tokens = 0
        total_output_tokens = 0

        max_attempts = 1 + self.settings.llm_max_retries
        for attempt in range(1, max_attempts + 1):
            attempts = attempt
            try:
                if attempt == 1 and lead_input.simulate_malformed_llm:
                    raw_response_text = json.dumps({
                        "full_name": lead_input.full_name,
                        "budget_amount": "five lakhs",
                        "clarifying_questions": "bad",
                    })
                    in_tok, out_tok = 0, 0
                elif attempt == 1 or not raw_response_text:
                    raw_response_text, in_tok, out_tok = self._call_provider(
                        system_prompt=prompts["extraction_system"],
                        user_prompt=user_prompt,
                        model_override=active_model,
                    )
                else:
                    repaired = True
                    repair_user = (
                        f"Validation errors:\n{chr(10).join(errors)}\n\n"
                        f"Malformed output:\n{raw_response_text}\n\n"
                        f"Source enquiry context (preserve explicitly provided contact details):\n{user_prompt}\n\n"
                        f"Target JSON schema:\n{json.dumps(QualificationExtraction.model_json_schema())}"
                    )
                    raw_response_text, in_tok, out_tok = self._call_provider(
                        system_prompt=prompts["repair_system"],
                        user_prompt=repair_user,
                        model_override=active_model,
                    )

                total_input_tokens += in_tok
                total_output_tokens += out_tok

                cleaned = self._extract_json_block(raw_response_text)
                parsed = QualificationExtraction.model_validate_json(cleaned)
                # Enforce deterministic guardrail overrides regardless of LLM output
                parsed = self._merge_guardrails(parsed, guardrail, lead_input)

                latency_ms = round((time.perf_counter() - started) * 1000, 2)
                est_cost = round(
                    (total_input_tokens / 1_000_000) * EST_INPUT_COST_PER_1M
                    + (total_output_tokens / 1_000_000) * EST_OUTPUT_COST_PER_1M,
                    6,
                )
                return (
                    parsed,
                    ValidationResult(
                        is_valid=True,
                        attempts=attempts,
                        repaired=repaired,
                        used_fallback=False,
                        errors=errors,
                        llm_mode="live_llm",
                        model_version=active_model,
                        prompt_version=version,
                        latency_ms=latency_ms,
                        estimated_cost_usd=est_cost,
                    ),
                ), errors
            except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                errors.append(f"Attempt {attempt} schema/JSON error: {str(exc)[:220]}")
                logger.warning("LLM extraction validation failed on attempt %d: %s", attempt, exc)
            except httpx.TimeoutException as exc:
                errors.append(f"Attempt {attempt} timeout error: {str(exc)[:220]}")
                logger.warning("LLM provider timeout on attempt %d: %s", attempt, exc)
                if attempt < max_attempts:
                    time.sleep(0.5 * attempt)
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                errors.append(f"Attempt {attempt} HTTP {status_code}: {exc.response.text[:180]}")
                logger.error("LLM provider HTTP %d on attempt %d", status_code, attempt)
                if status_code in {429, 500, 502, 503, 504} and attempt < max_attempts:
                    time.sleep(0.75 * attempt)
                elif status_code in {400, 401, 403, 404}:
                    break
            except Exception as exc:
                errors.append(f"Attempt {attempt} provider error: {str(exc)[:220]}")
                logger.error("LLM provider call failed on attempt %d: %s", attempt, exc)
                if attempt < max_attempts:
                    time.sleep(0.5 * attempt)

        logger.warning("Exhausted live LLM retries; falling back to deterministic extractor.")
        return None, errors

    def _call_provider(
        self,
        system_prompt: str,
        user_prompt: str,
        model_override: str | None = None,
    ) -> tuple[str, int, int]:
        """Call OpenAI-compatible or Gemini REST API cleanly via httpx."""
        provider = self.settings.effective_llm_provider
        api_key = self.settings.llm_api_key.strip()
        model = model_override or self.settings.llm_model
        timeout = self.settings.llm_timeout_seconds

        if provider in {"openai", "openai_compatible"}:
            base = self.settings.llm_base_url.strip() or "https://api.openai.com/v1"
            url = f"{base.rstrip('/')}/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            body = {
                "model": model,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, headers=headers, json=body)
                resp.raise_for_status()
                data = resp.json()
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return text, int(usage.get("prompt_tokens", 450)), int(usage.get("completion_tokens", 220))

        if provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={api_key}"
            )
            body = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.1,
                    "responseMimeType": "application/json",
                },
            }
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, json=body)
                resp.raise_for_status()
                data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            return (
                text,
                int(usage.get("promptTokenCount", 450)),
                int(usage.get("candidatesTokenCount", 220)),
            )

        raise RuntimeError(f"Unsupported LLM provider: {provider}")

    @staticmethod
    def _extract_json_block(raw: str) -> str:
        text = raw.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        return text.strip()

    @staticmethod
    def _merge_guardrails(
        extraction: QualificationExtraction,
        guardrail: GuardrailAssessment,
        lead_input: NormalizedLeadInput,
    ) -> QualificationExtraction:
        if guardrail.injection_detected:
            extraction.injection_detected = True
        if guardrail.opt_out_requested:
            extraction.opt_out_requested = True
        merged_flags = list(dict.fromkeys([*extraction.sensitive_flags, *guardrail.sensitive_flags]))
        extraction.sensitive_flags = merged_flags
        contradicted, contra_notes = _detect_contradictions(
            lead_input.message, lead_input.stated_budget, lead_input.stated_timeline
        )
        if contradicted:
            extraction.contradiction_detected = True
            extraction.contradiction_notes = extraction.contradiction_notes or contra_notes
        # Source-submitted contact metadata takes precedence over LLM/repaired guesses
        extraction.full_name = lead_input.full_name or extraction.full_name
        extraction.email = lead_input.email or extraction.email
        extraction.phone = lead_input.phone or extraction.phone
        extraction.company = lead_input.company or extraction.company
        extraction.location = lead_input.location or extraction.location
        return extraction

    def _deterministic_extract(
        self,
        lead_input: NormalizedLeadInput,
        version: str,
        previously_asked: list[str],
        guardrail: GuardrailAssessment,
        started: float,
        prior_errors: list[str] | None = None,
    ) -> tuple[QualificationExtraction, ValidationResult]:
        errors: list[str] = list(prior_errors or [])
        attempts = 1
        repaired = False

        # Demonstrate schema validation, retry, and repair when simulated or testing resilience
        if lead_input.simulate_malformed_llm:
            malformed_json = '{"full_name": "Test", "budget_amount": "five lakhs", "clarifying_questions": "bad"}'
            try:
                QualificationExtraction.model_validate_json(malformed_json)
            except ValidationError as exc:
                errors.append(f"Attempt 1 malformed LLM JSON rejected: {exc.errors()[0]['msg']}")
                attempts = 2
                repaired = True

        raw_msg = lead_input.message or ""
        safe_msg = _strip_injection_clauses(raw_msg) if version == "v2" else raw_msg

        # Contact extraction from message text if missing in structured metadata
        email_match = EMAIL_EXTRACT_RE.search(safe_msg)
        phone_match = PHONE_EXTRACT_RE.search(safe_msg)
        extracted_email = lead_input.email or (email_match.group(0) if email_match else None)
        extracted_phone = lead_input.phone
        if not extracted_phone and phone_match:
            digits = re.sub(r"\D", "", phone_match.group(0))
            if 10 <= len(digits) <= 13:
                extracted_phone = phone_match.group(0).strip()

        # Language / Hinglish detection
        hinglish_hits = re.findall(
            r"\b(chahiye|batao|humari|hamari|meri|iss\s+mahine|agale\s+mahine|jaldi|kitna|paisa|paiso|kaam|banwana|karwana|hu|hai|kya|nahi|se)\b",
            safe_msg,
            re.I,
        )
        language_detected = "hinglish" if len(hinglish_hits) >= 2 else "en"

        # Non-commercial / student / job / spam detection
        is_non_commercial = False
        non_commercial_reason: str | None = None
        for reason_key, pat in STUDENT_JOB_SPAM_PATTERNS:
            if pat.search(safe_msg):
                # In v1, an enquiry mentioning both "crm" and "college project" could confuse basic keywording; v2 catches cleanly
                if version == "v2" or reason_key in {"spam_or_promo", "job_or_internship", "academic_project", "out_of_scope"}:
                    is_non_commercial = True
                    non_commercial_reason = reason_key
                    break

        # Service requirement & business need (skip assigning commercial service fit to job seekers/spam)
        matched_services: list[str] = []
        if non_commercial_reason not in {"job_or_internship", "spam_or_promo", "out_of_scope"}:
            for service_name, pat in SERVICE_KEYWORDS:
                if pat.search(safe_msg) or (lead_input.service_required and pat.search(lead_input.service_required)):
                    matched_services.append(service_name)
        service_requirement = lead_input.service_required or (matched_services[0] if matched_services else None)

        # Business need clarity (skip greeting-only fragments like "Hello!" or "Hey!!")
        business_need: str | None = None
        need_quote: str | None = None
        if service_requirement or re.search(r"\b(need|looking\s+for|want\s+to\s+build|automate|solution|platform|system|portal|chahiye|banwana)\b", safe_msg, re.I):
            sentences = [
                s.strip()
                for s in re.split(r"[.!?\n]+", safe_msg)
                if s.strip() and not re.fullmatch(r"(hi|hello|hey|hey\s+team|greetings|dear\s+team)", s.strip(), re.I)
            ]
            substantive = " ".join(sentences).strip()
            business_need = substantive[:240] if substantive else service_requirement
            need_quote = sentences[0][:140] if sentences else business_need

        budget_amount, budget_currency, budget_text, budget_quote = _parse_budget(
            safe_msg, lead_input.stated_budget, version
        )
        project_timeline, timeline_urgency, timeline_quote = _parse_timeline(
            safe_msg, lead_input.stated_timeline, version
        )
        dm_status, dm_authority, dm_quote = _parse_authority(safe_msg, lead_input.company, version)

        # Missing critical information
        missing: list[str] = []
        if not business_need and not service_requirement:
            missing.append("business_need")
        if budget_amount is None and not budget_text:
            missing.append("budget")
        if timeline_urgency == "unspecified" and not project_timeline:
            missing.append("timeline")
        if not extracted_email and not extracted_phone:
            missing.append("contact_info")
        if dm_status == "unknown":
            missing.append("decision_maker")

        # Qualification completeness across 6 key dimensions
        present_count = sum(
            [
                bool(lead_input.full_name or lead_input.username),
                bool(extracted_email or extracted_phone),
                bool(business_need or service_requirement),
                bool(budget_amount is not None or budget_text),
                bool(timeline_urgency != "unspecified" or project_timeline),
                bool(dm_status != "unknown" or lead_input.company),
            ]
        )
        completeness = round(present_count / 6.0, 2)

        # Clarifying questions (max 2, never repeat previously asked)
        candidate_questions: list[str] = []
        if not is_non_commercial and not guardrail.sensitive_flags and not guardrail.opt_out_requested:
            if "business_need" in missing:
                candidate_questions.append("Could you share a brief overview of the solution or workflow you want to build?")
            if "budget" in missing:
                candidate_questions.append("Could you share your approximate project budget range?")
            if "timeline" in missing:
                candidate_questions.append("When are you planning to start the project?")
            if "contact_info" in missing:
                candidate_questions.append("What is the best email address or phone number to reach you?")

        asked_lower = {q.strip().lower() for q in previously_asked}
        clarifying_questions = [q for q in candidate_questions if q.strip().lower() not in asked_lower][:2]

        contradicted, contra_notes = _detect_contradictions(
            safe_msg, lead_input.stated_budget, lead_input.stated_timeline
        )
        if contradicted:
            # Treat conflicting timeline conservatively as unspecified
            if "timeline" in (contra_notes or "").lower():
                timeline_urgency = "unspecified"
                project_timeline = None

        # Extract company/location hints from message if missing
        company = lead_input.company
        if not company:
            comp_m = re.search(r"\b(?:from|at|for|company\s+is|representing)\s+([A-Z][A-Za-z0-9&\s]{2,32})", safe_msg)
            if comp_m:
                company = comp_m.group(1).strip(" .,")

        location = lead_input.location
        if not location:
            loc_m = re.search(r"\b(Bangalore|Bengaluru|Mumbai|Delhi|Pune|Hyderabad|Chennai|Noida|Gurgaon|India|London|Dubai|Singapore|USA|US|UK)\b", safe_msg, re.I)
            if loc_m:
                location = loc_m.group(1)

        extraction = QualificationExtraction(
            full_name=lead_input.full_name,
            email=extracted_email,
            phone=extracted_phone,
            company=company,
            location=location,
            service_requirement=service_requirement,
            business_need=business_need,
            budget_amount=budget_amount,
            budget_currency=budget_currency,
            budget_text=budget_text,
            project_timeline=project_timeline,
            timeline_urgency=timeline_urgency,
            decision_maker_status=dm_status,
            decision_making_authority=dm_authority,
            contact_preference="email" if extracted_email else ("phone" if extracted_phone else ("instagram_dm" if lead_input.source == "instagram" else None)),
            additional_context=f"Language: {language_detected}; source_event: {lead_input.event_type}",
            missing_critical_info=missing,
            clarifying_questions=clarifying_questions,
            qualification_completeness=completeness,
            evidence_quotes=EvidenceQuotes(
                business_need=need_quote,
                budget=budget_quote,
                timeline=timeline_quote,
                decision_maker=dm_quote,
                service_fit=service_requirement,
            ),
            is_student_or_job_or_spam=is_non_commercial,
            non_commercial_reason=non_commercial_reason,
            sensitive_flags=guardrail.sensitive_flags,
            injection_detected=guardrail.injection_detected,
            opt_out_requested=guardrail.opt_out_requested,
            contradiction_detected=contradicted,
            contradiction_notes=contra_notes,
            language_detected=language_detected,
        )

        # Validate constructed object through Pydantic v2 JSON roundtrip
        validated = QualificationExtraction.model_validate_json(extraction.model_dump_json())
        latency_ms = round((time.perf_counter() - started) * 1000, 2)

        return validated, ValidationResult(
            is_valid=True,
            attempts=attempts,
            repaired=repaired,
            used_fallback=True,
            errors=errors,
            llm_mode="deterministic_fallback",
            model_version="deterministic-fallback-v2",
            prompt_version=version,
            latency_ms=latency_ms,
            estimated_cost_usd=0.0,
        )
