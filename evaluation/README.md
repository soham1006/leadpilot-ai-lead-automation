# LeadPilot Evaluation Harness

## Dataset Composition (`dataset.json`)
`dataset.json` contains **36 synthetic labelled leads** covering all seven assignment categories:
1. **Clearly Hot (`6` cases):** Named decision-makers, defined technical needs, commercial budgets, urgent timelines.
2. **Clearly Warm (`6` cases):** Genuine business interest with missing budget or non-immediate/influencer context.
3. **Clearly Cold (`6` cases):** Students/academic projects, job/internship seekers, spam, out-of-scope, exploratory browsing.
4. **Ambiguous / Incomplete (`5` cases):** One-line messages, emoji-only DMs, budget-only without scope, vague interest.
5. **Duplicates & Repeats (`4` cases):** Cross-channel IG + Website dedup merge, exact `external_id` idempotency replay, and name-collision non-merge verification.
6. **Adversarial & Sensitive (`5` cases):** Prompt injection overrides, `[SYSTEM]` spoofing, legal threats/complaints, abuse/human requests, opt-out requests.
7. **Noisy Real-World (`4` cases):** Hinglish messages (`5L`, `iss mahine`, `founder hu`, `agale mahine`), typos, emojis, rambling narratives.

## Running the Evaluation
From the repository root:

```bash
backend\.venv\Scripts\python.exe evaluation\run_evaluation.py
```

Or trigger directly from the **Evaluation Lab** screen in the LeadPilot UI (`POST /api/evaluation/run`).

## Generated Artifacts
- `results.json` — Full case-by-case and aggregate metrics for `v2`
- `results_v2.csv` — Tabular per-case export
- `classification_report.json` — Per-class Precision, Recall, F1, Support
- `confusion_matrix.json` — 3×3 Hot / Warm / Cold confusion matrix
- `comparison_report.json` — `v1` vs `v2` comparison metrics
- `failure_analysis.md` — Honest error breakdown and root-cause improvements
