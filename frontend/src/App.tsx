import { useCallback, useEffect, useState } from 'react';
import { AnimatePresence, MotionConfig, motion } from 'framer-motion';
import { AppLayout } from './layouts/AppLayout';
import { LeadDetailDrawer } from './components/LeadDetailDrawer';
import { OverviewPage } from './pages/OverviewPage';
import { LeadsPage } from './pages/LeadsPage';
import { QualificationPage } from './pages/QualificationPage';
import { WorkflowRunsPage } from './pages/WorkflowRunsPage';
import { HumanReviewPage } from './pages/HumanReviewPage';
import { EvaluationLabPage } from './pages/EvaluationLabPage';
import { ActivityLogsPage } from './pages/ActivityLogsPage';
import { SettingsPage } from './pages/SettingsPage';
import { api } from './services/api';
import type { PageKey, SystemSettings } from './types/api';

export function App() {
  const [activePage, setActivePage] = useState<PageKey>('overview');
  const [selectedLeadId, setSelectedLeadId] = useState<string | null>(null);
  const [globalSearch, setGlobalSearch] = useState('');
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [pendingReviews, setPendingReviews] = useState(0);
  const [openFailures, setOpenFailures] = useState(0);
  const [refreshTick, setRefreshTick] = useState(0);
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return localStorage.getItem('leadpilot_theme') === 'dark';
  });

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('leadpilot_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('leadpilot_theme', 'light');
    }
  }, [darkMode]);

  const refreshChrome = useCallback(() => {
    api.getSettings().then(setSettings).catch(() => {});
    api
      .getOverview()
      .then((res) => {
        setPendingReviews(res.metrics.pending_human_reviews);
        setOpenFailures(res.metrics.open_failures);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshChrome();
  }, [refreshChrome, refreshTick]);

  const handleDataChanged = () => {
    setRefreshTick((t) => t + 1);
  };

  return (
    <MotionConfig reducedMotion="user">
      <AppLayout
        activePage={activePage}
        onNavigate={setActivePage}
        pendingReviewsCount={pendingReviews}
        openFailuresCount={openFailures}
        settings={settings}
        globalSearch={globalSearch}
        onGlobalSearch={setGlobalSearch}
        darkMode={darkMode}
        onToggleDark={() => setDarkMode((d) => !d)}
      >
        <AnimatePresence mode="wait">
          <motion.div
            key={`${activePage}-${refreshTick}`}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.14 }}
          >
            {activePage === 'overview' && (
              <OverviewPage onSelectLead={setSelectedLeadId} onNavigate={setActivePage} />
            )}
            {activePage === 'leads' && (
              <LeadsPage globalSearch={globalSearch} onSelectLead={setSelectedLeadId} />
            )}
            {activePage === 'qualification' && (
              <QualificationPage
                onSelectLead={setSelectedLeadId}
                onDataChanged={handleDataChanged}
              />
            )}
            {activePage === 'workflows' && (
              <WorkflowRunsPage
                onSelectLead={setSelectedLeadId}
                onDataChanged={handleDataChanged}
              />
            )}
            {activePage === 'reviews' && (
              <HumanReviewPage
                onSelectLead={setSelectedLeadId}
                onDataChanged={handleDataChanged}
              />
            )}
            {activePage === 'evaluation' && <EvaluationLabPage />}
            {activePage === 'logs' && <ActivityLogsPage onSelectLead={setSelectedLeadId} />}
            {activePage === 'settings' && <SettingsPage onSaved={handleDataChanged} />}
          </motion.div>
        </AnimatePresence>

        <LeadDetailDrawer
          leadId={selectedLeadId}
          onClose={() => setSelectedLeadId(null)}
          onUpdated={handleDataChanged}
        />
      </AppLayout>
    </MotionConfig>
  );
}

export default App;
