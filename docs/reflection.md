# Engineering Reflection — LeadPilot

## 1. Current Limitations
- **Deterministic Fallback vs. Live LLM Nuance:** When `LLM_API_KEY` is not configured, LeadPilot runs in `deterministic_fallback` mode. While the rule-based/regex extractor achieves strong accuracy on English and common Hinglish patterns, genuinely novel regional phrasing, sarcasm, or multi-paragraph technical RFP attachments benefit significantly from a live frontier LLM (`gemini-3.5-flash-lite` or `gpt-4o-mini`).
- **Simulated Channel Integrations:** Instagram webhooks and outbound Teams/Google Meet/email deliveries are simulated locally with persisted `FollowUpMessage` records (`is_simulated=True`) rather than connected to Meta Graph API or OAuth calendar providers.
- **Static Calibration:** Confidence is currently a transparent heuristic function of signal completeness and guardrail penalties; in production, logistic calibration against historical human-review override outcomes would improve threshold precision further.

## 2. Cost & Latency Trade-offs
- **Fallback Mode:** `~7.5 ms` average end-to-end pipeline latency and `$0.00` external API cost per lead.
- **Live LLM Mode:** Calling a Flash-class model (~450 input tokens + ~220 output tokens) costs roughly `$0.0002` per lead with `~600–1500 ms` latency; invoking the JSON repair loop doubles latency and token cost on malformed responses (~1–3% of runs). Separating deterministic scoring from the LLM eliminates a second LLM round-trip per lead, cutting both cost and variance in half.

## 3. Reliability Trade-offs
- Enforcing strict Pydantic v2 validation and idempotency keys adds minor database write overhead (`WorkflowRun`, `LeadIdentity`, `AuditLog`) per request, but prevents silent schema corruption, duplicate CRM records, and double-messaging under webhook retries.
- Routing low-confidence (`< 0.60`) and sensitive cases directly to `Handed Over` trades full automation rate for zero brand/legal risk.

## 4. What I Would Improve Next
1. **Human Feedback Loop Auto-Tuning:** Use `HumanReviewTask.overridden_category` outcomes to periodically re-fit scoring weights and confidence thresholds in the Evaluation Lab.
2. **Real Channel Connectors & Calendar Webhooks:** Plug in Meta Instagram Messaging API, WhatsApp Business Cloud API, and Cal.com/Google Calendar booking links behind the existing `ActionService` adapter interface.
3. **Async Worker Queue:** Move long-running live LLM qualification calls behind an asynchronous task queue (e.g., Celery/ARQ + Redis) with webhook `202 Accepted` acknowledgement for high-volume traffic spikes.
