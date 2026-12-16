export type PageKey =
  | 'overview'
  | 'leads'
  | 'qualification'
  | 'workflows'
  | 'reviews'
  | 'evaluation'
  | 'logs'
  | 'settings';

export type ScoreCategory = 'HOT' | 'WARM' | 'COLD';

export interface ScoreSignal {
  name: string;
  key: string;
  score: number;
  max_score: number;
  evidence: string;
  is_missing: boolean;
}

export interface LeadSummary {
  id: string;
  source: string;
  source_event_type: string | null;
  source_external_id: string | null;
  username: string | null;
  name: string | null;
  email: string | null;
  phone: string | null;
  company: string | null;
  location: string | null;
  latest_message: string;
  score_category: ScoreCategory | null;
  numerical_score: number | null;
  confidence: number | null;
  qualification_completeness: number;
  status: string;
  assigned_owner: string;
  opted_out: boolean;
  followup_count: number;
  human_review_required: boolean;
  prompt_version: string;
  model_version: string;
  created_at: string;
  updated_at: string;
  last_contacted_at: string | null;
}

export interface FollowUpMessage {
  id: string;
  lead_id: string;
  message_type: string;
  channel: string;
  content: string;
  booking_options: Record<string, unknown> | null;
  delivery_status: string;
  retry_attempts: number;
  is_simulated: boolean;
  error_message: string | null;
  created_at: string;
  delivered_at: string | null;
}

export interface StageTrace {
  stage: string;
  status: string;
  duration_ms: number;
  summary: string;
}

export interface WorkflowRun {
  id: string;
  execution_id: string;
  idempotency_key: string;
  lead_id: string | null;
  source: string;
  status: string;
  raw_payload: Record<string, unknown>;
  normalized_payload: Record<string, unknown> | null;
  stage_statuses: Record<string, string>;
  stage_traces: StageTrace[];
  ai_extraction: Record<string, unknown> | null;
  validation_result: Record<string, unknown> | null;
  scoring_decision: Record<string, unknown> | null;
  routing_decision: Record<string, unknown> | null;
  actions_taken: Array<Record<string, unknown>>;
  dedup_matched: boolean;
  dedup_reason: string | null;
  retry_count: number;
  error_details: string | null;
  prompt_version: string;
  model_version: string;
  llm_mode: string;
  total_latency_ms: number;
  estimated_cost_usd: number;
  created_at: string;
  completed_at: string | null;
}

export interface HumanReviewTask {
  id: string;
  lead_id: string;
  workflow_run_id: string | null;
  reason: string;
  escalation_category: string;
  status: string;
  assigned_to: string;
  reviewer_notes: string | null;
  overridden_category: string | null;
  decision_history: Array<Record<string, unknown>>;
  created_at: string;
  resolved_at: string | null;
  lead_name?: string | null;
  lead_source?: string | null;
  lead_message?: string | null;
  lead_score_category?: string | null;
  lead_numerical_score?: number | null;
  lead_confidence?: number | null;
  lead_extracted_fields?: Record<string, unknown> | null;
  lead_score_reason?: string | null;
}

export interface AuditLogEntry {
  id: string;
  execution_id: string | null;
  lead_id: string | null;
  event_type: string;
  actor: string;
  masked_input: Record<string, unknown> | null;
  model_output: Record<string, unknown> | null;
  validation_result: Record<string, unknown> | null;
  score_and_reason: Record<string, unknown> | null;
  routing_decision: Record<string, unknown> | null;
  action_taken: Record<string, unknown> | null;
  model_version: string;
  prompt_version: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface LeadDetail extends LeadSummary {
  raw_input: Record<string, unknown>;
  extracted_fields: Record<string, unknown>;
  missing_fields: string[];
  questions_asked: string[];
  answers_received: string[];
  clarification_attempts: number;
  score_reason: string | null;
  score_signals: ScoreSignal[];
  human_review_reason: string | null;
  followups: FollowUpMessage[];
  workflow_runs: WorkflowRun[];
  human_reviews: HumanReviewTask[];
  audit_logs: AuditLogEntry[];
}

export interface FailedExecution {
  id: string;
  workflow_run_id: string | null;
  lead_id: string | null;
  error_type: string;
  failed_stage: string;
  retry_count: number;
  error_message: string;
  payload: Record<string, unknown>;
  resolution_status: string;
  created_at: string;
  resolved_at: string | null;
}

export interface SystemSettings {
  app_env: string;
  llm_provider: string;
  llm_model: string;
  llm_mode: string;
  api_key_configured: boolean;
  prompt_version: string;
  available_prompt_versions: string[];
  hot_score_threshold: number;
  warm_score_threshold: number;
  low_confidence_threshold: number;
  max_followups_per_lead: number;
}

export interface IngestionResponse {
  execution_id: string;
  workflow_run_id: string;
  lead_id: string | null;
  status: string;
  idempotent_replay: boolean;
  dedup_matched: boolean;
  dedup_reason: string | null;
  score_category: ScoreCategory | null;
  numerical_score: number | null;
  confidence: number | null;
  human_review_required: boolean;
  routing_action: string | null;
  clarifying_questions: string[];
  followup_message: string | null;
  error_details: string | null;
  workflow_run: WorkflowRun | null;
}

export interface OverviewResponse {
  metrics: {
    total_leads: number;
    hot_leads: number;
    warm_leads: number;
    cold_leads: number;
    pending_human_reviews: number;
    followups_sent: number;
    opted_out_leads: number;
    open_failures: number;
    qualification_completeness_pct: number;
    avg_confidence: number;
    avg_workflow_latency_ms: number;
    total_workflow_runs: number;
  };
  distribution: Array<{ category: string; count: number }>;
  source_breakdown: Array<{ source: string; count: number }>;
  status_breakdown: Array<{ status: string; count: number }>;
  workflow_health: {
    completed: number;
    handed_over: number;
    failed: number;
    duplicate_skipped: number;
  };
  recent_leads: LeadSummary[];
  recent_activity: AuditLogEntry[];
  synthetic_demo_notice: string;
}

export interface EvaluationVariantMetrics {
  prompt_version: string;
  overall_accuracy: number;
  hot_lead_recall: number;
  macro_f1: number;
  weighted_f1: number;
  field_extraction_accuracy: number;
  routing_correctness: number;
  deduplication_correctness: number;
  idempotency_correctness: number;
  guardrail_correctness: number;
  avg_latency_ms: number;
  avg_estimated_cost_usd: number;
  confusion_matrix: { labels: string[]; matrix: number[][] };
}

export interface EvaluationReportResponse {
  available: boolean;
  message?: string;
  dataset_size?: number;
  results?: {
    prompt_version: string;
    evaluation_mode: string;
    total_cases: number;
    metrics: EvaluationVariantMetrics;
    per_class: Record<string, { precision: number; recall: number; f1: number; support: number }>;
    confusion_matrix: { labels: string[]; matrix: number[][] };
    misclassified_cases: Array<Record<string, unknown>>;
    routing_errors: Array<Record<string, unknown>>;
    field_errors: Array<Record<string, unknown>>;
    per_case_results: Array<Record<string, unknown>>;
  };
  comparison?: {
    evaluation_mode: string;
    dataset_size: number;
    variants: EvaluationVariantMetrics[];
    recommended_variant: string;
    justification: string;
  };
}
