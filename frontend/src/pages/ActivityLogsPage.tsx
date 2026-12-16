import { useEffect, useState } from 'react';
import { Activity } from 'lucide-react';
import { api } from '../services/api';
import type { AuditLogEntry } from '../types/api';
import { AlertBanner, Card, EmptyState, SkeletonBlock } from '../components/Badges';

export function ActivityLogsPage({ onSelectLead }: { onSelectLead: (leadId: string) => void }) {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [eventType, setEventType] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .listAuditLogs({ event_type: eventType })
      .then((res) => {
        setLogs(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load audit logs'))
      .finally(() => setLoading(false));
  }, [eventType]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Audit & Activity Logs
          </h1>
          <p className="mt-0.5 text-xs text-slate-500">
            Immutable audit trail with PII-masked inputs, model outputs, scoring decisions, and state transitions.
          </p>
        </div>

        <select
          aria-label="Filter audit logs by event type"
          value={eventType}
          onChange={(e) => setEventType(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="all">All Event Types</option>
          <option value="workflow_completed">workflow_completed</option>
          <option value="status_transition">status_transition</option>
          <option value="human_review_decision">human_review_decision</option>
          <option value="idempotent_replay">idempotent_replay</option>
          <option value="workflow_failed">workflow_failed</option>
        </select>
      </div>

      {error ? <AlertBanner title="Audit Log Error" message={error} /> : null}

      {loading ? (
        <SkeletonBlock className="h-80" />
      ) : logs.length === 0 ? (
        <EmptyState title="No audit events" description="Run a workflow to generate audit records." />
      ) : (
        <div className="space-y-2.5">
          {logs.map((log) => (
            <Card key={log.id} className="p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Activity className="h-3.5 w-3.5 text-indigo-500" aria-hidden="true" />
                  <span className="mono font-semibold text-slate-900 dark:text-slate-100">
                    {log.event_type}
                  </span>
                  <span className="text-slate-400">by {log.actor}</span>
                  {log.lead_id ? (
                    <button
                      type="button"
                      onClick={() => onSelectLead(log.lead_id!)}
                      className="mono text-indigo-600 hover:underline dark:text-indigo-400"
                    >
                      {log.lead_id}
                    </button>
                  ) : null}
                </div>
                <span className="mono text-[11px] text-slate-400">
                  {log.prompt_version} · {log.model_version} · {new Date(log.created_at).toLocaleString()}
                </span>
              </div>

              {(log.score_and_reason || log.details) && (
                <pre className="mono mt-2 max-h-28 overflow-auto rounded-lg bg-slate-50 p-2 text-[11px] text-slate-700 dark:bg-slate-900 dark:text-slate-300">
                  {JSON.stringify(
                    {
                      masked_input_preview: log.masked_input
                        ? {
                            email: log.masked_input.email,
                            phone: log.masked_input.phone,
                            source: log.masked_input.source,
                          }
                        : undefined,
                      score_and_reason: log.score_and_reason,
                      routing: log.routing_decision,
                      details: Object.keys(log.details || {}).length ? log.details : undefined,
                    },
                    null,
                    2
                  )}
                </pre>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
