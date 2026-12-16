import { useEffect, useState } from 'react';
import { AlertTriangle, Check, UserPlus, X } from 'lucide-react';
import { api } from '../services/api';
import type { HumanReviewTask } from '../types/api';
import {
  AlertBanner,
  Card,
  ConfidenceMeter,
  EmptyState,
  ScoreBadge,
  SkeletonBlock,
  SourceBadge,
  StatusBadge,
} from '../components/Badges';

export function HumanReviewPage({
  onSelectLead,
  onDataChanged,
}: {
  onSelectLead: (leadId: string) => void;
  onDataChanged: () => void;
}) {
  const [tasks, setTasks] = useState<HumanReviewTask[]>([]);
  const [filter, setFilter] = useState<'all' | 'pending' | 'approved' | 'rejected'>('all');
  const [notesByTask, setNotesByTask] = useState<Record<string, string>>({});
  const [overrideByTask, setOverrideByTask] = useState<Record<string, string>>({});
  const [assigneeByTask, setAssigneeByTask] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actingId, setActingId] = useState<string | null>(null);

  const loadTasks = async () => {
    setLoading(true);
    try {
      const data = await api.listReviews(filter);
      setTasks(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load review queue');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTasks();
  }, [filter]);

  const handleDecision = async (
    taskId: string,
    action: 'approve' | 'reject' | 'reassign'
  ) => {
    setActingId(taskId);
    try {
      const overrideVal = overrideByTask[taskId];
      await api.decideReview(taskId, {
        action,
        notes: notesByTask[taskId] || undefined,
        assigned_to: assigneeByTask[taskId] || undefined,
        override_category:
          overrideVal === 'HOT' || overrideVal === 'WARM' || overrideVal === 'COLD'
            ? overrideVal
            : null,
      });
      await loadTasks();
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to record decision');
    } finally {
      setActingId(null);
    }
  };

  if (loading && tasks.length === 0) return <SkeletonBlock className="h-80" />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Human-in-the-Loop Review Queue
          </h1>
          <p className="mt-0.5 text-xs text-slate-500">
            Escalated low-confidence leads, sensitive complaints/legal threats, prompt injections, and manual overrides.
          </p>
        </div>

        <div className="flex items-center gap-1.5 text-xs">
          {(['all', 'pending', 'approved', 'rejected'] as const).map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setFilter(st)}
              className={`rounded-lg px-3 py-1.5 font-medium capitalize ${
                filter === st
                  ? 'bg-indigo-600 text-white'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {error ? <AlertBanner title="Human Review Error" message={error} /> : null}

      {tasks.length === 0 ? (
        <EmptyState
          title="No human review tasks"
          description="Escalated leads (low confidence, complaints, legal threats, human requests) appear here automatically."
        />
      ) : (
        <div className="space-y-4">
          {tasks.map((task) => {
            const isPending = task.status === 'pending' || task.status === 'reassigned';
            return (
              <Card key={task.id} className="p-5 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3 dark:border-slate-800">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onSelectLead(task.lead_id)}
                        className="text-sm font-semibold text-slate-900 hover:text-indigo-600 dark:text-slate-100"
                      >
                        {task.lead_name || task.lead_id}
                      </button>
                      {task.lead_source ? <SourceBadge source={task.lead_source} /> : null}
                      {task.lead_score_category ? (
                        <ScoreBadge
                          category={task.lead_score_category}
                          score={task.lead_numerical_score}
                        />
                      ) : null}
                      <StatusBadge status={task.status} />
                    </div>
                    <p className="mt-1 flex items-center gap-1.5 text-amber-700 dark:text-amber-300">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>
                        <strong>Escalation ({task.escalation_category}):</strong> {task.reason}
                      </span>
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    {task.lead_confidence !== undefined && task.lead_confidence !== null ? (
                      <ConfidenceMeter value={task.lead_confidence} />
                    ) : null}
                    <span className="text-slate-400">Owner: {task.assigned_to}</span>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div>
                    <p className="font-semibold text-slate-700 dark:text-slate-300">Original Message</p>
                    <p className="mt-1 rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-800 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200">
                      {task.lead_message}
                    </p>
                    <p className="mt-2 text-[11px] text-slate-500">
                      <strong>Score Explanation:</strong> {task.lead_score_reason}
                    </p>
                  </div>

                  <div>
                    <p className="font-semibold text-slate-700 dark:text-slate-300">AI Extraction Snapshot</p>
                    <pre className="mono mt-1 max-h-32 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px] dark:border-slate-800 dark:bg-slate-900">
                      {JSON.stringify(
                        {
                          service: task.lead_extracted_fields?.service_requirement,
                          budget: task.lead_extracted_fields?.budget_text,
                          timeline: task.lead_extracted_fields?.project_timeline,
                          authority: task.lead_extracted_fields?.decision_maker_status,
                          sensitive_flags: task.lead_extracted_fields?.sensitive_flags,
                          injection_detected: task.lead_extracted_fields?.injection_detected,
                        },
                        null,
                        2
                      )}
                    </pre>
                  </div>
                </div>

                {isPending ? (
                  <div className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 lg:grid-cols-12 dark:border-slate-800">
                    <div className="lg:col-span-5">
                      <label htmlFor={`notes-${task.id}`} className="visually-hidden">
                        Reviewer notes
                      </label>
                      <input
                        id={`notes-${task.id}`}
                        type="text"
                        value={notesByTask[task.id] || ''}
                        onChange={(e) => setNotesByTask({ ...notesByTask, [task.id]: e.target.value })}
                        placeholder="Add human review notes or next steps..."
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                    </div>
                    <div className="lg:col-span-2">
                      <label htmlFor={`override-${task.id}`} className="visually-hidden">
                        Override classification
                      </label>
                      <select
                        id={`override-${task.id}`}
                        value={overrideByTask[task.id] || ''}
                        onChange={(e) => setOverrideByTask({ ...overrideByTask, [task.id]: e.target.value })}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                      >
                        <option value="">Keep Score</option>
                        <option value="HOT">Override: HOT</option>
                        <option value="WARM">Override: WARM</option>
                        <option value="COLD">Override: COLD</option>
                      </select>
                    </div>
                    <div className="lg:col-span-2">
                      <label htmlFor={`assign-${task.id}`} className="visually-hidden">
                        Reassign owner
                      </label>
                      <input
                        id={`assign-${task.id}`}
                        type="text"
                        value={assigneeByTask[task.id] || ''}
                        onChange={(e) => setAssigneeByTask({ ...assigneeByTask, [task.id]: e.target.value })}
                        placeholder="Owner (e.g. Account Exec)"
                        className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                    </div>
                    <div className="flex flex-wrap items-center justify-end gap-2 lg:col-span-3">
                      <button
                        type="button"
                        disabled={actingId === task.id}
                        onClick={() => handleDecision(task.id, 'approve')}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                        Approve
                      </button>
                      <button
                        type="button"
                        disabled={actingId === task.id}
                        onClick={() => handleDecision(task.id, 'reassign')}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
                      >
                        <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                        Assign
                      </button>
                      <button
                        type="button"
                        disabled={actingId === task.id}
                        onClick={() => handleDecision(task.id, 'reject')}
                        className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 font-medium text-white hover:bg-rose-700 disabled:opacity-50"
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                        Reject
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-3 border-t border-slate-100 pt-3 text-[11px] text-slate-500 dark:border-slate-800">
                    <strong>Decision Notes:</strong> {task.reviewer_notes || 'No notes provided.'}
                    {task.overridden_category ? ` · Overridden to ${task.overridden_category}` : ''}
                  </div>
                )}

                {task.decision_history?.length > 0 ? (
                  <div className="mt-2 space-y-1 text-[11px] text-slate-400">
                    {task.decision_history.map((h, i) => (
                      <div key={i}>
                        • {String(h.action)} by {String(h.actor)} ({new Date(String(h.timestamp)).toLocaleString()})
                      </div>
                    ))}
                  </div>
                ) : null}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
