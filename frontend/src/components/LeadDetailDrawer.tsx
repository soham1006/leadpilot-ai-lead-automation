import React, { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  AlertTriangle,
  Ban,
  Building2,
  CheckCircle2,
  Clock,
  Mail,
  MapPin,
  MessageSquare,
  Phone,
  Send,
  ShieldCheck,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import type { LeadDetail } from '../types/api';
import { ConfidenceMeter, ScoreBadge, SourceBadge, StatusBadge } from './Badges';

const ALL_STATUSES = [
  'New',
  'Qualifying',
  'Awaiting Information',
  'Scored',
  'Follow-up Sent',
  'Handed Over',
  'Nurturing',
  'Closed',
  'Opted-out',
  'Failed',
];

export function LeadDetailDrawer({
  leadId,
  onClose,
  onUpdated,
}: {
  leadId: string | null;
  onClose: () => void;
  onUpdated: () => void;
}) {
  const [lead, setLead] = useState<LeadDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [replyText, setReplyText] = useState('');
  const [submittingReply, setSubmittingReply] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  const fetchLead = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getLeadDetail(id);
      setLead(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load lead details');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (leadId) {
      fetchLead(leadId);
      setStatusError(null);
      setStatusNote(null);
    } else {
      setLead(null);
    }
  }, [leadId]);

  useEffect(() => {
    if (!leadId) return;
    closeBtnRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [leadId, onClose]);

  const handleStatusChange = async (target: string) => {
    if (!lead) return;
    setStatusError(null);
    setStatusNote(null);
    try {
      await api.updateLeadStatus(lead.id, target, 'Manual operator update');
      setStatusNote(`Status transitioned to "${target}".`);
      await fetchLead(lead.id);
      onUpdated();
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : 'Invalid status transition');
    }
  };

  const handleClarify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lead || !replyText.trim()) return;
    setSubmittingReply(true);
    setStatusError(null);
    try {
      await api.submitClarificationReply(lead.id, replyText.trim());
      setReplyText('');
      setStatusNote('Lead clarification processed and score updated.');
      await fetchLead(lead.id);
      onUpdated();
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : 'Failed to process reply');
    } finally {
      setSubmittingReply(false);
    }
  };

  const handleOptOut = async () => {
    if (!lead) return;
    setStatusError(null);
    try {
      await api.optOutLead(lead.id);
      setStatusNote('Lead marked Opted-out. Automated messages permanently blocked.');
      await fetchLead(lead.id);
      onUpdated();
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : 'Opt-out failed');
    }
  };

  return (
    <AnimatePresence>
      {leadId ? (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/35 backdrop-blur-[1px]"
            aria-hidden="true"
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="lead-drawer-title"
            initial={{ x: 48, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 48, opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="relative z-10 flex h-full w-full max-w-2xl flex-col border-l border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-950"
          >
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4 dark:border-slate-800">
              <div>
                <h2 id="lead-drawer-title" className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  {lead?.name || lead?.username || 'Lead Intelligence Detail'}
                </h2>
                {lead ? (
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <SourceBadge source={lead.source} eventType={lead.source_event_type} />
                    <ScoreBadge category={lead.score_category} score={lead.numerical_score} />
                    <StatusBadge status={lead.status} />
                  </div>
                ) : null}
              </div>
              <button
                ref={closeBtnRef}
                type="button"
                onClick={onClose}
                aria-label="Close lead details"
                className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:hover:bg-slate-800 dark:hover:text-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 space-y-6 overflow-y-auto p-6">
              {loading ? (
                <div className="space-y-3">
                  <div className="h-20 animate-pulse rounded-lg bg-slate-100 dark:bg-slate-900" />
                  <div className="h-40 animate-pulse rounded-lg bg-slate-100 dark:bg-slate-900" />
                </div>
              ) : error ? (
                <p className="text-sm text-rose-600">{error}</p>
              ) : lead ? (
                <>
                  {statusError ? (
                    <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                      {statusError}
                    </div>
                  ) : null}
                  {statusNote ? (
                    <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300">
                      {statusNote}
                    </div>
                  ) : null}

                  {/* Contact & Metadata */}
                  <section className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs sm:grid-cols-2 dark:border-slate-800 dark:bg-slate-900/50">
                    <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300">
                      <Mail className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      <span>{lead.email || 'No email provided'}</span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300">
                      <Phone className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      <span>{lead.phone || 'No phone provided'}</span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300">
                      <Building2 className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      <span>{lead.company || 'Company unknown'}</span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300">
                      <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      <span>{lead.location || 'Location unknown'}</span>
                    </div>
                    <div className="col-span-full flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-2.5 dark:border-slate-800">
                      <span className="text-slate-500">
                        Owner: <strong className="text-slate-800 dark:text-slate-200">{lead.assigned_owner}</strong>
                      </span>
                      <span className="mono text-[11px] text-slate-500">
                        prompt={lead.prompt_version} · {lead.model_version}
                      </span>
                    </div>
                  </section>

                  {/* Original Enquiry */}
                  <section>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Original Enquiry
                    </h3>
                    <div className="mt-2 rounded-xl border border-slate-200 bg-white p-3.5 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200">
                      {lead.latest_message}
                    </div>
                  </section>

                  {/* Explainable Scoring Breakdown */}
                  <section className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                          Explainable Scoring Breakdown
                        </h3>
                        <p className="mt-0.5 text-xs text-slate-500">{lead.score_reason}</p>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <span className="block text-[11px] uppercase tracking-wider text-slate-400">
                            Confidence
                          </span>
                          <ConfidenceMeter value={lead.confidence} />
                        </div>
                      </div>
                    </div>

                    {lead.human_review_required ? (
                      <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>
                          <strong>Human Review Flagged:</strong> {lead.human_review_reason}
                        </span>
                      </div>
                    ) : null}

                    <div className="mt-4 space-y-2.5">
                      {lead.score_signals.map((sig) => {
                        const pct = Math.round((sig.score / sig.max_score) * 100);
                        return (
                          <div key={sig.key} className="space-y-1">
                            <div className="flex items-center justify-between text-xs">
                              <span className="font-medium text-slate-700 dark:text-slate-300">{sig.name}</span>
                              <span className="mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                                {sig.score} / {sig.max_score}
                              </span>
                            </div>
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                              <div
                                className="h-full rounded-full bg-indigo-600 dark:bg-indigo-400"
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                            <p className="text-[11px] text-slate-500">{sig.evidence}</p>
                          </div>
                        );
                      })}
                    </div>
                  </section>

                  {/* Extracted Qualification Data */}
                  <section className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        AI Extracted Qualification
                      </h3>
                      <span className="text-xs font-medium text-indigo-600 dark:text-indigo-400">
                        {Math.round(lead.qualification_completeness * 100)}% Complete
                      </span>
                    </div>
                    <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-xs">
                      {[
                        ['Service Fit', lead.extracted_fields?.service_requirement],
                        ['Budget', lead.extracted_fields?.budget_text || lead.extracted_fields?.budget_amount],
                        ['Timeline', lead.extracted_fields?.project_timeline],
                        ['Urgency', lead.extracted_fields?.timeline_urgency],
                        ['Decision Maker', lead.extracted_fields?.decision_maker_status],
                        ['Authority Role', lead.extracted_fields?.decision_making_authority],
                        ['Language', lead.extracted_fields?.language_detected],
                        ['Injection Detected', lead.extracted_fields?.injection_detected ? 'YES (Blocked)' : 'No'],
                      ].map(([label, val]) => (
                        <div key={String(label)}>
                          <dt className="text-slate-400">{String(label)}</dt>
                          <dd className="font-medium text-slate-800 dark:text-slate-200">
                            {val !== null && val !== undefined && val !== '' ? String(val) : '— (null)'}
                          </dd>
                        </div>
                      ))}
                    </dl>
                    {lead.missing_fields?.length > 0 ? (
                      <div className="mt-3 border-t border-slate-100 pt-2.5 text-xs dark:border-slate-800">
                        <span className="text-slate-500">Missing critical info: </span>
                        <span className="font-medium text-amber-700 dark:text-amber-400">
                          {lead.missing_fields.join(', ')}
                        </span>
                      </div>
                    ) : null}
                  </section>

                  {/* Clarifying Questions & Reply Simulation */}
                  {!lead.opted_out ? (
                    <section className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        Clarification Loop ({lead.clarification_attempts} attempt{lead.clarification_attempts === 1 ? '' : 's'})
                      </h3>
                      {lead.questions_asked?.length > 0 ? (
                        <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-600 dark:text-slate-300">
                          {lead.questions_asked.map((q, i) => (
                            <li key={i}>{q}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="mt-1 text-xs text-slate-500">No outstanding clarifying questions.</p>
                      )}
                      <form onSubmit={handleClarify} className="mt-3 flex gap-2">
                        <label htmlFor="clarify-input" className="visually-hidden">
                          Simulate lead reply
                        </label>
                        <input
                          id="clarify-input"
                          type="text"
                          value={replyText}
                          onChange={(e) => setReplyText(e.target.value)}
                          placeholder="Simulate lead reply (e.g. Budget is 5L, I'm the founder, start this month)..."
                          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                        />
                        <button
                          type="submit"
                          disabled={submittingReply || !replyText.trim()}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                        >
                          <Send className="h-3.5 w-3.5" aria-hidden="true" />
                          {submittingReply ? 'Updating...' : 'Simulate Reply'}
                        </button>
                      </form>
                    </section>
                  ) : null}

                  {/* Automated Follow-up Messages */}
                  <section>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Automated Follow-ups ({lead.followup_count})
                    </h3>
                    {lead.followups.length === 0 ? (
                      <p className="mt-2 text-xs text-slate-500">No outbound messages sent.</p>
                    ) : (
                      <div className="mt-2 space-y-2">
                        {lead.followups.map((m) => (
                          <div
                            key={m.id}
                            className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/50"
                          >
                            <div className="flex items-center justify-between">
                              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800 dark:text-slate-200">
                                <MessageSquare className="h-3.5 w-3.5 text-indigo-500" aria-hidden="true" />
                                {m.message_type} via {m.channel}
                              </span>
                              <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                                {m.is_simulated ? `SIMULATED · ${m.delivery_status}` : m.delivery_status}
                              </span>
                            </div>
                            <p className="mt-2 text-slate-700 dark:text-slate-300">{m.content}</p>
                            {m.booking_options ? (
                              <p className="mt-1.5 text-[11px] text-indigo-600 dark:text-indigo-400">
                                Booking options: {(m.booking_options.platforms as string[])?.join(' / ')}
                              </p>
                            ) : null}
                          </div>
                        ))}
                      </div>
                    )}
                  </section>

                  {/* State Machine & Compliance Controls */}
                  <section className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                    <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                      Lifecycle State Machine Controls
                    </h3>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <label htmlFor="status-select" className="text-xs text-slate-500">
                        Transition to:
                      </label>
                      <select
                        id="status-select"
                        value={lead.status}
                        onChange={(e) => handleStatusChange(e.target.value)}
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                      >
                        {ALL_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                      {!lead.opted_out ? (
                        <button
                          type="button"
                          onClick={handleOptOut}
                          className="ml-auto inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300"
                        >
                          <Ban className="h-3.5 w-3.5" aria-hidden="true" />
                          Enforce Opt-Out
                        </button>
                      ) : (
                        <span className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                          <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                          Opt-out Active
                        </span>
                      )}
                    </div>
                  </section>

                  {/* Audit Timeline */}
                  <section>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Activity & Audit History
                    </h3>
                    <div className="mt-2 space-y-2">
                      {lead.audit_logs.slice(0, 8).map((log) => (
                        <div
                          key={log.id}
                          className="flex items-start justify-between gap-3 rounded-lg border border-slate-100 px-3 py-2 text-xs dark:border-slate-800"
                        >
                          <div className="flex items-start gap-2">
                            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-500" aria-hidden="true" />
                            <div>
                              <span className="font-medium text-slate-800 dark:text-slate-200">{log.event_type}</span>
                              <span className="ml-2 text-slate-400">by {log.actor}</span>
                            </div>
                          </div>
                          <span className="inline-flex shrink-0 items-center gap-1 text-[11px] text-slate-400">
                            <Clock className="h-3 w-3" aria-hidden="true" />
                            {new Date(log.created_at).toLocaleTimeString()}
                          </span>
                        </div>
                      ))}
                    </div>
                  </section>
                </>
              ) : null}
            </div>
          </motion.aside>
        </div>
      ) : null}
    </AnimatePresence>
  );
}
