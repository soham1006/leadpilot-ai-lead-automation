# LeadPilot — AI-Powered Lead Qualification & Automation

**Prewise Digital | AI Engineer (AI Workflows) — Take-Home Assignment**

LeadPilot is a lead qualification and automation system that processes enquiries from Instagram-style and website-style channels.

It takes an incoming enquiry, extracts relevant business information, checks whether the lead already exists, assigns a priority and decides whether to send a follow-up or route the lead to a human.

The main idea behind this project is to use an LLM where language understanding is needed, while keeping important business decisions such as scoring, validation and routing under backend control.

---

## 1. Problem Statement

Businesses receive enquiries through multiple channels. Some enquiries represent immediate business opportunities, while others need more information, long-term nurturing or no action at all.

Handling these enquiries manually can lead to:

- Delayed responses to potential customers.
- Inconsistent lead qualification.
- Duplicate CRM records.
- Important enquiries being overlooked.
- Automated responses being sent to inappropriate or suspicious messages.

LeadPilot addresses this by bringing enquiries into one workflow and applying consistent qualification and routing rules.

## 2. What LeadPilot Does

The application follows the workflow:

**Capture → Qualify → Store → Score → Act**

| Stage | What happens |
|---|---|
| Capture | Accepts Instagram-style and website-style enquiries. |
| Qualify | Extracts business requirements and contact information using an LLM or deterministic fallback. |
| Store | Validates the extracted data and checks for existing leads. |
| Score | Calculates a lead score using a weighted business rubric. |
| Act | Sends a simulated follow-up, routes the lead for nurturing or creates a human-review task. |

The workflow also handles duplicate submissions, prompt injection attempts, incomplete information, opt-outs and execution failures.

## 3. Workflow Architecture

```mermaid
flowchart TD
    A[Instagram-style Payload] --> C[Capture Service]
    B[Website Enquiry Form] --> C

    C --> D[Normalize Input]
    D --> E[Pydantic Validation]
    E --> F[Workflow Engine]

    F --> G[Guardrail Checks]
    G -->|Sensitive or Unsafe| H[Human Review]
    G -->|Safe| I[LLM Qualification]

    I --> J[Structured Output Validation]
    J -->|Invalid| K[Retry and Repair]
    K --> I
    J -->|Valid| L[Deduplication]

    L -->|Duplicate| M[Skip Duplicate]
    L -->|New Lead| N[CRM / SQLite]

    N --> O[Deterministic Scoring]
    O --> P[Routing Service]

    P -->|HOT| Q[Priority Follow-up]
    P -->|WARM| R[Information / Nurturing]
    P -->|COLD| S[Low-priority Nurturing]
    P -->|Needs Review| H

    Q --> T[Audit Log]
    R --> T
    S --> T
    H --> T
    M --> T

    F -->|Execution Failure| U[Failed Execution Queue]
```

The LLM does not directly decide the final score. It extracts structured information, while the scoring and routing services apply backend rules.

For more details, see [`docs/architecture.md`](docs/architecture.md) and [`docs/workflow.mmd`](docs/workflow.mmd).

## 4. How Lead Qualification Works

### AI-based extraction

The qualification service extracts information such as:

- Business name and contact details.
- Business requirement.
- Budget and budget readiness.
- Expected timeline.
- Decision-maker information.
- Service fit.
- Missing or contradictory information.

The extracted response is validated against Pydantic schemas before being passed to the next stage.

If the output is invalid, the system can retry and use a repair prompt.

### Deterministic scoring

Scoring is handled in Python rather than asking the LLM to assign an arbitrary score.

The current 100-point rubric is:

| Factor | Maximum points |
|---|---:|
| Business need clarity | 25 |
| Budget readiness | 20 |
| Timeline urgency | 20 |
| Decision-maker authority | 20 |
| Service fit | 15 |
| **Total** | **100** |

The classification thresholds are:

| Classification | Score |
|---|---:|
| HOT | 75–100 |
| WARM | 45–74 |
| COLD | Below 45 |

Additional guardrails prevent a lead from becoming HOT just because it mentions a large budget. Non-commercial and out-of-scope enquiries are also treated conservatively.

Confidence is calculated separately from the lead score using information completeness, validation health and other reliability signals.

See [`docs/scoring-rubric.md`](docs/scoring-rubric.md) for the complete scoring rules.

## 5. Human Review and Guardrails

Not every enquiry should be handled automatically.

LeadPilot includes checks for:

- Prompt injection and attempts to manipulate the classification.
- Complaints, legal threats and abusive messages.
- Requests to speak with a human.
- Contradictory or insufficient information.
- Low-confidence qualification results.
- Opt-out requests.
- Unsafe or unsupported claims in outbound messages.

When a case requires human attention, the workflow creates a review task rather than continuing with an ordinary automated follow-up.

The system also limits repeated follow-ups and records workflow activity for later inspection.

## 6. Duplicate Detection and Reliability

