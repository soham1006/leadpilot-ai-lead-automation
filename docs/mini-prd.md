# Mini PRD — LeadPilot: Agentic AI Lead Intelligence & Automation

## 1. Problem Statement
Small and mid-sized technology-services agencies receive inbound enquiries across fragmented channels—primarily Instagram (DMs, post comments, lead forms) and website contact forms. Currently, a sales coordinator manually reads each message, copies contact details into a spreadsheet, guesses intent, and decides whom to follow up with. This creates three costly failure modes:
1. **Slow speed-to-lead:** High-intent buyers wait hours or days for a consultation link and choose faster competitors.
2. **Inconsistent qualification:** Unstructured messages (including Hinglish, missing budgets, or incomplete contact info) lead to subjective triage and missed Hot leads.
3. **Operational & compliance risk:** Duplicate enquiries across channels create awkward double-messaging, and complaints, legal threats, or opt-out requests lack automated safety gates.

## 2. Target Users
- **Sales / Growth Coordinator:** Reviews incoming leads, monitors automated outreach, and handles `Awaiting Information` follow-ups.
- **Solutions Architect / Account Executive:** Receives qualified **HOT** leads requesting Microsoft Teams / Google Meet discovery calls.
- **Operations / Compliance Reviewer:** Triages escalated `Handed Over` leads (low-confidence, sensitive complaints, prompt injection) and monitors error queues.

## 3. Goals & Non-Goals
### Goals
- Normalize multi-channel leads (Instagram + Website) into one deduplicated CRM schema within seconds.
- Extract structured qualification fields with strict schema validation, repair, and clarifying-question generation.
- Produce explainable, auditable Hot/Warm/Cold scores separated from LLM prompt manipulation.
- Enforce safe routing, follow-up rate limits, opt-out compliance, and human-in-the-loop escalation.

### Non-Goals
- Full live Meta Graph API OAuth approval or live SMTP/WhatsApp Business billing integration (simulated cleanly via documented webhook and delivery adapters).
- Automated price quoting or live calendar slot reservation (prevented intentionally by outbound guardrails).

## 4. Functional Scope: Automated vs. Human-Controlled
| Capability | Automated by LeadPilot | Human-Controlled |
|---|---|---|
| Channel normalization & deduplication | Fully automated (email, phone, external ID, IG handle) | Manual merge review on edge cases |
| Structured field extraction & repair | Automated with Pydantic v2 validation + fallback | Prompt version selection (`v1`/`v2`) in Settings |
| Scoring & confidence estimation | Deterministic 100-pt rubric + calibrated heuristic | Reviewer category override in Human Review |
| HOT / WARM / COLD outreach | Automated constrained templates (rate-limited) | Solutions Architect joins booked Teams/Meet call |
| Sensitive, legal, abusive, low-confidence | Immediate auto-escalation to `Handed Over` | Approve, Reject, Reassign, or Override in UI |
| Delivery / pipeline errors | Bounded retry + queued in `FailedExecution` | Operator inspects and clicks `Safe Retry` |

## 5. Success Metrics
1. **Speed-to-Lead:** `< 2 seconds` automated triage/response time in fallback mode (`< 5 seconds` with live LLM).
2. **Hot-Lead Capture Rate (Hot-Lead Recall):** `>= 95%` on labelled evaluation suite (`100%` achieved in v2 benchmark).
3. **Qualification Completeness:** Average percentage of the 6 core qualification fields captured (`>= 75%` after 1 clarification turn).
4. **Handover Acceptance Rate:** Percentage of `Handed Over` leads approved or resolved cleanly by human reviewers without false escalation spam.
5. **Follow-up Reliability:** `0` duplicate follow-ups on replayed webhooks (`100%` idempotency) and `0` outbound messages sent to opted-out leads.

## 6. Key Risks & Mitigations
- **Prompt Injection / Score Manipulation:** Mitigated via `<UNTRUSTED_LEAD_MESSAGE>` isolation, deterministic guardrail scan, and code-level scoring decoupled from LLM output.
- **LLM Downtime or Malformed JSON:** Mitigated via bounded retries, constrained `repair_system.txt` pass, and automatic `deterministic_fallback` extractor.
- **False-Positive Hot Leads from Budget-Only Messages:** Mitigated via the anti-budget-only cap requiring `Business Need >= 15/25` and `Service Fit >= 10/15`.
- **PII Exposure in Logs:** Mitigated via `mask_pii_in_dict()` on audit logs masking emails, phone numbers, and secret keys.

## 7. Assumptions
- Initial scoring thresholds (`HOT >= 75`, `WARM >= 45`) reflect B2B tech-services deal sizes (₹1L–₹10L+) and are configurable in `Settings`.
- All sample records and evaluation leads are strictly synthetic.
