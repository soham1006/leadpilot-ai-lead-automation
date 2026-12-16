# LeadPilot System Architecture

## Overview
LeadPilot separates **probabilistic language understanding** (structured extraction via versioned prompts) from **deterministic business control** (deduplication, state transitions, 100-point scoring, routing, rate limits, and guardrails).

## End-to-End Pipeline

```mermaid
flowchart TD
    IG["Instagram Webhook<br/>(DM / Comment / Lead Form)"] --> CAP["CaptureService<br/>Canonical Normalization & Idempotency Key"]
    WEB["Website Enquiry Form<br/>(Structured + Free Text)"] --> CAP

    CAP --> IDEM{"Idempotency Check<br/>(WorkflowRun key seen?)"}
    IDEM -- Yes --> SKIP["Return Replay Response<br/>Log idempotent_replay"]
    IDEM -- No --> GUARD["GuardrailService<br/>(Injection, Sensitive, Opt-out Scan)"]

    GUARD --> QUAL["QualificationService<br/>(LLMService + Versioned Prompt v1/v2)"]
    QUAL --> VAL{"Pydantic v2<br/>Validation?"}
    VAL -- Malformed --> RETRY["Retry & Repair Loop<br/>(repair_system.txt)"]
    RETRY --> VAL2{"Valid?"}
    VAL2 -- No --> FALLBACK["Deterministic Fallback Extractor"]
    VAL -- Valid --> DEDUP
    VAL2 -- Yes --> DEDUP
    FALLBACK --> DEDUP

    DEDUP["DeduplicationService<br/>(External ID, Email, Phone, IG Handle)"] --> CRM["CRMService & State Machine<br/>(SQLite / PostgreSQL + AuditLog)"]
    CRM --> SCORE["ScoringService<br/>(100-pt Deterministic Rubric + Calibrated Confidence)"]
    SCORE --> ROUTE{"RoutingService"}

    ROUTE -- Opt-out --> OPTOUT["Opted-out State<br/>(Block Outbound Actions)"]
    ROUTE -- "Sensitive / Injection / Conf < 0.60" --> HUMAN["HumanReviewTask Queue<br/>(Handed Over + Manual Approve/Override)"]
    ROUTE -- "HOT (75-100)" --> HOTACT["ActionService: Consultation Invite<br/>(Teams / Google Meet Options)"]
    ROUTE -- "WARM (45-74)" --> WARMACT["ActionService: Personalized Follow-up<br/>(+ 1-2 Clarifying Questions)"]
    ROUTE -- "COLD (0-44)" --> COLDACT["ActionService: Low-Touch Nurture<br/>(Nurturing / Parked)"]

    HOTACT --> DELIV{"Delivery & Rate Limit<br/>(<= MAX_FOLLOWUPS)"}
    WARMACT --> DELIV
    COLDACT --> DELIV
    DELIV -- Failure --> ERRQ["FailedExecution Error Queue<br/>(Inspect & Safe Retry)"]
    DELIV -- Success --> AUDIT["Immutable AuditLog<br/>(PII-Masked Inputs & Traces)"]
    HUMAN --> AUDIT
    OPTOUT --> AUDIT
```

## Service Boundaries
1. **`CaptureService`** (`backend/app/services/capture_service.py`): Normalizes Instagram (`dm`, `comment`, `lead_form`) and Website form payloads into `NormalizedLeadInput` and generates deterministic SHA-256 idempotency keys.
2. **`GuardrailService`** (`backend/app/services/guardrail_service.py`): Scans incoming text for prompt injection, complaints, legal threats, abuse, explicit human requests, and opt-outs; validates outbound copy against invented pricing/availability.
3. **`LLMService` + `QualificationService`** (`backend/app/services/llm_service.py`, `qualification_service.py`): Provider-independent interface (`openai`, `openai_compatible`, `gemini`, or `deterministic_fallback`) with Pydantic v2 validation, bounded retries, `repair_system.txt` repair pass, and null-preserving extraction.
4. **`DeduplicationService`** (`backend/app/services/dedup_service.py`): Matches `(source, external_id)`, normalized email, last-10-digit normalized phone, and IG handle across channels without unsafe name-only merges.
5. **`CRMService`** (`backend/app/services/crm_service.py`) & `state_machine.py`: Persists leads, identities, and PII-masked `AuditLog` entries; enforces valid state transitions in backend code.
6. **`ScoringService`** (`backend/app/services/scoring_service.py`): Computes deterministic 0–100 score, signal-by-signal evidence, caps, and calibrated heuristic confidence.
7. **`RoutingService` & `ActionService`** (`backend/app/services/routing_service.py`, `action_service.py`): Executes conditional routing, rate limits (`MAX_FOLLOWUPS_PER_LEAD`), opt-out blocks, constrained follow-up messages, and `HumanReviewTask` creation.
8. **`WorkflowEngine`** (`backend/app/services/workflow_engine.py`): Coordinates all stages, records per-stage traces/latencies, and persists failures to `FailedExecution` for safe operator recovery.
