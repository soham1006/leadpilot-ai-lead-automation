import { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Clock, RefreshCw, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { FailedExecution, WorkflowRun } from '../types/api';
import { AlertBanner, Card, EmptyState, SkeletonBlock, StatusBadge } from '../components/Badges';

const STAGE_ORDER = ['capture', 'qualify', 'deduplicate', 'store', 'score', 'route', 'act'];

export function WorkflowRunsPage({
  onSelectLead,
  onDataChanged,
}: {
  onSelectLead: (leadId: string) => void;
  onDataChanged: () => void;
}) {
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [failures, setFailures] = useState<FailedExecution[]>([]);
  const [selectedRun, setSelectedRun] = useState<WorkflowRun | null>(null);
  const [activeTab, setActiveTab] = useState<'runs' | 'failures'>('runs');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [wfData, failData] = await Promise.all([api.listWorkflows(), api.listFailures()]);
      setRuns(wfData);
      setFailures(failData);
      if (wfData.length > 0 && !selectedRun) setSelectedRun(wfData[0]);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load workflow executions');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleRetry = async (failureId: string) => {
    setRetryingId(failureId);
    try {
      await api.retryFailure(failureId);
      await loadAll();
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed');
    } finally {
      setRetryingId(null);
    }
  };

  const handleDismiss = async (failureId: string) => {
    await api.dismissFailure(failureId);
    await loadAll();
    onDataChanged();
  };

  if (loading && runs.length === 0) return <SkeletonBlock className="h-96" />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Workflow Orchestration & Error Queue
          </h1>
          <p className="mt-0.5 text-xs text-slate-500">
            Stage-level execution traces backed by persisted database workflow records.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setActiveTab('runs')}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              activeTab === 'runs'
                ? 'bg-indigo-600 text-white'
                : 'border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
            }`}
          >
            Workflow Runs ({runs.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('failures')}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              activeTab === 'failures'
                ? 'bg-rose-600 text-white'
                : 'border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
            }`}
          >
            Error Queue ({failures.filter((f) => f.resolution_status === 'open').length} open)
          </button>
        </div>
      </div>

      {error ? <AlertBanner title="Workflow Error" message={error} /> : null}

      {activeTab === 'failures' ? (
        failures.length === 0 ? (
          <EmptyState
            title="No failed executions"
            description="All workflow executions completed cleanly. You can simulate a delivery failure from Lead Qualification."
          />
        ) : (
          <div className="space-y-3">
            {failures.map((f) => (
              <Card key={f.id} className="p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <AlertCircle className="h-4 w-4 text-rose-500" aria-hidden="true" />
                      <span className="font-semibold text-slate-900 dark:text-slate-100">
                        {f.error_type} at stage "{f.failed_stage}"
                      </span>
                      <StatusBadge status={f.resolution_status} />
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{f.error_message}</p>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Retries: {f.retry_count} · {new Date(f.created_at).toLocaleString()}
                    </p>
                  </div>
                  {f.resolution_status === 'open' ? (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={retryingId === f.id}
                        onClick={() => handleRetry(f.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                      >
                        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                        {retryingId === f.id ? 'Retrying...' : 'Safe Retry'}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDismiss(f.id)}
                        className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
                      >
                        Dismiss
                      </button>
                    </div>
                  ) : null}
                </div>
              </Card>
            ))}
          </div>
        )
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Runs List */}
          <Card className="overflow-hidden lg:col-span-5">
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {runs.map((run) => {
                const isSelected = selectedRun?.id === run.id;
                return (
                  <button
                    key={run.id}
                    type="button"
                    onClick={() => setSelectedRun(run)}
                    className={`flex w-full items-start justify-between gap-3 px-4 py-3 text-left text-xs transition-colors ${
                      isSelected
                        ? 'bg-indigo-50/80 dark:bg-indigo-950/50'
                        : 'hover:bg-slate-50 dark:hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="mono font-semibold text-slate-900 dark:text-slate-100">
                        {run.execution_id}
                      </p>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {run.source} · prompt {run.prompt_version} · {run.total_latency_ms}ms
                      </p>
                      {run.dedup_matched ? (
                        <span className="mt-1 inline-block rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                          Dedup Merged
                        </span>
                      ) : null}
                    </div>
                    <StatusBadge status={run.status} />
                  </button>
                );
              })}
            </div>
          </Card>

          {/* Selected Run Stage Trace */}
          <Card className="p-5 lg:col-span-7">
            {!selectedRun ? (
              <p className="text-xs text-slate-500">Select a workflow run to inspect its trace.</p>
            ) : (
              <div className="space-y-5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                  <div>
                    <h2 className="mono text-sm font-semibold text-slate-900 dark:text-slate-100">
                      {selectedRun.execution_id}
                    </h2>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Idempotency key: <span className="mono">{selectedRun.idempotency_key}</span>
                    </p>
                  </div>
                  {selectedRun.lead_id ? (
                    <button
                      type="button"
                      onClick={() => onSelectLead(selectedRun.lead_id!)}
                      className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                    >
                      Inspect CRM Lead →
                    </button>
                  ) : null}
                </div>

                {/* Visual 7-Stage Pipeline */}
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-7">
                  {STAGE_ORDER.map((stage) => {
                    const st = selectedRun.stage_statuses?.[stage] || 'pending';
                    const color =
                      st === 'completed'
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300'
                        : st === 'retried'
                        ? 'border-indigo-200 bg-indigo-50 text-indigo-800 dark:border-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-300'
                        : st === 'handed_over'
                        ? 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-300'
                        : st === 'failed'
                        ? 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300'
                        : 'border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-slate-900';

                    return (
                      <div key={stage} className={`rounded-lg border p-2 text-center ${color}`}>
                        <div className="flex justify-center">
                          {st === 'failed' ? (
                            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : st === 'pending' ? (
                            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                        </div>
                        <p className="mt-1 font-semibold capitalize">{stage}</p>
                        <p className="text-[10px] opacity-80">{st}</p>
                      </div>
                    );
                  })}
                </div>

                {/* Stage Trace Logs */}
                <div className="space-y-2">
                  <h3 className="font-semibold text-slate-900 dark:text-slate-100">Stage Execution Details</h3>
                  {selectedRun.stage_traces.map((tr, i) => (
                    <div
                      key={i}
                      className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-900/50"
                    >
                      <div>
                        <span className="font-semibold capitalize text-slate-800 dark:text-slate-200">
                          {tr.stage}
                        </span>
                        <span className="ml-2 text-slate-600 dark:text-slate-400">{tr.summary}</span>
                      </div>
                      <span className="mono shrink-0 text-[11px] text-slate-400">{tr.duration_ms}ms</span>
                    </div>
                  ))}
                </div>

                {/* Structured JSON Snapshots */}
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div>
                    <h3 className="mb-1 font-semibold text-slate-700 dark:text-slate-300">
                      Normalized Input
                    </h3>
                    <pre className="mono max-h-48 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px] dark:border-slate-800 dark:bg-slate-900">
                      {JSON.stringify(selectedRun.normalized_payload, null, 2)}
                    </pre>
                  </div>
                  <div>
                    <h3 className="mb-1 font-semibold text-slate-700 dark:text-slate-300">
                      AI Extraction & Validation
                    </h3>
                    <pre className="mono max-h-48 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px] dark:border-slate-800 dark:bg-slate-900">
                      {JSON.stringify(
                        {
                          validation: selectedRun.validation_result,
                          extraction: selectedRun.ai_extraction,
                        },
                        null,
                        2
                      )}
                    </pre>
                  </div>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
