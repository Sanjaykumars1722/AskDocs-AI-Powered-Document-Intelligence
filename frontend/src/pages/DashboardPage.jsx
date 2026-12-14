import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  FileText,
  Gauge,
  MessageSquare,
  Mic,
  Sparkles,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { dashboardApi, getErrorMessage } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import StatCard from '../components/StatCard';
import LoadingSpinner from '../components/LoadingSpinner';
import ErrorBanner from '../components/ErrorBanner';

export default function DashboardPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await dashboardApi.stats();
        if (active) setStats(res.data);
      } catch (err) {
        if (active) setError(getErrorMessage(err, 'Failed to load dashboard overview.'));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <LoadingSpinner label="Loading workspace analytics..." />;

  const status = stats?.system_status || {};

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Welcome back, {user?.full_name?.split(' ')[0] || 'there'}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Your RAG document intelligence and interview readiness workspace.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
              status.openai_configured
                ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                : status.mock_ai_enabled
                ? 'bg-amber-50 text-amber-800 ring-1 ring-amber-200'
                : 'bg-rose-50 text-rose-700 ring-1 ring-rose-200'
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {status.openai_configured
              ? 'OpenAI API Active'
              : status.mock_ai_enabled
              ? 'Mock AI Mode (Dev)'
              : 'OpenAI Key Missing'}
          </span>

          <Link
            to="/chat"
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700"
          >
            Ask Documents
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            to="/interview"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            New Interview
            <Mic className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Indexed Documents"
          value={stats?.total_documents ?? 0}
          subtitle={`${stats?.total_chunks ?? 0} vector chunks in FAISS`}
          icon={FileText}
          accent="indigo"
        />
        <StatCard
          title="RAG Questions Asked"
          value={stats?.total_questions_asked ?? 0}
          subtitle={`Across ${stats?.total_conversations ?? 0} conversation(s)`}
          icon={MessageSquare}
          accent="sky"
        />
        <StatCard
          title="Interview Sessions"
          value={stats?.total_interviews ?? 0}
          subtitle={`Avg pace: ${stats?.average_wpm ?? 0} WPM`}
          icon={Mic}
          accent="amber"
        />
        <StatCard
          title="Avg Fluency Score"
          value={`${stats?.average_fluency_score ?? 0}`}
          subtitle={`Overall readiness: ${stats?.average_overall_score ?? 0}/100`}
          icon={Gauge}
          accent="emerald"
        />
      </div>

      {/* Chart + Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">Interview Performance Trend</h3>
              <p className="text-xs text-slate-500">Fluency score and speaking pace across recent sessions</p>
            </div>
            <Activity className="h-5 w-5 text-indigo-500" />
          </div>

          {stats?.interview_trend?.length ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={stats.interview_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} stroke="#64748b" />
                  <YAxis tick={{ fontSize: 12 }} stroke="#64748b" />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="fluency_score"
                    name="Fluency Score"
                    stroke="#4f46e5"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="words_per_minute"
                    name="WPM"
                    stroke="#10b981"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-56 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50 text-center">
              <Mic className="h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-600">No interview sessions yet</p>
              <p className="text-xs text-slate-400">Complete an assessment in Interview Lab to plot your progress.</p>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-900">Recent Documents</h3>
            <Link to="/documents" className="text-xs font-semibold text-indigo-600 hover:underline">
              Manage all
            </Link>
          </div>
          {stats?.recent_documents?.length ? (
            <ul className="space-y-3">
              {stats.recent_documents.map((doc) => (
                <li
                  key={doc.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-800">{doc.filename}</p>
                    <p className="text-xs text-slate-500">
                      {doc.file_type} &middot; {doc.page_count} pg &middot; {doc.chunk_count} chunks
                    </p>
                  </div>
                  <span className="ml-2 shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                    {doc.status}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="flex h-48 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50 text-center">
              <FileText className="h-7 w-7 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-600">No documents uploaded</p>
              <Link to="/documents" className="mt-1 text-xs font-semibold text-indigo-600 hover:underline">
                Upload PDF, DOCX, or TXT
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
