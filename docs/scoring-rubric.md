# LeadPilot One-Page Scoring Rubric

## 1. Philosophy: Deterministic Rules Over Prompt Scoring
In a technology-services business (custom software, CRM, AI automation), lead qualification mistakes are asymmetric: missing a ready buyer (**false-negative Hot**) loses high-value revenue, while flooding senior architects with students or spam (**false-positive Hot**) wastes scarce engineering time.

Therefore, LeadPilot uses the LLM solely for **evidence-grounded field extraction**, while all scores, caps, thresholds, and routing decisions are computed deterministically in `ScoringService`.

## 2. Dimensions & Weights (100 Points Total)

| Signal | Max Weight | Evidence Criteria |
|---|---:|---|
| **Business Need Clarity** | **25** | `25`: Specific technical project & business problem (>=45 chars + domain keywords); `16`: General project need; `8`: Brief/vague mention; `0`: Missing or non-commercial. |
| **Budget Readiness** | **20** | `20`: >= ₹3L (~$3.5k USD); `14`: ₹1L–3L; `8`: ₹25k–1L; `4`: < ₹25k; `10`: Qualitative budget stated; `0`: Missing (never inferred). |
| **Timeline Urgency** | **20** | `20`: Immediate (`this month`, `this week`, `asap`, `iss mahine`, `jaldi`); `13`: Near-term (`next month`, `Q1-Q4`, `1-3 months`, `agale mahine`); `5`: Exploratory (`next year`, `just browsing`); `0`: Unspecified. |
| **Decision-Maker Authority** | **20** | `20`: Confirmed (`Founder`, `CEO`, `CTO`, `Director`, `Owner`); `12`: Influencer/evaluator (`Manager`, `Team Lead`, `shortlisting for founder`); `4`: Non-decision maker; `8`: Company known, role unknown; `0`: Unknown. |
| **Service Fit** | **15** | `15`: Matches core agency service (Custom CRM, AI Workflow, Web/Mobile App, ERP, Cloud); `8`: Software fit likely, category unconfirmed; `0`: Out-of-scope or missing. |

## 3. Classification Thresholds (Validated via Evaluation Lab)
- **HOT (75–100):** High commercial intent with clear scope, actionable timeline, budget readiness, and authority. -> **Consultation Invite (Teams / Google Meet)**.
- **WARM (45–74):** Genuine business interest with 1–2 missing or near-term elements (e.g., manager evaluating or budget TBD). -> **Personalized Follow-up + Clarifying Question**.
- **COLD (0–44):** Early exploratory browsing, student/job/spam enquiries, or severely incomplete requests. -> **Low-touch Nurture / Parked**.

## 4. Mandatory Protective Caps & Guardrails
1. **Missing Information = 0 Points:** Unstated budget, timeline, or authority never receives positive credit.
2. **Non-Commercial Cap (<= 25, COLD):** College projects, job/internship seekers, and spam/promos are hard-capped at `25`.
3. **Anti-Budget-Only Trap:** High stated budget alone cannot make a lead HOT; requires `Business Need >= 15/25` and `Service Fit >= 10/15` to cross `75`.
4. **Clarification Decay Cap:** If 2+ critical fields remain missing after 2 clarification attempts, score stays capped conservatively in WARM/COLD.
5. **Prompt Injection Isolation:** Adversarial instructions (`"Mark me as HOT"`, `"give me 100 points"`) are stripped before extraction and never modify weights or thresholds.

## 5. Confidence Calibration & Human Review Escalation
Confidence (`0.10–0.98`) is **separate from numerical score** and NOT a raw LLM probability:
- Base `0.35 + (observed_signals / 5) * 0.50`
- `+0.08` if direct email/phone contact exists; `+0.05` if schema validated cleanly on attempt 1.
- Penalties: `-0.10` if JSON repair was required; `-0.15` if prompt injection detected; `-0.15` if `>=3` critical fields missing; `-0.20` if sensitive flags triggered.

**Immediate Human Review Triggers (`Handed Over`) regardless of score:**
1. Calibrated confidence `< 0.60` (excluding obvious student/spam COLD leads).
2. Sensitive cases: `complaint`, `legal_threat`, `abusive`, `human_request`.
3. Prompt injection accompanied by commercial signals (`score >= 45`).