The same person may contact a business through multiple channels or submit the same form more than once.

LeadPilot checks identity information using:

- Source and external event ID.
- Normalized email address.
- Normalized phone number.
- Instagram username.

Similar names alone are not sufficient to merge two leads.

Webhook idempotency prevents replayed events from creating duplicate CRM records or sending repeated follow-ups.

For execution failures, the system records failed executions so they can be inspected and retried through the application.

## 7. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| UI | Tailwind CSS, Framer Motion, Recharts, Lucide |
| Backend | Python, FastAPI |
| Validation | Pydantic v2 |
| Database | SQLite with SQLAlchemy |
| AI integration | Provider-independent HTTP client, Google Gemini and deterministic fallback |
| Testing | Pytest |
| Evaluation | Python evaluation harness, Pandas and scikit-learn |

### Why this stack?

FastAPI provides a straightforward way to expose ingestion and workflow APIs. Pydantic validates incoming and extracted data. SQLAlchemy keeps database operations separate from business logic.

SQLite makes the assignment easy to run locally without requiring an external database service.

The AI provider is configurable, so the application can use a supported LLM provider or deterministic fallback mode for reproducible testing.

## 8. Application Modules

The dashboard includes the following sections:

| Module | Purpose |
|---|---|
| Overview | Lead statistics and workflow health. |
| Leads | Browse and inspect CRM records. |
| Lead Qualification | Submit Instagram-style and website-style payloads. |
| Workflow Runs | Inspect individual workflow executions. |
| Human Review | Review cases that need manual intervention. |
| Evaluation Lab | View evaluation results and prompt comparisons. |
| Activity Logs | Inspect workflow and audit events. |
| Settings | View and configure application settings. |

## 9. Project Structure

```text
LeadPilot/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   └── types/
│   └── package.json
│
├── prompts/
│   ├── prompt_versions.json
│   ├── v1/
│   └── v2/
│
├── evaluation/
│   ├── dataset.json
│   ├── run_evaluation.py
│   ├── results.json
│   ├── confusion_matrix.json
│   ├── classification_report.json
│   ├── comparison_report.json
│   └── failure_analysis.md
│
├── docs/
│   ├── architecture.md
│   ├── workflow.mmd
│   ├── scoring-rubric.md
│   ├── mini-prd.md
│   ├── reflection.md
│   └── demo-script.md
│
├── .env.example
├── docker-compose.yml
└── README.md
```

## 10. Running the Project Locally

### Prerequisites

- Python 3.12 or compatible version supported by the project dependencies.
- Node.js and npm.
- Git.

### Clone the repository

```bash
git clone YOUR_PUBLIC_GITHUB_REPOSITORY_URL
cd leadpilot-ai-lead-automation
```

### Configure environment variables

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Configure the required variables in `.env`.

For live LLM qualification, configure the selected provider and its API key. Keep credentials out of source control.

The application also supports deterministic fallback mode for local testing without an external LLM API key.

### Start the backend

Install dependencies:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

From the project root, start the backend:

```powershell
$env:PYTHONPATH = "$(Get-Location)\backend;$(Get-Location)"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Backend API documentation:

`http://127.0.0.1:8001/docs`

### Start the frontend

Open another terminal:

```powershell
npm install --prefix frontend
npm run --prefix frontend dev
```

Open:

`http://localhost:5173`

The SQLite database is initialized by the backend. On an empty database, the application can seed synthetic demo records.

## 11. API Endpoints

