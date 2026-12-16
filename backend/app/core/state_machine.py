"""Lead status state machine enforced in backend code (never in LLM prompts)."""

from enum import StrEnum


class LeadStatus(StrEnum):
    NEW = "New"
    QUALIFYING = "Qualifying"
    AWAITING_INFORMATION = "Awaiting Information"
    SCORED = "Scored"
    FOLLOWUP_SENT = "Follow-up Sent"
    HANDED_OVER = "Handed Over"
    NURTURING = "Nurturing"
    CLOSED = "Closed"
    OPTED_OUT = "Opted-out"
    FAILED = "Failed"


class InvalidStateTransitionError(ValueError):
    """Raised when attempting an illegal lead status transition."""


# Explicit directed graph of allowed status transitions.
VALID_TRANSITIONS: dict[LeadStatus, set[LeadStatus]] = {
    LeadStatus.NEW: {
        LeadStatus.QUALIFYING,
        LeadStatus.HANDED_OVER,
        LeadStatus.OPTED_OUT,
        LeadStatus.FAILED,
    },
    LeadStatus.QUALIFYING: {
        LeadStatus.AWAITING_INFORMATION,
        LeadStatus.SCORED,
        LeadStatus.HANDED_OVER,
        LeadStatus.OPTED_OUT,
        LeadStatus.FAILED,
    },
    LeadStatus.AWAITING_INFORMATION: {
        LeadStatus.QUALIFYING,
        LeadStatus.SCORED,
        LeadStatus.HANDED_OVER,
        LeadStatus.NURTURING,
        LeadStatus.OPTED_OUT,
        LeadStatus.CLOSED,
        LeadStatus.FAILED,
    },
    LeadStatus.SCORED: {
        LeadStatus.FOLLOWUP_SENT,
        LeadStatus.AWAITING_INFORMATION,
        LeadStatus.HANDED_OVER,
        LeadStatus.NURTURING,
        LeadStatus.OPTED_OUT,
        LeadStatus.FAILED,
    },
    LeadStatus.FOLLOWUP_SENT: {
        LeadStatus.QUALIFYING,
        LeadStatus.AWAITING_INFORMATION,
        LeadStatus.HANDED_OVER,
        LeadStatus.NURTURING,
        LeadStatus.CLOSED,
        LeadStatus.OPTED_OUT,
        LeadStatus.FAILED,
    },
    LeadStatus.HANDED_OVER: {
        LeadStatus.QUALIFYING,
        LeadStatus.FOLLOWUP_SENT,
        LeadStatus.NURTURING,
        LeadStatus.CLOSED,
        LeadStatus.OPTED_OUT,
    },
    LeadStatus.NURTURING: {
        LeadStatus.QUALIFYING,
        LeadStatus.SCORED,
        LeadStatus.FOLLOWUP_SENT,
        LeadStatus.HANDED_OVER,
        LeadStatus.CLOSED,
        LeadStatus.OPTED_OUT,
    },
    LeadStatus.CLOSED: {
        LeadStatus.QUALIFYING,  # Re-opened only when same lead submits a fresh enquiry
        LeadStatus.OPTED_OUT,
    },
    LeadStatus.OPTED_OUT: {
        # Opted-out leads cannot re-enter automated outbound sequences
        LeadStatus.CLOSED,
    },
    LeadStatus.FAILED: {
        LeadStatus.QUALIFYING,
        LeadStatus.HANDED_OVER,
        LeadStatus.OPTED_OUT,
        LeadStatus.CLOSED,
    },
}


def validate_transition(current: LeadStatus | str, target: LeadStatus | str) -> LeadStatus:
    """Validate and return target LeadStatus, or raise InvalidStateTransitionError."""
    cur = LeadStatus(current)
    tgt = LeadStatus(target)
    if cur == tgt:
        return tgt
    allowed = VALID_TRANSITIONS.get(cur, set())
    if tgt not in allowed:
        raise InvalidStateTransitionError(
            f"Illegal lead status transition from '{cur.value}' to '{tgt.value}'. "
            f"Allowed targets: {sorted(s.value for s in allowed)}"
        )
    return tgt
