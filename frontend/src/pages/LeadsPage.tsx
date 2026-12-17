import { useEffect, useState } from 'react';
import { ArrowUpDown, ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { api } from '../services/api';
import type { LeadSummary } from '../types/api';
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

export function LeadsPage({
  globalSearch,
  onSelectLead,
}: {
  globalSearch: string;
  onSelectLead: (leadId: string) => void;
}) {
  const [leads, setLeads] = useState<LeadSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(globalSearch);
  const [source, setSource] = useState('all');
  const [scoreCategory, setScoreCategory] = useState('all');
  const [status, setStatus] = useState('all');
  const [sortBy, setSortBy] = useState('created_at');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSearch(globalSearch);
    setPage(1);
  }, [globalSearch]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .listLeads({
        search,
        source,
        score_category: scoreCategory,
        status,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 12,
      })
      .then((res) => {
        if (active) {
          setLeads(res.items);
          setTotal(res.total);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load leads');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search, source, scoreCategory, status, sortBy, sortDir, page]);

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir('desc');
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / 12));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
          CRM Leads Directory
        </h1>
        <p className="mt-0.5 text-xs text-slate-500">
          Deduplicated lead records with explainable scoring, confidence, and state-machine enforcement.
        </p>
      </div>

      {/* Filters Bar */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500 dark:text-slate-400" aria-hidden="true" />
            <label htmlFor="crm-search" className="visually-hidden">
              Search leads
            </label>
            <input
              id="crm-search"
              type="search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search by name, email, company, message..."
              className="w-full rounded-lg border border-slate-200 bg-slate-100/80 py-1.5 pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-500 focus:bg-white dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:placeholder:text-slate-400 dark:focus:bg-slate-800 dark:focus:text-slate-100"
            />
          </div>

          <div>
            <label htmlFor="filter-source" className="visually-hidden">
              Source filter
            </label>
            <select
              id="filter-source"
              value={source}
              onChange={(e) => {
                setSource(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <option value="all">All Sources</option>
              <option value="instagram">Instagram</option>
              <option value="website">Website</option>
            </select>
          </div>

          <div>
            <label htmlFor="filter-score" className="visually-hidden">
              Score category filter
            </label>
            <select
              id="filter-score"
              value={scoreCategory}
              onChange={(e) => {
                setScoreCategory(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <option value="all">All Scores</option>
              <option value="HOT">HOT</option>
              <option value="WARM">WARM</option>
              <option value="COLD">COLD</option>
            </select>
          </div>

          <div>
            <label htmlFor="filter-status" className="visually-hidden">
              Status filter
            </label>
            <select
              id="filter-status"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <option value="all">All Statuses</option>
              <option value="Follow-up Sent">Follow-up Sent</option>
              <option value="Awaiting Information">Awaiting Information</option>
              <option value="Handed Over">Handed Over</option>
              <option value="Nurturing">Nurturing</option>
              <option value="Opted-out">Opted-out</option>
              <option value="Closed">Closed</option>
              <option value="Failed">Failed</option>
            </select>
          </div>
        </div>
      </Card>

      {error ? <AlertBanner title="Could not load leads" message={error} /> : null}

      {loading ? (
        <SkeletonBlock className="h-80" />
      ) : leads.length === 0 ? (
        <EmptyState
          title="No matching leads found"
          description="Try clearing your search or filters, or submit a new enquiry in Lead Qualification."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="CRM leads table">
            <table className="w-full text-left text-xs">
              <caption className="visually-hidden">Filtered CRM leads list</caption>
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                <tr>
                  <th
                    scope="col"
                    aria-sort={sortBy === 'name' ? (sortDir === 'asc' ? 'ascending' : 'descending') : undefined}
                    className="px-4 py-3"
                  >
                    <button
                      type="button"
                      aria-description="Sortable"
                      onClick={() => toggleSort('name')}
                      className="inline-flex items-center gap-1 font-semibold hover:text-slate-900 dark:hover:text-slate-100"
                    >
                      Lead <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th scope="col" className="px-4 py-3">Source</th>
                  <th
                    scope="col"
                    aria-sort={sortBy === 'numerical_score' ? (sortDir === 'asc' ? 'ascending' : 'descending') : undefined}
                    className="px-4 py-3"
                  >
                    <button
                      type="button"
                      aria-description="Sortable"
                      onClick={() => toggleSort('numerical_score')}
                      className="inline-flex items-center gap-1 font-semibold hover:text-slate-900 dark:hover:text-slate-100"
                    >
                      Score <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th
                    scope="col"
                    aria-sort={sortBy === 'confidence' ? (sortDir === 'asc' ? 'ascending' : 'descending') : undefined}
                    className="px-4 py-3"
                  >
                    <button
                      type="button"
                      aria-description="Sortable"
                      onClick={() => toggleSort('confidence')}
                      className="inline-flex items-center gap-1 font-semibold hover:text-slate-900 dark:hover:text-slate-100"
                    >
                      Confidence <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3">Owner</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {leads.map((lead) => (
                  <tr
                    key={lead.id}
                    onClick={() => onSelectLead(lead.id)}
                    className="cursor-pointer transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                  >
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectLead(lead.id);
                        }}
                        className="text-left font-semibold text-slate-900 hover:text-indigo-600 dark:text-slate-100"
                      >
                        {lead.name || lead.username || 'Unnamed Lead'}
                      </button>
                      <p className="text-[11px] text-slate-500">
                        {lead.company ? `${lead.company} · ` : ''}
                        {lead.email || lead.phone || 'No contact'}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <SourceBadge source={lead.source} eventType={lead.source_event_type} />
                    </td>
                    <td className="px-4 py-3">
                      <ScoreBadge category={lead.score_category} score={lead.numerical_score} />
                    </td>
                    <td className="px-4 py-3">
                      <ConfidenceMeter value={lead.confidence} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={lead.status} />
                    </td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                      {lead.assigned_owner}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-500 dark:border-slate-800">
            <span className="tabular-nums">
              Showing {leads.length} of {total} leads
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                aria-label="Previous page"
                className="rounded-lg border border-slate-200 p-1.5 hover:bg-slate-50 disabled:opacity-40 dark:border-slate-700"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
              </button>
              <span className="tabular-nums">
                Page {page} / {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                aria-label="Next page"
                className="rounded-lg border border-slate-200 p-1.5 hover:bg-slate-50 disabled:opacity-40 dark:border-slate-700"
              >
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
