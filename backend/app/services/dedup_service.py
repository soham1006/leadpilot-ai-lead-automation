"""DeduplicationService: cross-channel lead identity resolution without unsafe name-only merges."""

import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lead import Lead, LeadIdentity
from app.schemas.ingestion import NormalizedLeadInput


def normalize_email(email: str | None) -> str | None:
    if not email:
        return None
    cleaned = email.strip().lower()
    return cleaned if "@" in cleaned else None


def normalize_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 7:
        return None
    # Use last 10 digits for canonical matching across +91 / 0 / local formats
    return digits[-10:] if len(digits) >= 10 else digits


def normalize_username(username: str | None) -> str | None:
    if not username:
        return None
    cleaned = username.strip().lstrip("@").lower()
    return cleaned or None


@dataclass
class DedupMatchResult:
    lead: Lead | None = None
    matched_by: str | None = None


class DeduplicationService:
    """Resolves Instagram and Website submissions from the same person to one CRM Lead."""

    @staticmethod
    def find_existing_lead(
        db: Session,
        lead_input: NormalizedLeadInput,
        extracted_email: str | None = None,
        extracted_phone: str | None = None,
    ) -> DedupMatchResult:
        # 1. Exact source + external_id match
        if lead_input.external_id:
            identity = db.execute(
                select(LeadIdentity).where(
                    LeadIdentity.source == lead_input.source,
                    LeadIdentity.external_id == lead_input.external_id,
                )
            ).scalar_one_or_none()
            if identity:
                lead = db.get(Lead, identity.lead_id)
                if lead:
                    return DedupMatchResult(lead=lead, matched_by="source_external_id")

        # 2. Normalized email match (across Instagram & Website)
        norm_email = normalize_email(lead_input.email or extracted_email)
        if norm_email:
            identity = db.execute(
                select(LeadIdentity).where(LeadIdentity.normalized_email == norm_email)
            ).scalars().first()
            if identity:
                lead = db.get(Lead, identity.lead_id)
                if lead:
                    return DedupMatchResult(lead=lead, matched_by="normalized_email")

        # 3. Normalized phone match (across Instagram & Website)
        norm_phone = normalize_phone(lead_input.phone or extracted_phone)
        if norm_phone:
            identity = db.execute(
                select(LeadIdentity).where(LeadIdentity.normalized_phone == norm_phone)
            ).scalars().first()
            if identity:
                lead = db.get(Lead, identity.lead_id)
                if lead:
                    return DedupMatchResult(lead=lead, matched_by="normalized_phone")

        # 4. Controlled Instagram username match
        norm_username = normalize_username(lead_input.username)
        if norm_username and lead_input.source == "instagram":
            identity = db.execute(
                select(LeadIdentity).where(LeadIdentity.username == norm_username)
            ).scalars().first()
            if identity:
                lead = db.get(Lead, identity.lead_id)
                if lead:
                    return DedupMatchResult(lead=lead, matched_by="instagram_username")

        # Never merge solely on name similarity to avoid conflating unrelated people.
        return DedupMatchResult(lead=None, matched_by=None)

    @staticmethod
    def register_identity(
        db: Session,
        lead: Lead,
        lead_input: NormalizedLeadInput,
        extracted_email: str | None = None,
        extracted_phone: str | None = None,
    ) -> None:
        norm_email = normalize_email(lead_input.email or extracted_email or lead.email)
        norm_phone = normalize_phone(lead_input.phone or extracted_phone or lead.phone)
        norm_username = normalize_username(lead_input.username or lead.username)

        if lead_input.external_id:
            existing = db.execute(
                select(LeadIdentity).where(
                    LeadIdentity.source == lead_input.source,
                    LeadIdentity.external_id == lead_input.external_id,
                )
            ).scalar_one_or_none()
            if existing:
                return

        identity = LeadIdentity(
            lead_id=lead.id,
            source=lead_input.source,
            external_id=lead_input.external_id,
            normalized_email=norm_email,
            normalized_phone=norm_phone,
            username=norm_username,
        )
        db.add(identity)
