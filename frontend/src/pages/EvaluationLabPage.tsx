import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CheckCircle2, FlaskConical, Play, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { EvaluationReportResponse } from '../types/api';
import { AlertBanner, Card, SkeletonBlock } from '../components/Badges';

export function EvaluationLabPage() {
  const [report, setReport] = useState<EvaluationReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadReport = async () => {
    setLoading(true);
    try {
      const res = await api.getEvaluationReport();
      setReport(res);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load evaluation report');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReport();
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      await api.runEvaluation();
      await loadReport();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation run failed');
    } finally {
      setRunning(false);
    }
  };

  if (loading && !report) return <SkeletonBlock className="h-96" />;

  const v1 = report?.comparison?.variants.find((v) => v.prompt_version === 'v1');
  const v2 = report?.comparison?.variants.find((v) => v.prompt_version === 'v2');
  const res = report?.results;

  const comparisonChartData =
    v1 && v2
      ? [
          { metric: 'Accuracy', v1: Math.round(v1.overall_accuracy * 100), v2: Math.round(v2.overall_accuracy * 100) },
          { metric: 'Hot Recall', v1: Math.round(v1.hot_lead_recall * 100), v2: Math.round(v2.hot_lead_recall * 100) },
          { metric: 'Field Extr.', v1: Math.round(v1.field_extraction_accuracy * 100), v2: Math.round(v2.field_extraction_accuracy * 100) },
          { metric: 'Routing', v1: Math.round(v1.routing_correctness * 100), v2: Math.round(v2.routing_correctness * 100) },
          { metric: 'Guardrails', v1: Math.round(v1.guardrail_correctness * 100), v2: Math.round(v2.guardrail_correctness * 100) },
        ]
      : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Evaluation Lab
          </h1>
          <p className="mt-0.5 text-xs text-slate-500">
            End-to-end synthetic benchmark across {report?.dataset_size ?? 36} labelled leads comparing prompt v1 vs v2.
          </p>
        </div>

        <button
          type="button"
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          {running ? 'Running End-to-End Suite...' : 'Run Evaluation Harness'}
        </button>
      </div>

      {error ? <AlertBanner title="Evaluation Error" message={error} /> : null}

      {!report?.available || !res ? (
        <Card className="p-8 text-center text-xs text-slate-500">
          <FlaskConical className="mx-auto mb-2 h-7 w-7 text-indigo-500" aria-hidden="true" />
          No persisted evaluation run found. Click <strong>Run Evaluation Harness</strong> to execute all synthetic test cases.
        </Card>
      ) : (
        <>
          {/* Mode Disclosure Banner */}
          <div className="flex items-center justify-between rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-2.5 text-xs text-indigo-900 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
            <span className="inline-flex items-center gap-2 font-medium">
              <ShieldCheck className="h-4 w-4 text-indigo-600 dark:text-indigo-400" aria-hidden="true" />
              Evaluation Mode: <strong className="mono">{res.evaluation_mode}</strong> (
              {res.evaluation_mode === 'deterministic_fallback'
                ? 'Deterministic fallback baseline measured — no live external LLM API key configured'
                : 'Live external LLM evaluated'}
              )
            </span>
            <span className="tabular-nums font-semibold">{res.total_cases} Test Cases</span>
          </div>

          {/* Headline KPI Cards */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            {[
              ['Overall Accuracy', `${(res.metrics.overall_accuracy * 100).toFixed(1)}%`],
              ['Hot-Lead Recall', `${(res.metrics.hot_lead_recall * 100).toFixed(1)}%`],
              ['Field Extraction', `${(res.metrics.field_extraction_accuracy * 100).toFixed(1)}%`],
              ['Dedup & Idempotency', `${(res.metrics.deduplication_correctness * 100).toFixed(0)}% / ${(res.metrics.idempotency_correctness * 100).toFixed(0)}%`],
              ['Avg Latency / Lead', `${res.metrics.avg_latency_ms} ms`],
            ].map(([label, val]) => (
              <Card key={String(label)} className="p-4">
                <p className="text-[11px] font-medium text-slate-500">{label}</p>
                <p className="mt-1.5 text-xl font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                  {val}
                </p>
              </Card>
            ))}
          </div>

          {/* Prompt Comparison Chart + Confusion Matrix */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Prompt Variant Comparison (v1 vs v2)
              </h2>
              <p className="text-xs text-slate-500">{report.comparison?.justification}</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={comparisonChartData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                    <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="v1" name="Prompt v1" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="v2" name="Prompt v2" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Confusion Matrix (Prompt v2) & Per-Class Metrics
              </h2>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full border-collapse text-center text-xs">
                  <caption className="visually-hidden">Confusion matrix across Hot, Warm, Cold</caption>
                  <thead>
                    <tr className="text-[11px] text-slate-500">
                      <th scope="col" className="p-2 text-left">True \ Pred</th>
                      {res.confusion_matrix.labels.map((lbl) => (
                        <th scope="col" key={lbl} className="p-2 font-semibold">{lbl}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {res.confusion_matrix.matrix.map((row, rIdx) => (
                      <tr key={res.confusion_matrix.labels[rIdx]}>
                        <th scope="row" className="p-2 text-left font-semibold text-slate-700 dark:text-slate-300">
                          {res.confusion_matrix.labels[rIdx]}
                        </th>
                        {row.map((val, cIdx) => (
                          <td
                            key={cIdx}
                            className={`border border-slate-200 p-2.5 font-semibold tabular-nums dark:border-slate-800 ${
                              rIdx === cIdx
                                ? 'bg-indigo-50 text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200'
                                : val > 0
                                ? 'bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300'
                                : 'text-slate-400'
                            }`}
                          >
                            {val}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-[11px] text-slate-500 dark:border-slate-800">
                    <tr>
                      <th scope="col" className="py-1.5">Class</th>
                      <th scope="col" className="py-1.5">Precision</th>
                      <th scope="col" className="py-1.5">Recall</th>
                      <th scope="col" className="py-1.5">F1</th>
                      <th scope="col" className="py-1.5">Support</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                    {Object.entries(res.per_class).map(([cls, m]) => (
                      <tr key={cls}>
                        <td className="py-1.5 font-semibold">{cls}</td>
                        <td className="py-1.5">{(m.precision * 100).toFixed(1)}%</td>
                        <td className="py-1.5">{(m.recall * 100).toFixed(1)}%</td>
                        <td className="py-1.5">{(m.f1 * 100).toFixed(1)}%</td>
                        <td className="py-1.5">{m.support}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>

          {/* Failure Analysis & Misclassified Cases */}
          {res.misclassified_cases.length > 0 || res.routing_errors.length > 0 ? (
            <Card className="p-5 text-xs">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Failure Analysis ({res.misclassified_cases.length} misclassified, {res.routing_errors.length} routing mismatch)
              </h2>
              <div className="mt-3 space-y-2">
                {res.misclassified_cases.map((m) => (
                  <div
                    key={String(m.test_id)}
                    className="rounded-lg border border-amber-200 bg-amber-50/60 px-3 py-2 text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
                  >
                    <strong className="mono">{String(m.test_id)}</strong> ({String(m.category_label)}): expected{' '}
                    <strong>{String(m.ground_truth)}</strong>, predicted{' '}
                    <strong>{String(m.predicted)}</strong> (score={String(m.numerical_score)}). {String(m.score_reason)}
                  </div>
                ))}
              </div>
            </Card>
          ) : null}

          {/* Case-Level Drilldown */}
          <Card className="overflow-hidden">
            <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Synthetic Evaluation Cases ({res.per_case_results.length})
              </h2>
            </div>
            <div className="max-h-96 overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:bg-slate-900">
                  <tr>
                    <th scope="col" className="px-4 py-2.5">Test ID</th>
                    <th scope="col" className="px-4 py-2.5">Category</th>
                    <th scope="col" className="px-4 py-2.5">Ground Truth</th>
                    <th scope="col" className="px-4 py-2.5">Predicted</th>
                    <th scope="col" className="px-4 py-2.5">Routing</th>
                    <th scope="col" className="px-4 py-2.5">Guardrails</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {res.per_case_results.map((c) => {
                    const ok = Boolean(c.score_correct);
                    return (
                      <tr key={String(c.test_id)} className={!ok ? 'bg-rose-50/40 dark:bg-rose-950/20' : ''}>
                        <td className="mono px-4 py-2.5 font-semibold">{String(c.test_id)}</td>
                        <td className="px-4 py-2.5 text-slate-500">{String(c.category_label)}</td>
                        <td className="px-4 py-2.5 font-medium">{String(c.ground_truth)}</td>
                        <td className="px-4 py-2.5">
                          <span className={ok ? 'text-emerald-700 dark:text-emerald-400' : 'font-semibold text-rose-600'}>
                            {String(c.predicted)} ({String(c.numerical_score)})
                          </span>
                        </td>
                        <td className="px-4 py-2.5">
                          {c.routing_correct ? (
                            <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                              {String(c.predicted_routing)}
                            </span>
                          ) : (
                            <span className="text-rose-600">
                              {String(c.predicted_routing)} (exp {String(c.expected_routing)})
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-2.5">
                          {c.guardrail_correct ? 'Pass' : 'Mismatch'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
