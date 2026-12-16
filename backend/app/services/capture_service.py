"""CaptureService: normalizes multi-source webhooks into a single canonical lead schema."""

import hashlib
import json
import re
from datetime import datetime, timezone

from app.schemas.ingestion import (
    InstagramWebhookPayload,
    NormalizedLeadInput,
    WebsiteEnquiryPayload,
)

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _sanitize_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = CONTROL_CHARS_RE.sub("", value).strip()
    return cleaned if cleaned else None


def _compute_idempotency_key(source: str, payload_dict: dict) -> str:
    """Compute a deterministic idempotency key from stable source attributes."""
    external_id = payload_dict.get("external_id")
    if external_id:
        base = f"{source}:{external_id}"
    else:
        stable_fields = {
            "source": source,
            "event_type": payload_dict.get("event_type", "form"),
            "email": (payload_dict.get("email") or "").strip().lower(),
            "phone": re.sub(r"\D", "", payload_dict.get("phone") or ""),
            "username": (payload_dict.get("username") or "").strip().lower(),
            "message": (payload_dict.get("message") or "").strip(),
            "timestamp": str(payload_dict.get("timestamp") or ""),
        }
        base = json.dumps(stable_fields, sort_keys=True)
    digest = hashlib.sha256(base.encode("utf-8")).hexdigest()[:24]
    return f"idem_{source}_{digest}"


class CaptureService:
    """Normalizes Instagram and Website lead payloads into NormalizedLeadInput."""

    @staticmethod
    def normalize_instagram(payload: InstagramWebhookPayload) -> NormalizedLeadInput:
        raw = payload.model_dump(mode="json")
        ts = payload.timestamp or datetime.now(timezone.utc)
        idem = _sanitize_text(payload.idempotency_key) or _compute_idempotency_key("instagram", raw)

        return NormalizedLeadInput(
            source="instagram",
            event_type=payload.event_type,
            external_id=_sanitize_text(payload.external_id),
            idempotency_key=idem,
            full_name=_sanitize_text(payload.name),
            username=_sanitize_text(payload.username),
            email=_sanitize_text(payload.email),
            phone=_sanitize_text(payload.phone),
            company=_sanitize_text(payload.company),
            location=_sanitize_text(payload.location),
            service_required=None,
            stated_budget=None,
            stated_timeline=None,
            message=_sanitize_text(payload.message) or "",
            timestamp=ts,
            raw_payload=raw,
            simulate_delivery_failure=payload.simulate_delivery_failure,
            simulate_malformed_llm=payload.simulate_malformed_llm,
        )

    @staticmethod
    def normalize_website(payload: WebsiteEnquiryPayload) -> NormalizedLeadInput:
        raw = payload.model_dump(mode="json")
        ts = payload.timestamp or datetime.now(timezone.utc)
        idem = _sanitize_text(payload.idempotency_key) or _compute_idempotency_key("website", raw)

        return NormalizedLeadInput(
            source="website",
            event_type="form",
            external_id=_sanitize_text(payload.external_id),
            idempotency_key=idem,
            full_name=_sanitize_text(payload.full_name),
            username=None,
            email=_sanitize_text(payload.email),
            phone=_sanitize_text(payload.phone),
            company=_sanitize_text(payload.company),
            location=_sanitize_text(payload.location),
            service_required=_sanitize_text(payload.service_required),
            stated_budget=_sanitize_text(payload.budget),
            stated_timeline=_sanitize_text(payload.timeline),
            message=_sanitize_text(payload.message) or "",
            timestamp=ts,
            raw_payload=raw,
            simulate_delivery_failure=payload.simulate_delivery_failure,
            simulate_malformed_llm=payload.simulate_malformed_llm,
        )
