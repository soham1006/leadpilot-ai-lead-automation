# LeadPilot — AI-Powered Lead Intelligence & Automation

> **"From first enquiry to qualified opportunity."**  
> Built for the **Prewise Digital — AI Engineer (AI Workflows)** evaluation assignment.

LeadPilot is a production-minded B2B SaaS lead automation platform implementing the full **CAPTURE → QUALIFY → STORE → SCORE → ACT** lifecycle across Instagram and Website enquiry channels, with deterministic scoring guardrails, cross-channel deduplication, webhook idempotency, human-in-the-loop escalation, and a 36-case reproducible evaluation harness.

---

## Key Features

- **Multi-Source Normalization (`CaptureService`):** Unifies Instagram webhooks (`dm`, `comment`, `lead_form`) and Website enquiry forms into one canonical `NormalizedLeadInput` schema.
- **Provider-Independent AI Qualification (`LLMService`):** Supports OpenAI, OpenAI-compatible, or Google Gemini APIs via environment variables, plus a transparent `deterministic_fallback` mode when no external API key is set. Every output is validated with Pydantic v2, retried, and repaired via `prompts/<version>/repair_system.txt`.
- **Explainable 100-Point Scoring (`ScoringService`):** Separates probabilistic text extraction from deterministic scoring (`Business Need 25`, `Budget 20`, `Timeline 20`, `Authority 20`, `Service Fit 15`), applies protective caps (non-commercial, anti-budget-only trap), and computes a separate calibrated heuristic confidence score.
- **Cross-Channel Deduplication & Idempotency (`DeduplicationService`, `WorkflowEngine`):** Resolves Instagram + Website submissions from the same lead using `(source, external_id)`, normalized email, normalized phone (last 10 digits), and IG handle—never merging solely on similar names. Replayed webhooks return `duplicate_skipped` without duplicate writes or messages.
- **Code-Enforced Status State Machine:** Validates every lifecycle transition (`New → Qualifying → Awaiting Information / Scored → Follow-up Sent / Handed Over / Nurturing → Closed / Opted-out / Failed`) in backend code, rejecting illegal transitions (`HTTP 422`).
- **Guardrails & Compliance (`GuardrailService`):** Blocks prompt-injection overrides, prevents invented pricing/availability, immediately escalates sensitive cases (complaints, legal threats, abuse, human requests) and low-confidence leads (`< 0.60`), enforces `MAX_FOLLOWUPS_PER_LEAD`, honors opt-outs permanently, and masks emails/phones in audit logs.
- **Reliability & Error Queue:** Persists failed runs to `FailedExecution` so operators can inspect stack context and safely retry recovery in the UI.
- **Reproducible Evaluation Lab:** Evaluates 36 labelled synthetic leads end-to-end across `v1` vs `v2` prompt variants with confusion matrix, per-class precision/recall/F1, Hot-lead recall, routing/dedup/idempotency/guardrail accuracy, latency, cost estimates, and honest failure analysis.

---

## Tech Stack & Justification

| Layer | Choice | Justification |
|---|---|---|
| **Backend** | Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2 | Strongly typed schema validation, clean dependency injection, async-ready REST API, ORM portability between SQLite and PostgreSQL/Supabase. |
| **Database** | SQLite (default local) / PostgreSQL-compatible | Zero-friction local reproducibility for evaluators with relational foreign keys, unique idempotency constraints, and `LeadIdentity` lookup table. |
| **AI Layer** | Custom provider-independent REST client (`httpx`) + deterministic fallback | Avoids vendor lock-in, works with OpenAI/Gemini via `.env`, and guarantees deterministic offline reproducibility when keys are absent. |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4, Framer Motion, Recharts, Lucide | Crisp enterprise SaaS interface with semantic accessible tables, live charts, reduced-motion support, and light/dark mode. |
| **Evaluation** | Pandas, scikit-learn, Pytest | Standard reproducible metrics (`confusion_matrix`, `classification_report`) and automated integration tests. |

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/routes.py          # REST API endpoints
│   │   ├── core/                  # Config, PII-masked logging, state machine
│   │   ├── database/session.py    # SQLAlchemy engine + transient DB retry
│   │   ├── models/lead.py         # Lead, LeadIdentity, WorkflowRun, FollowUpMessage, HumanReviewTask, FailedExecution, AuditLog
│   │   ├── schemas/               # Pydantic v2 ingestion, extraction, scoring, API contracts
│   │   └── services/              # Capture, Guardrail, LLM, Qualification, Dedup, CRM, Scoring, Routing, Action, WorkflowEngine
│   ├── tests/test_leadpilot.py    # 16 unit + integration tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/            # LeadDetailDrawer, Badges, Card, EmptyState
│   │   ├── layouts/AppLayout.tsx  # Persistent 8-item sidebar + top navbar
│   │   ├── pages/                 # Overview, Leads, Qualification, WorkflowRuns, HumanReview, EvaluationLab, ActivityLogs, Settings
│   │   ├── services/api.ts
│   │   └── types/api.ts
│   └── package.json
├── prompts/
│   ├── prompt_versions.json
│   ├── v1/                        # Baseline prompt pack
│   └── v2/                        # Hardened evidence-grounded prompt pack
├── evaluation/
│   ├── dataset.json               # 36 labelled synthetic leads across 7 categories
│   ├── run_evaluation.py          # Full end-to-end pipeline benchmark
│   ├── results.json / confusion_matrix.json / classification_report.json / comparison_report.json
│   └── failure_analysis.md
├── docs/
│   ├── architecture.md & workflow.mmd
│   ├── scoring-rubric.md
│   ├── mini-prd.md
│   ├── reflection.md
│   └── demo-script.md
├── .env.example
└── docker-compose.yml
```

---

## Setup & Local Execution

### 1. Environment Configuration
Copy `.env.example` to `.env` (optional—defaults work out of the box in `deterministic_fallback` mode):
```bash
cp .env.example .env
```
To enable a live LLM, set `LLM_PROVIDER=gemini` (or `openai`) and `LLM_API_KEY=...` in `.env`. Never hardcode secrets.

### 2. Backend Setup & Run (Windows PowerShell)
```powershell
uv venv backend\.venv
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt

