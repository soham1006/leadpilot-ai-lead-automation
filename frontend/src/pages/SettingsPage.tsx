import React, { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, Save } from 'lucide-react';
import { api } from '../services/api';
import type { SystemSettings } from '../types/api';
import { AlertBanner, Card, SkeletonBlock } from '../components/Badges';

export function SettingsPage({ onSaved }: { onSaved: () => void }) {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [promptsMeta, setPromptsMeta] = useState<Record<string, Record<string, unknown>>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getSettings(), api.getPrompts()])
      .then(([s, p]) => {
        setSettings(s);
        setPromptsMeta(p.versions || {});
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load settings'))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setSavedNotice(null);
    setError(null);
    try {
      const updated = await api.updateSettings({
        prompt_version: settings.prompt_version,
        llm_model: settings.llm_model,
        hot_score_threshold: settings.hot_score_threshold,
        warm_score_threshold: settings.warm_score_threshold,
        low_confidence_threshold: settings.low_confidence_threshold,
        max_followups_per_lead: settings.max_followups_per_lead,
      });
      setSettings(updated);
      setSavedNotice('Runtime configuration saved.');
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  if (loading || !settings) return <SkeletonBlock className="h-80" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
          Platform Settings & Prompt Governance
        </h1>
        <p className="mt-0.5 text-xs text-slate-500">
          Configure active prompt versions, deterministic scoring thresholds, and follow-up rate limits. API secrets remain server-side in environment variables.
        </p>
      </div>

      {error ? <AlertBanner title="Settings Error" message={error} /> : null}
      {savedNotice ? (
        <div role="status" className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          {savedNotice}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            LLM Provider & Guardrail Configuration
          </h2>
          <div className="mt-3 flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-900">
            <span className="inline-flex items-center gap-2 text-slate-700 dark:text-slate-300">
              <KeyRound className="h-4 w-4 text-indigo-500" aria-hidden="true" />
              Provider: <strong className="mono">{settings.llm_provider}</strong> ({settings.llm_mode})
            </span>
            <span className={settings.api_key_configured ? 'text-emerald-600 font-semibold' : 'text-slate-500'}>
              {settings.api_key_configured ? 'API Key Loaded (Env)' : 'No API Key (Fallback Active)'}
            </span>
          </div>

          <form onSubmit={handleSave} className="mt-4 space-y-3 text-xs">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="set-prompt" className="block font-medium text-slate-700 dark:text-slate-300">
                  Active Prompt Version
                </label>
                <select
                  id="set-prompt"
                  value={settings.prompt_version}
                  onChange={(e) => setSettings({ ...settings, prompt_version: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                >
                  {settings.available_prompt_versions.map((v) => (
                    <option key={v} value={v}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="set-model" className="block font-medium text-slate-700 dark:text-slate-300">
                  Configured Model Name
                </label>
                <input
                  id="set-model"
                  value={settings.llm_model}
                  onChange={(e) => setSettings({ ...settings, llm_model: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <div>
                <label htmlFor="set-hot" className="block font-medium text-slate-700 dark:text-slate-300">
                  HOT Threshold (0–100)
                </label>
                <input
                  id="set-hot"
                  type="number"
                  min={50}
                  max={95}
                  value={settings.hot_score_threshold}
                  onChange={(e) => setSettings({ ...settings, hot_score_threshold: Number(e.target.value) })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <div>
                <label htmlFor="set-warm" className="block font-medium text-slate-700 dark:text-slate-300">
                  WARM Threshold (0–100)
                </label>
                <input
                  id="set-warm"
                  type="number"
                  min={15}
                  max={74}
                  value={settings.warm_score_threshold}
                  onChange={(e) => setSettings({ ...settings, warm_score_threshold: Number(e.target.value) })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <div>
                <label htmlFor="set-conf" className="block font-medium text-slate-700 dark:text-slate-300">
                  Low-Confidence Review Threshold
                </label>
                <input
                  id="set-conf"
                  type="number"
                  step="0.05"
                  min={0.1}
                  max={0.95}
                  value={settings.low_confidence_threshold}
                  onChange={(e) =>
                    setSettings({ ...settings, low_confidence_threshold: Number(e.target.value) })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <div>
                <label htmlFor="set-max-fu" className="block font-medium text-slate-700 dark:text-slate-300">
                  Max Automated Follow-ups / Lead
                </label>
                <input
                  id="set-max-fu"
                  type="number"
                  min={1}
                  max={10}
                  value={settings.max_followups_per_lead}
                  onChange={(e) =>
                    setSettings({ ...settings, max_followups_per_lead: Number(e.target.value) })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              {saving ? 'Saving...' : 'Save Configuration'}
            </button>
          </form>
        </Card>

        <Card className="p-5 text-xs">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Versioned Prompt Registry
          </h2>
          <p className="mt-0.5 text-slate-500">Tracked in <span className="mono">prompts/prompt_versions.json</span></p>
          <div className="mt-4 space-y-3">
            {Object.entries(promptsMeta).map(([ver, meta]) => (
              <div
                key={ver}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-900/50"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900 dark:text-slate-100">
                    {ver}: {String(meta.name)}
                  </span>
                  {settings.prompt_version === ver ? (
                    <span className="rounded bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      ACTIVE
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{String(meta.description)}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
