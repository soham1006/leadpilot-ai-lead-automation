import type {
  AuditLogEntry,
  EvaluationReportResponse,
  FailedExecution,
  HumanReviewTask,
  IngestionResponse,
  LeadDetail,
  LeadSummary,
  OverviewResponse,
  SystemSettings,
  WorkflowRun,
} from '../types/api';

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').trim().replace(/\/+$/, '');

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
  });

  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const errBody = await resp.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore non-json errors
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  getOverview: (params?: { source?: string; days?: number }) => {
    const qs = new URLSearchParams();
    if (params?.source && params.source !== 'all') qs.set('source', params.source);
    if (params?.days) qs.set('days', String(params.days));
    const query = qs.toString();
    return request<OverviewResponse>(`/dashboard/overview${query ? `?${query}` : ''}`);
  },

  listLeads: (params?: {
    search?: string;
    source?: string;
    score_category?: string;
    status?: string;
    sort_by?: string;
    sort_dir?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    Object.entries(params || {}).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    const query = qs.toString();
    return request<{ items: LeadSummary[]; total: number; page: number; page_size: number }>(
      `/leads${query ? `?${query}` : ''}`
    );
  },

  getLeadDetail: (leadId: string) => request<LeadDetail>(`/leads/${leadId}`),

  updateLeadStatus: (leadId: string, target_status: string, note?: string) =>
    request<{ id: string; status: string; opted_out: boolean }>(`/leads/${leadId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ target_status, note }),
    }),

  submitClarificationReply: (leadId: string, reply_message: string) =>
    request<IngestionResponse>(`/leads/${leadId}/clarify`, {
      method: 'POST',
      body: JSON.stringify({ reply_message }),
    }),

  optOutLead: (leadId: string) =>
    request<{ id: string; status: string; opted_out: boolean }>(`/leads/${leadId}/opt-out`, {
      method: 'POST',
    }),

  ingestInstagram: (payload: Record<string, unknown>, promptVersion?: string) =>
    request<IngestionResponse>(
      `/webhooks/instagram${promptVersion ? `?prompt_version=${encodeURIComponent(promptVersion)}` : ''}`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  ingestWebsite: (payload: Record<string, unknown>, promptVersion?: string) =>
    request<IngestionResponse>(
      `/webhooks/website${promptVersion ? `?prompt_version=${encodeURIComponent(promptVersion)}` : ''}`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  listWorkflows: (status?: string) =>
    request<WorkflowRun[]>(
      `/workflows${status && status !== 'all' ? `?status=${encodeURIComponent(status)}` : ''}`
    ),

  listReviews: (status?: string) =>
    request<HumanReviewTask[]>(
      `/reviews${status && status !== 'all' ? `?status=${encodeURIComponent(status)}` : ''}`
    ),

  decideReview: (
    reviewId: string,
    payload: {
      action: 'approve' | 'reject' | 'reassign';
      assigned_to?: string;
      notes?: string;
      override_category?: 'HOT' | 'WARM' | 'COLD' | null;
    }
  ) =>
    request<{ id: string; status: string; lead_status: string }>(`/reviews/${reviewId}/decide`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listFailures: () => request<FailedExecution[]>('/failures'),

  retryFailure: (failureId: string) =>
    request<IngestionResponse>(`/failures/${failureId}/retry`, { method: 'POST' }),

  dismissFailure: (failureId: string) =>
    request<{ id: string; resolution_status: string }>(`/failures/${failureId}/dismiss`, {
      method: 'POST',
    }),

  listAuditLogs: (params?: { event_type?: string; lead_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.event_type && params.event_type !== 'all') qs.set('event_type', params.event_type);
    if (params?.lead_id) qs.set('lead_id', params.lead_id);
    const query = qs.toString();
    return request<AuditLogEntry[]>(`/audit-logs${query ? `?${query}` : ''}`);
  },

  getEvaluationReport: () => request<EvaluationReportResponse>('/evaluation/report'),

  runEvaluation: () =>
    request<Record<string, unknown>>('/evaluation/run', { method: 'POST' }),

  getSettings: () => request<SystemSettings>('/settings'),

  updateSettings: (payload: Partial<SystemSettings>) =>
    request<SystemSettings>('/settings', { method: 'PUT', body: JSON.stringify(payload) }),

  getPrompts: () =>
    request<{ active_version: string; versions: Record<string, Record<string, unknown>> }>('/prompts'),
};