$env:PYTHONPATH = "$(Get-Location)\backend;$(Get-Location)"
backend\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001
```
On startup, SQLite (`leadpilot.db`) is initialized automatically and seeded with clearly labelled synthetic demo leads if empty.

### 3. Frontend Setup & Run
```powershell
npm install --prefix frontend
npm run --prefix frontend dev
```
Open **http://localhost:5173**.

---

## Running Tests & Evaluation Harness

### Backend Tests (Pytest)
```powershell
backend\.venv\Scripts\pytest.exe backend\tests\test_leadpilot.py -v
```

### Frontend Production Build
```powershell
npm run --prefix frontend build
```

### End-to-End Evaluation Harness
```powershell
backend\.venv\Scripts\python.exe evaluation\run_evaluation.py
```

#### Measured Benchmark Summary (`deterministic_fallback` mode, 36 synthetic leads)
| Metric | Prompt v1 | Prompt v2 |
|---|---:|---:|
| Overall Accuracy | 94.4% | **97.2%** |
| Hot-Lead Recall | 90.9% | **100.0%** |
| Macro F1 | 93.6% | **96.8%** |
| Field Extraction Accuracy | 95.8% | **99.3%** |
| Routing Correctness | 91.7% | **97.2%** |
| Deduplication / Idempotency | 100.0% / 100.0% | **100.0% / 100.0%** |
| Guardrail Correctness | 97.2% | **100.0%** |
| Avg Latency / Lead | 5.42 ms | **5.63 ms** |

See [evaluation/failure_analysis.md](evaluation/failure_analysis.md) for the complete confusion matrix, per-class metrics, and root-cause analysis.

---

## Example Webhook Requests

### Instagram DM Webhook
```bash
curl -X POST http://localhost:8001/api/webhooks/instagram \
  -H "Content-Type: application/json" \
  -d '{
    "source": "instagram",
    "event_type": "dm",
    "external_id": "ig_1001",
    "name": "Rahul Sharma",
    "username": "rahul_business",
    "email": "rahul@example.in",
    "message": "Hi, I am the founder. We need a custom CRM solution for our company. Budget around 5 lakhs. Can we start this month?"
  }'
```

### Website Enquiry Form
```bash
curl -X POST http://localhost:8001/api/webhooks/website \
  -H "Content-Type: application/json" \
  -d '{
    "source": "website",
    "external_id": "web_2001",
    "full_name": "Priya Nair",
    "email": "priya@clinics.example",
    "company": "CareClinics",
    "service_required": "AI Workflow & Automation",
    "budget": "4.5L INR",
    "timeline": "This month",
    "message": "Operations Director here—looking to automate clinic triage and lead follow-ups."
  }'
```

---

## Assumptions, Limitations & Security
- **Simulated Integrations:** Real Instagram Meta API and SMTP/WhatsApp/Google Calendar integrations are intentionally simulated (`is_simulated=true`), as permitted by the brief, and clearly labelled throughout the UI and database records.
- **Calibrated Confidence:** Confidence is computed deterministically from signal completeness, contact availability, validation health, and adversarial/ambiguity penalties—never raw uncalibrated LLM probabilities.
- **Data Privacy:** All stored demo and evaluation records are strictly synthetic; emails, phones, and credential keys are masked in audit logs via `mask_pii_in_dict()`.

## AI-Assisted Development Disclosure
This project was engineered with AI coding assistance (Google Antigravity) used for scaffolding boilerplate, drafting modular FastAPI/React components, and iterating on test cases. Every architectural boundary, scoring rule, guardrail pattern, database constraint, test assertion, and evaluation metric was verified and executed end-to-end against real local tests and benchmarks.
