import React, { useEffect, useState } from 'react';
import { CheckCircle2, Loader2, Save, Server } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { dashboardApi, getErrorMessage } from '../services/api';
import ErrorBanner from '../components/ErrorBanner';

export default function SettingsPage() {
  const { user, updateProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [targetRole, setTargetRole] = useState(user?.target_role || 'Software Engineer');
  const [focus, setFocus] = useState(
    user?.preferred_interview_focus || 'Technical & Behavioral Clarity'
  );
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');
  const [error, setError] = useState('');
  const [health, setHealth] = useState(null);

  useEffect(() => {
    dashboardApi
      .health()
      .then((res) => setHealth(res.data))
      .catch(() => {});
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    setSavedMsg('');
    setSaving(true);
    try {
      await updateProfile({
        full_name: fullName,
        target_role: targetRole,
        preferred_interview_focus: focus,
      });
      setSavedMsg('Profile preferences updated.');
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to update profile.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">Profile &amp; Settings</h2>
        <p className="mt-1 text-sm text-slate-500">
          Manage your interview coaching profile and inspect backend service health.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {savedMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <span>{savedMsg}</span>
        </div>
      )}

      <form
        onSubmit={handleSave}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <h3 className="text-base font-semibold text-slate-900">User Profile</h3>

        <div>
          <label className="block text-sm font-medium text-slate-700">Email</label>
          <input
            type="email"
            disabled
            value={user?.email || ''}
            className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm text-slate-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Full Name</label>
          <input
            type="text"
            required
            minLength={2}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Target Role</label>
          <input
            type="text"
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Interview Focus</label>
          <input
            type="text"
            value={focus}
            onChange={(e) => setFocus(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          Save Preferences
        </button>
      </form>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <Server className="h-4 w-4 text-indigo-600" />
          Backend Integration Status
        </h3>
        {health ? (
          <dl className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">API Status</dt>
              <dd className="mt-0.5 font-semibold text-emerald-700">{health.status.toUpperCase()}</dd>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">Database Backend</dt>
              <dd className="mt-0.5 font-semibold text-slate-900">{health.database_backend}</dd>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">OpenAI API Key</dt>
              <dd className="mt-0.5 font-semibold text-slate-900">
                {health.openai_configured ? 'Configured' : 'Not configured'}
              </dd>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <dt className="text-xs text-slate-500">Mock AI Mode</dt>
              <dd className="mt-0.5 font-semibold text-slate-900">
                {health.mock_ai_enabled ? 'Enabled (Dev Testing)' : 'Disabled'}
              </dd>
            </div>
          </dl>
        ) : (
          <p className="mt-3 text-sm text-slate-500">Unable to fetch backend status.</p>
        )}
      </div>
    </div>
  );
}
