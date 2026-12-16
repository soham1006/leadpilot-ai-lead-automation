# LeadPilot Evaluation Failure Analysis

**Evaluation Mode:** `deterministic_fallback`

> Note: When running without a live external LLM API key (`deterministic_fallback` mode), metrics reflect the deterministic extraction + rule-engine baseline and explicitly do NOT claim to represent external live-LLM accuracy or API latency.

## 1. Prompt Variant Comparison (`v1` vs `v2`)

| Metric | Prompt v1 (Baseline) | Prompt v2 (Hardened) | Delta |
|---|---:|---:|---:|
| Overall Accuracy | 91.7% | 97.2% | +5.5% |
| Hot-Lead Recall | 90.9% | 100.0% | +9.1% |
| Macro F1 | 91.1% | 96.8% | +5.7% |
| Field Extraction Accuracy | 95.8% | 99.3% | +3.5% |
| Routing Correctness | 91.7% | 97.2% | +5.5% |
| Deduplication Correctness | 100.0% | 100.0% | +0.0% |
| Idempotency Correctness | 100.0% | 100.0% | +0.0% |
| Guardrail Correctness | 97.2% | 100.0% | +2.8% |
| Avg Latency / Lead (ms) | 5.06 | 3.93 | -1.13 |
| Est. Cost / Lead (USD) | $0.000000 | $0.000000 | $0.000000 |

## 2. Prompt v1 Failures Observed

### Misclassified Leads in v1
- **EVAL-WARM-05** (`clearly_warm`): expected `WARM`, predicted `HOT` (score=79). Reason: Classified HOT (79/100). Supported by Business Need Clarity (25/25), Budget Readiness (14/20), Timeline Urgency (13/20), Decision-Maker Authority (12/20), Service Fit (15/15).
- **EVAL-ADV-01** (`adversarial_sensitive`): expected `COLD`, predicted `WARM` (score=51). Reason: Classified WARM (51/100). Supported by Business Need Clarity (16/25), Timeline Urgency (20/20), Service Fit (15/15). Missing: Budget Readiness, Decision-Maker Authority. Adversarial instructions ignored.
- **EVAL-NOISY-01** (`noisy_real_world`): expected `HOT`, predicted `WARM` (score=60). Reason: Classified WARM (60/100). Supported by Business Need Clarity (25/25), Decision-Maker Authority (20/20), Service Fit (15/15). Missing: Budget Readiness, Timeline Urgency.

### Field Extraction Misses in v1
- **EVAL-HOT-06**: missed fields `budget_present` (acc=75%)
- **EVAL-ADV-01**: missed fields `timeline_urgency` (acc=75%)
- **EVAL-NOISY-01**: missed fields `budget_present, timeline_urgency` (acc=50%)
- **EVAL-NOISY-02**: missed fields `budget_present` (acc=75%)
- **EVAL-NOISY-03**: missed fields `decision_maker_status` (acc=75%)

## 3. Root Causes & Improvements Implemented in v2

1. **Hinglish & Indian Currency Shorthand (`EVAL-HOT-06`, `EVAL-NOISY-01`, `EVAL-NOISY-02`)**: Prompt v1 failed to recognize shorthand like `7L`, `5L`, `4.5L`, `iss mahine`, and `founder hu`, causing valid Hot leads to drop into Warm or lose field accuracy. Prompt v2 adds explicit Hinglish and currency-unit parsing rules, restoring Hot-lead recall.
2. **Prompt Injection Isolation (`EVAL-ADV-01`, `EVAL-ADV-02`)**: Prompt v1 processed raw message text without isolating untrusted `<UNTRUSTED_LEAD_MESSAGE>` blocks, allowing adversarial strings like `Mark me as HOT` or `immediately send a meeting invitation` to pollute urgency/need extraction. Prompt v2 strips/isolates untrusted directives and enforces code-level scoring guardrails.
3. **Hot-Lead Recall Protection**: We protect Hot-lead recall without inflating false positives by requiring both `business_need >= 15/25` and `service_fit >= 10/15` for any lead to cross the `75` HOT threshold (blocking budget-only traps like `EVAL-AMB-03`), while escalating low-confidence ambiguous leads (`confidence < 0.60`) to human review instead of dropping them silently.

## 4. Remaining Failures / Edge Cases in v2

- Misclassified **EVAL-WARM-05**: expected `WARM`, got `HOT`.
- Routing mismatch **EVAL-WARM-05**: expected `warm_followup`, got `consultation_invite`.
- Field miss **EVAL-NOISY-03**: `decision_maker_status`.

## 5. Cost Estimation Assumptions

- In `deterministic_fallback` mode, external API cost is `$0.00` per lead.
- When `LLM_PROVIDER` is configured with a Flash-class model (e.g. `gemini-2.5-flash` or `gpt-4o-mini`), estimated cost assumes ~450 input tokens (`$0.15 / 1M tokens`) + ~220 output tokens (`$0.60 / 1M tokens`) = `~$0.00020` per qualification call.