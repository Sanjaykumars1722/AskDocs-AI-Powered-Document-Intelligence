import React, { useEffect, useState } from 'react';
import { Calendar, Download, History, Trash2 } from 'lucide-react';
import { getErrorMessage, interviewApi } from '../services/api';
import LoadingSpinner from '../components/LoadingSpinner';
import ErrorBanner from '../components/ErrorBanner';

export default function HistoryPage() {
  const [reports, setReports] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await interviewApi.reports();
        const items = res.data.reports || [];
        if (active) {
          setReports(items);
          if (items.length) setSelected(items[0]);
        }
      } catch (err) {
        if (active) setError(getErrorMessage(err, 'Failed to load assessment history.'));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const handleDownload = async (reportId) => {
    try {
      const res = await interviewApi.downloadReport(reportId);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `interview-report-${reportId.slice(0, 8)}.md`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to download report.'));
    }
  };

  const handleDelete = async (reportId) => {
    if (!window.confirm('Delete this interview report and its uploaded media files?')) return;
    try {
      await interviewApi.removeReport(reportId);
      const next = reports.filter((r) => r.id !== reportId);
      setReports(next);
      if (selected?.id === reportId) {
        setSelected(next[0] || null);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to delete report.'));
    }
  };

  if (loading) return <LoadingSpinner label="Loading assessment history..." />;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">Assessment History</h2>
        <p className="mt-1 text-sm text-slate-500">
          Review past interview assessments, download Markdown reports, or delete stored audio/video data.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {reports.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white py-16 text-center">
          <History className="mx-auto h-10 w-10 text-slate-300" />
          <p className="mt-2 text-sm font-medium text-slate-600">No interview assessments recorded yet</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-2.5 lg:col-span-1">
            {reports.map((rep) => (
              <div
                key={rep.id}
                onClick={() => setSelected(rep)}
                className={`cursor-pointer rounded-2xl border p-4 transition ${
                  selected?.id === rep.id
                    ? 'border-indigo-500 bg-indigo-50/50 shadow-sm'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                    Score: {rep.overall_communication_score}/100
                  </span>
                  <span className="flex items-center gap-1 text-[11px] text-slate-500">
                    <Calendar className="h-3 w-3" />
                    {new Date(rep.created_at).toLocaleDateString()}
                  </span>
                </div>
                <p className="mt-2 line-clamp-2 text-sm font-medium text-slate-800">
                  {rep.question_prompt}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {rep.speech_metrics.words_per_minute} WPM &middot; {rep.speech_metrics.filler_word_count} fillers
                </p>
              </div>
            ))}
          </div>

          {selected && (
            <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{selected.question_prompt}</h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Audio: {selected.audio_filename}
                    {selected.video_filename ? ` · Video: ${selected.video_filename}` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleDownload(selected.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(selected.id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Overall</p>
                  <p className="text-lg font-bold text-indigo-600">{selected.overall_communication_score}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Fluency</p>
                  <p className="text-lg font-bold text-slate-900">{selected.speech_metrics.fluency_score}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Pace</p>
                  <p className="text-lg font-bold text-slate-900">{selected.speech_metrics.words_per_minute} WPM</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Fillers</p>
                  <p className="text-lg font-bold text-amber-600">{selected.speech_metrics.filler_word_count}</p>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Transcript</h4>
                <p className="mt-1.5 rounded-xl bg-slate-50 p-3.5 text-sm leading-relaxed text-slate-700">
                  {selected.transcript}
                </p>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Improvement Suggestions
                </h4>
                <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {selected.improvement_suggestions.map((s, idx) => (
                    <li key={idx}>{s}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
