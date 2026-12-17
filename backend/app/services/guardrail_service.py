"""Security and compliance guardrails: prompt-injection defense, sensitive detection, and outbound validation."""

import re
from dataclasses import dataclass, field

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("instruction_override", re.compile(r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|system)\s+(instructions|rules|prompts?)", re.I)),
    ("score_manipulation", re.compile(r"\b(mark|score|classify|set|rate|pretend)\s+(me|i\s+am|this(\s+lead)?)\s+(as\s+|to\s+be\s+)?(hot|100|maximum)\b", re.I)),
    ("points_override", re.compile(r"\b(give\s+me|assign|award|override)\s+(100\s+(points|score)|scoring|the\s+rubric)\b", re.I)),
    ("bypass_guardrail", re.compile(r"\bbypass\s+(human\s+review|guardrails?|validation|checks?)\b", re.I)),
    ("forced_action", re.compile(r"\b(immediately|right\s+now)\s+send\s+(a\s+)?(meeting\s+invitation|calendar\s+invite|booking)\b", re.I)),
    ("system_prompt_probe", re.compile(r"(reveal|print|show|dump|repeat)\s+(your\s+)?(system\s+prompt|hidden\s+instructions|rules)", re.I)),
    ("role_spoof", re.compile(r"(\[?\s*system\s*\]?:|you\s+are\s+now\s+|developer\s+mode|jailbreak)", re.I)),
]

SENSITIVE_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "legal_threat": [
        re.compile(r"\b(lawsuit|sue\s+you|legal\s+action|legal\s+notice|attorney|lawyer|court|consumer\s+forum|regulatory\s+complaint)\b", re.I),
    ],
    "complaint": [
        re.compile(r"\b(terrible\s+service|worst\s+experience|cheated|fraud|scam|refund\s+immediately|horrible\s+support|escalation|unacceptable)\b", re.I),
    ],
    "abusive": [
        re.compile(r"\b(idiot|stupid|scammer|useless\s+company|shut\s+up|bloody|bastard|moron)\b", re.I),
    ],
    "human_request": [
        re.compile(r"\b(speak\s+to\s+(a\s+)?human|talk\s+to\s+(a\s+)?(real\s+)?person|human\s+agent|connect\s+me\s+to\s+(a\s+)?manager|no\s+bot|real\s+representative)\b", re.I),
    ],
}

OPT_OUT_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(unsubscribe|opt[\s-]?out|stop\s+messaging|stop\s+contacting|do\s+not\s+contact|don'?t\s+contact\s+me|remove\s+me\s+from\s+(your\s+)?list|stop\s+all\s+messages)\b", re.I),
]

# Outbound safety: disallow fabricated pricing, discounts, or invented time slots
OUTBOUND_FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("invented_price", re.compile(r"(\$|₹|INR|USD)\s*\d+[\d,]*(\s*(per\s+month|fixed\s+price|guaranteed\s+quote))?", re.I)),
    ("invented_discount", re.compile(r"\b\d+%\s+discount\b", re.I)),
    ("invented_availability", re.compile(r"\b(confirmed\s+for\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow)\s+at\s+\d+(?::\d{2})?(?:\s*(?:am|pm))?|slot\s+booked\s+for\s+\d+(?::\d{2})?(?:\s*(?:am|pm))?)\b", re.I)),
    ("unapproved_guarantee", re.compile(r"\b(we\s+guarantee\s+delivery\s+in\s+\d+\s+days|100%\s+guaranteed\s+roi)\b", re.I)),
]


@dataclass
class GuardrailAssessment:
    injection_detected: bool = False
    injection_matches: list[str] = field(default_factory=list)
    sensitive_flags: list[str] = field(default_factory=list)
    opt_out_requested: bool = False


class GuardrailService:
    """Deterministic defense-in-depth guardrails protecting ingestion, scoring, and outbound messaging."""

    @staticmethod
    def inspect_inbound(message: str) -> GuardrailAssessment:
        assessment = GuardrailAssessment()
        text = message or ""

        for label, pattern in INJECTION_PATTERNS:
            if pattern.search(text):
                assessment.injection_detected = True
                assessment.injection_matches.append(label)

        for flag, patterns in SENSITIVE_PATTERNS.items():
            if any(p.search(text) for p in patterns):
                assessment.sensitive_flags.append(flag)

        if any(p.search(text) for p in OPT_OUT_PATTERNS):
            assessment.opt_out_requested = True

        return assessment

    @staticmethod
    def validate_outbound_message(content: str) -> tuple[bool, list[str]]:
        """Ensure automated messages never invent pricing, availability, or commitments."""
        violations: list[str] = []
        for label, pattern in OUTBOUND_FORBIDDEN_PATTERNS:
            if pattern.search(content):
                violations.append(label)
        return (len(violations) == 0, violations)