The main ingestion endpoints are:

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/webhooks/instagram` | Instagram-style enquiry ingestion. |
| POST | `/api/webhooks/website` | Website enquiry ingestion. |

The backend also exposes APIs for leads, qualification, workflow runs, human review, evaluation and audit information.

The exact available routes and request schemas can be inspected through the FastAPI Swagger documentation at `/docs`.

### Example Instagram-style request

```json
{
  "source": "instagram",
  "event_type": "dm",
  "external_id": "ig_1001",
  "name": "Rahul Sharma",
  "username": "rahul_business",
  "email": "rahul@example.in",
  "message": "I am the founder of a logistics company. We need a custom CRM with a budget of 5 lakhs and want to start this month."
}
```

### Example website enquiry

```json
{
  "source": "website",
  "external_id": "web_2001",
  "full_name": "Priya Nair",
  "email": "priya@example.in",
  "company": "CareClinics",
  "service_required": "AI Workflow & Automation",
  "budget": "4.5L INR",
  "timeline": "This month",
  "message": "I manage operations at a clinic and want to automate enquiry handling and lead follow-ups."
}
```

These endpoints accept application payloads. The current project uses simulated Instagram and website submissions in its demo; it is not a live Meta Instagram integration.

## 12. Evaluation

Evaluation is an important part of this project because a workflow that appears to work on a few examples may still misclassify leads or mishandle edge cases.

LeadPilot includes a labelled dataset of 36 synthetic leads across seven categories:

- Clearly HOT leads.
- Clearly WARM leads.
- Clearly COLD leads.
- Ambiguous or incomplete enquiries.
- Duplicate and repeated submissions.
- Adversarial and sensitive messages.
- Noisy real-world style messages.

The evaluation harness runs the workflow against the dataset and compares two prompt versions using the same test cases.

### Metrics

The evaluation covers:

- Overall classification accuracy.
- Confusion matrix for HOT, WARM and COLD.
- Per-class precision, recall and F1.
- HOT-lead recall.
- Field extraction accuracy.
- Routing correctness.
- Duplicate handling and idempotency.
- Guardrail correctness.
- Processing latency and estimated cost.

### Benchmark results

The following figures are from the deterministic fallback evaluation run:

| Metric | Prompt v1 | Prompt v2 |
|---|---:|---:|
| Overall accuracy | 94.4% | **97.2%** |
| HOT-lead recall | 90.9% | **100.0%** |
| Macro F1 | 93.6% | **96.8%** |
| Field extraction accuracy | 95.8% | **99.3%** |
| Routing correctness | 91.7% | **97.2%** |
| Deduplication correctness | 100% | **100%** |
| Idempotency correctness | 100% | **100%** |
| Guardrail correctness | 97.2% | **100%** |
| Average latency per lead | 5.42 ms | 5.63 ms |

These are results from the deterministic fallback benchmark, not a claim of equivalent performance from live Gemini inference.

Prompt v2 performed better on this dataset, particularly on HOT-lead recall and guardrail handling. It was selected as the default prompt version.

The full results, confusion matrix and failure analysis are available under `evaluation/`.

### Run the evaluation

From the project root:

```powershell
backend\.venv\Scripts\python.exe evaluation\run_evaluation.py
```

## 13. Run Tests

Run the backend test suite:

```powershell
backend\.venv\Scripts\pytest.exe backend\tests\test_leadpilot.py -v
```

Build the frontend:

```powershell
npm run --prefix frontend build
```

The backend tests cover qualification, validation, scoring, deduplication, idempotency, prompt injection, opt-out handling, delivery failures and database recovery.

## 14. Assumptions and Limitations

Some integrations are intentionally simulated to keep the assignment reproducible without requiring external platform approvals or credentials.

**Instagram:** The application accepts Instagram-style webhook payloads through a backend endpoint. A live Meta Graph API integration, webhook subscription and signature verification would be needed for production use.

**Website:** The website form is represented through the application's simulator and webhook endpoint. A real deployed website would submit its form data to the public backend URL.

**Outbound communication:** Follow-up messages are recorded as simulated actions. Actual email, WhatsApp or Instagram message delivery requires the corresponding provider integration.

**Database:** SQLite is used for local execution. A production deployment would benefit from PostgreSQL and appropriate backup, migration and access-control practices.

**Evaluation:** The included benchmark uses synthetic data and deterministic fallback mode. Real-world performance would need to be measured on representative, consented business enquiries.

## 15. Security and Data Handling

The project includes:

- Environment variables for API credentials.
- PII masking in audit logs.
- Input validation before processing.
- Guardrails against prompt manipulation.
- Opt-out handling.
- Follow-up rate limits.
- Human escalation for sensitive cases.

The evaluation dataset and demonstration records use synthetic information.

## 16. AI-Assisted Development

AI coding assistance through Google Antigravity was used during development for initial scaffolding, implementation assistance and iteration on parts of the application.

I reviewed and tested the resulting implementation, worked through integration issues, checked the workflow behaviour using sample enquiries and adversarial inputs, and refined the application based on observed issues.

The final design separates language understanding from deterministic business logic. I focused on understanding the data flow, qualification decisions, failure handling, evaluation results and the trade-offs involved.

I am prepared to explain the implementation and the decisions made in each part of the workflow.

## 17. Future Improvements

Some improvements I would consider beyond the assignment scope:

- Connect the website endpoint to a deployed production form.
- Integrate Instagram using Meta's official APIs and webhook verification.
- Replace SQLite with PostgreSQL for production use.
- Add real email or WhatsApp delivery with provider-level delivery tracking.
- Introduce observability with tools such as Langfuse or LangSmith.
- Collect human-review outcomes and use them to improve qualification rules.
- Expand evaluation using real-world, consented and multilingual enquiries.

## 18. Assignment Deliverables

| Deliverable | Location |
|---|---|
| Source code | Repository root |
| Workflow diagram | `docs/architecture.md`, `docs/workflow.mmd` |
| Versioned prompt pack | `prompts/` |
| Scoring rubric | `docs/scoring-rubric.md` |
| Evaluation dataset and reports | `evaluation/` |
| Mini PRD | `docs/mini-prd.md` |
| Reflection | `docs/reflection.md` |
| Demo script | `docs/demo-script.md` |
| Demo video | https://www.loom.com/share/f151069f25224447bb314e01614c0b69 |

---

**Built as part of the Prewise Digital AI Engineer (AI Workflows) evaluation assignment.**