import React, { useState } from 'react';
import {
  Activity,
  Bell,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  Menu,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import type { PageKey, SystemSettings } from '../types/api';

const NAV_ITEMS: Array<{ key: PageKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { key: 'overview', label: 'Overview', icon: LayoutDashboard },
  { key: 'leads', label: 'Leads', icon: Users },
  { key: 'qualification', label: 'Lead Qualification', icon: Sparkles },
  { key: 'workflows', label: 'Workflow Runs', icon: GitBranch },
  { key: 'reviews', label: 'Human Review', icon: UserCheck },
  { key: 'evaluation', label: 'Evaluation Lab', icon: FlaskConical },
  { key: 'logs', label: 'Activity Logs', icon: Activity },
  { key: 'settings', label: 'Settings', icon: Settings },
];

export function AppLayout({
  activePage,
  onNavigate,
  pendingReviewsCount,
  openFailuresCount,
  settings,
  globalSearch,
  onGlobalSearch,
  darkMode,
  onToggleDark,
  children,
}: {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  pendingReviewsCount: number;
  openFailuresCount: number;
  settings: SystemSettings | null;
  globalSearch: string;
  onGlobalSearch: (q: string) => void;
  darkMode: boolean;
  onToggleDark: () => void;
  children: React.ReactNode;
}) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const currentLabel = NAV_ITEMS.find((n) => n.key === activePage)?.label || 'Overview';
  const totalAlerts = pendingReviewsCount + openFailuresCount;

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (activePage !== 'leads') onNavigate('leads');
  };

  const SidebarContent = (
    <div className="flex h-full flex-col justify-between px-3 py-4">
      <div>
        <div className="flex items-center gap-2.5 px-3 pb-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
            <ShieldCheck className="h-4.5 w-4.5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-slate-900 dark:text-slate-100">LeadPilot</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">Prewise Digital</p>
          </div>
        </div>

        <nav aria-label="Primary" className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.key;
            const badge =
              item.key === 'reviews' && pendingReviewsCount > 0
                ? pendingReviewsCount
                : item.key === 'workflows' && openFailuresCount > 0
                ? openFailuresCount
                : null;

            return (
              <button
                key={item.key}
                type="button"
                aria-current={isActive ? 'page' : undefined}
                onClick={() => {
                  onNavigate(item.key);
                  setMobileNavOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-[13px] font-medium transition-colors ${
                  isActive
                    ? 'border-l-2 border-indigo-600 bg-indigo-50/90 text-indigo-700 dark:border-indigo-400 dark:bg-indigo-950/60 dark:text-indigo-300'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {item.label}
                </span>
                {badge !== null ? (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold tabular-nums ${
                      item.key === 'workflows'
                        ? 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300'
                        : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                    }`}
                  >
                    {badge}
                  </span>
                ) : null}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
        <p className="font-semibold text-slate-800 dark:text-slate-200">Pipeline Guardrails Active</p>
        <p className="mt-1">
          Prompt: <span className="mono font-medium">{settings?.prompt_version || 'v2'}</span> · Max follow-ups:{' '}
          <span className="tabular-nums font-medium">{settings?.max_followups_per_lead ?? 3}</span>
        </p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-[#0b0f17] dark:text-slate-100">
      <a
        href="#main-content"
        className="visually-hidden fixed left-3 top-3 z-50 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block dark:border-slate-800 dark:bg-slate-950">
        <div className="sticky top-0 h-screen">{SidebarContent}</div>
      </aside>

      {/* Mobile Drawer Sidebar */}
      {mobileNavOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/40"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 h-full w-64 border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950">
            <button
              type="button"
              onClick={() => setMobileNavOpen(false)}
              aria-label="Close navigation menu"
              className="absolute right-3 top-3 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <X className="h-4 w-4" />
            </button>
            {SidebarContent}
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-4 border-b border-slate-200 bg-white/90 px-4 backdrop-blur-sm sm:px-6 dark:border-slate-800 dark:bg-slate-950/90">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <span className="font-medium text-slate-700 dark:text-slate-300">LeadPilot</span>
              <span>/</span>
              <span className="font-semibold text-slate-900 dark:text-slate-100">{currentLabel}</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <form onSubmit={handleSearchSubmit} className="relative hidden md:block">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500 dark:text-slate-400" aria-hidden="true" />
              <label htmlFor="global-lead-search" className="visually-hidden">
                Search leads
              </label>
              <input
                id="global-lead-search"
                type="search"
                value={globalSearch}
                onChange={(e) => onGlobalSearch(e.target.value)}
                placeholder="Search leads, company, email..."
                className="w-60 rounded-lg border border-slate-200 bg-slate-100/80 py-1.5 pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-500 focus:bg-white focus:text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:placeholder:text-slate-400 dark:focus:bg-slate-800 dark:focus:text-slate-100"
              />
            </form>

            {/* Environment Indicator */}
            <span className="hidden items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 sm:inline-flex dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
              <span
                aria-hidden="true"
                className={`h-1.5 w-1.5 rounded-full ${
                  settings?.llm_mode === 'live_llm' ? 'bg-emerald-500' : 'bg-indigo-500'
                }`}
              />
              {settings?.app_env === 'production' ? 'PROD' : 'DEV'} ·{' '}
              {settings?.llm_mode === 'live_llm' ? 'Live LLM' : 'Fallback Mode'}
            </span>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                aria-label={`Notifications (${totalAlerts} items requiring attention)`}
                aria-expanded={notifOpen}
                onClick={() => setNotifOpen((v) => !v)}
                className="relative rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4" />
                {totalAlerts > 0 ? (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white tabular-nums">
                    {totalAlerts}
                  </span>
                ) : null}
              </button>
              {notifOpen ? (
                <div className="absolute right-0 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-lg dark:border-slate-800 dark:bg-slate-900">
                  <p className="font-semibold text-slate-900 dark:text-slate-100">Operational Alerts</p>
                  <div className="mt-2 space-y-2">
                    <button
                      type="button"
                      onClick={() => {
                        onNavigate('reviews');
                        setNotifOpen(false);
                      }}
                      className="flex w-full items-center justify-between rounded-lg bg-amber-50/80 px-2.5 py-2 text-left text-amber-900 hover:bg-amber-100 dark:bg-amber-950/50 dark:text-amber-200"
                    >
                      <span>Pending Human Reviews</span>
                      <span className="font-bold tabular-nums">{pendingReviewsCount}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        onNavigate('workflows');
                        setNotifOpen(false);
                      }}
                      className="flex w-full items-center justify-between rounded-lg bg-rose-50/80 px-2.5 py-2 text-left text-rose-900 hover:bg-rose-100 dark:bg-rose-950/50 dark:text-rose-200"
                    >
                      <span>Failed Workflow Queue</span>
                      <span className="font-bold tabular-nums">{openFailuresCount}</span>
                    </button>
                  </div>
                </div>
              ) : null}
            </div>

            {/* Dark Mode Toggle */}
            <button
              type="button"
              onClick={onToggleDark}
              aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* User Profile Pill */}
            <div className="hidden items-center gap-2 rounded-lg border border-slate-200 px-2.5 py-1 sm:flex dark:border-slate-800">
              <div className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-100 text-[10px] font-bold text-indigo-700 dark:bg-indigo-900 dark:text-indigo-200">
                PW
              </div>
              <span className="text-xs font-medium text-slate-700 dark:text-slate-300">Ops Lead</span>
            </div>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
