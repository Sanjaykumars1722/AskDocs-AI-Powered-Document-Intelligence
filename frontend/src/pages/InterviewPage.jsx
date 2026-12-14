import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  FileAudio,
  Loader2,
  Mic,
  Sparkles,
  Square,
  Upload,
  Video,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { getErrorMessage, interviewApi } from '../services/api';
import ErrorBanner from '../components/ErrorBanner';

const SAMPLE_PROMPTS = [
  'Tell me about a challenging technical problem you solved and its measurable impact.',
  'Walk me through how you designed or optimized a scalable backend system.',
  'Describe a time you disagreed with a teammate on an architectural decision.',
  'Why are you interested in this role and how does your experience align with it?',
];

export default function InterviewPage() {
  const [questionPrompt, setQuestionPrompt] = useState(SAMPLE_PROMPTS[0]);
  const [audioFile, setAudioFile] = useState(null);
  const [videoFile, setVideoFile] = useState(null);
  const [recordingMode, setRecordingMode] = useState(null); // 'audio' | 'video' | null
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [analyzing, setAnalyzing] = useState(false);
  const [stageText, setStageText] = useState('');
  const [error, setError] = useState('');
  const [report, setReport] = useState(null);

  const mediaRecorderRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const videoPreviewRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  const startRecording = async (withVideo) => {
    setError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: withVideo ? { width: 640, height: 480 } : false,
      });
      mediaStreamRef.current = stream;
      if (withVideo && videoPreviewRef.current) {
        videoPreviewRef.current.srcObject = stream;
      }

      const mimeType = withVideo
        ? MediaRecorder.isTypeSupported('video/webm;codecs=vp8,opus')
          ? 'video/webm;codecs=vp8,opus'
          : 'video/webm'
        : MediaRecorder.isTypeSupported('audio/webm')
        ? 'audio/webm'
        : '';

      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        const blobType = withVideo ? 'video/webm' : 'audio/webm';
        const blob = new Blob(chunksRef.current, { type: blobType });
        const recordedFile = new File(
          [blob],
          withVideo ? 'interview-recording.webm' : 'interview-audio.webm',
          { type: blobType }
        );
        if (withVideo) {
          setAudioFile(recordedFile);
          setVideoFile(recordedFile);
        } else {
          setAudioFile(recordedFile);
        }
        stream.getTracks().forEach((t) => t.stop());
        mediaStreamRef.current = null;
        if (videoPreviewRef.current) {
          videoPreviewRef.current.srcObject = null;
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start(250);
      setRecordingMode(withVideo ? 'video' : 'audio');
      setRecordingSeconds(0);
      timerRef.current = setInterval(() => {
        setRecordingSeconds((s) => s + 1);
      }, 1000);
    } catch (err) {
      setError(
        err?.message ||
          'Microphone/camera permission denied or unavailable in this browser. You can upload audio/video files below instead.'
      );
    }
  };

  const stopRecording = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
    setRecordingMode(null);
  };

  const handleAnalyze = async () => {
    if (!audioFile) {
      setError('Please record or upload an audio response before running analysis.');
      return;
    }
    setError('');
    setAnalyzing(true);
    setReport(null);

    try {
      setStageText('Uploading audio recording...');
      const audioRes = await interviewApi.uploadAudio(audioFile);
      const audioId = audioRes.data.media_id;

      let videoId = null;
      if (videoFile) {
        setStageText('Uploading video for framing analysis...');
        const videoRes = await interviewApi.uploadVideo(videoFile);
        videoId = videoRes.data.media_id;
      }

      setStageText('Transcribing speech and analyzing communication indicators...');
      const analysisRes = await interviewApi.analyze({
        audio_id: audioId,
        video_id: videoId,
        question_prompt: questionPrompt,
      });
      setReport(analysisRes.data);
    } catch (err) {
      setError(getErrorMessage(err, 'Interview analysis failed.'));
    } finally {
      setAnalyzing(false);
      setStageText('');
    }
  };

  const handleDownloadReport = async () => {
    if (!report) return;
    try {
      const res = await interviewApi.downloadReport(report.id);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `interview-report-${report.id.slice(0, 8)}.md`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(getErrorMessage(err, 'Unable to download report.'));
    }
  };

  const fillerChartData = report
    ? Object.entries(report.speech_metrics.filler_words_breakdown || {}).map(([word, count]) => ({
        word,
        count,
      }))
    : [];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900">AI Interview Assessment Lab</h2>
        <p className="mt-1 text-sm text-slate-500">
          Record or upload an interview response to evaluate pacing, pauses, filler words, fluency, and optional camera framing.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {/* Prompt & Capture Card */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div>
            <label className="block text-sm font-semibold text-slate-800">
              Interview Question Prompt
            </label>
            <select
              value={SAMPLE_PROMPTS.includes(questionPrompt) ? questionPrompt : ''}
              onChange={(e) => {
                if (e.target.value) setQuestionPrompt(e.target.value);
              }}
              className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            >
              {SAMPLE_PROMPTS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
              <option value="">Custom prompt...</option>
            </select>
            <textarea
              rows={2}
              value={questionPrompt}
              onChange={(e) => setQuestionPrompt(e.target.value)}
              className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
              placeholder="Enter interview question..."
            />
          </div>

          <div className="border-t border-slate-100 pt-4">
            <p className="text-sm font-semibold text-slate-800">Option A: Record in Browser</p>
            <div className="mt-2.5 flex flex-wrap gap-2.5">
              {!recordingMode ? (
                <>
                  <button
                    type="button"
                    onClick={() => startRecording(false)}
                    className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                  >
                    <Mic className="h-4 w-4" />
                    Record Audio
                  </button>
                  <button
                    type="button"
                    onClick={() => startRecording(true)}
                    className="inline-flex items-center gap-2 rounded-xl border border-sky-200 bg-sky-50 px-3.5 py-2 text-xs font-semibold text-sky-700 hover:bg-sky-100"
                  >
                    <Video className="h-4 w-4" />
                    Record Webcam + Audio
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={stopRecording}
                  className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-rose-700"
                >
                  <Square className="h-3.5 w-3.5 fill-current" />
                  Stop Recording ({recordingSeconds}s)
                </button>
              )}
            </div>

            <video
              ref={videoPreviewRef}
              autoPlay
              muted
              playsInline
              className={`mt-3 w-full rounded-xl bg-slate-900 object-cover ${
                recordingMode === 'video' ? 'h-44' : 'hidden'
              }`}
            />
          </div>
        </div>

        <div className="flex flex-col justify-between space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="space-y-4">
            <p className="text-sm font-semibold text-slate-800">Option B: Upload Audio / Video Files</p>

            <div>
              <label className="block text-xs font-medium text-slate-600">
                Audio File (Required — WAV, MP3, M4A, WEBM, OGG)
              </label>
              <label className="mt-1.5 flex cursor-pointer items-center justify-between rounded-xl border border-dashed border-slate-300 px-3.5 py-2.5 text-sm hover:border-indigo-400">
                <span className="flex items-center gap-2 truncate text-slate-700">
                  <FileAudio className="h-4 w-4 shrink-0 text-indigo-600" />
                  {audioFile ? audioFile.name : 'Choose audio file...'}
                </span>
                <Upload className="h-4 w-4 shrink-0 text-slate-400" />
                <input
                  type="file"
                  accept=".wav,.mp3,.m4a,.webm,.ogg,.flac"
                  className="hidden"
                  onChange={(e) => setAudioFile(e.target.files?.[0] || null)}
                />
              </label>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600">
                Video File (Optional — MP4, WEBM, MOV, AVI)
              </label>
              <label className="mt-1.5 flex cursor-pointer items-center justify-between rounded-xl border border-dashed border-slate-300 px-3.5 py-2.5 text-sm hover:border-indigo-400">
                <span className="flex items-center gap-2 truncate text-slate-700">
                  <Video className="h-4 w-4 shrink-0 text-sky-600" />
                  {videoFile ? videoFile.name : 'Choose optional video file...'}
                </span>
                <Upload className="h-4 w-4 shrink-0 text-slate-400" />
                <input
                  type="file"
                  accept=".mp4,.webm,.mov,.avi,.mkv"
                  className="hidden"
                  onChange={(e) => setVideoFile(e.target.files?.[0] || null)}
                />
              </label>
            </div>
          </div>

          <button
            type="button"
            disabled={analyzing || !audioFile || Boolean(recordingMode)}
            onClick={handleAnalyze}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
          >
            {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {analyzing ? stageText || 'Analyzing...' : 'Run Interview Assessment'}
          </button>
        </div>
      </div>

      {/* Assessment Results Dashboard */}
      {report && (
        <div className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col justify-between gap-3 border-b border-slate-200 pb-4 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-lg font-bold text-slate-900">Assessment Results</h3>
              <p className="text-xs text-slate-500">
                Transcription mode: <span className="font-semibold">{report.transcription_mode}</span> &middot;
                Overall Score:{' '}
                <span className="font-bold text-indigo-600">{report.overall_communication_score}/100</span>
              </p>
            </div>
            <button
              type="button"
              onClick={handleDownloadReport}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-4 w-4" />
              Download Report (.md)
            </button>
          </div>

          {/* Speech Metrics Grid */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div className="rounded-xl bg-slate-50 p-3.5">
              <p className="text-xs text-slate-500">Fluency Score</p>
              <p className="mt-1 text-xl font-bold text-indigo-600">{report.speech_metrics.fluency_score}/100</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3.5">
              <p className="text-xs text-slate-500">Pace (WPM)</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{report.speech_metrics.words_per_minute}</p>
              <p className="text-[11px] text-slate-500">{report.speech_metrics.pace_label}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3.5">
              <p className="text-xs text-slate-500">Duration</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{report.speech_metrics.duration_seconds}s</p>
              <p className="text-[11px] text-slate-500">Speaking: {report.speech_metrics.speaking_duration_seconds}s</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3.5">
              <p className="text-xs text-slate-500">Word Count</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{report.speech_metrics.word_count}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3.5">
              <p className="text-xs text-slate-500">Pauses</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{report.speech_metrics.pause_count}</p>
              <p className="text-[11px] text-slate-500">{report.speech_metrics.estimated_pause_seconds}s total</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3.5">
              <p className="text-xs text-slate-500">Filler Words</p>
              <p className="mt-1 text-xl font-bold text-amber-600">{report.speech_metrics.filler_word_count}</p>
            </div>
          </div>

          {/* Transcript + Filler Chart */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 p-4 lg:col-span-2">
              <h4 className="text-sm font-semibold text-slate-800">Speech Transcript</h4>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                {report.transcript}
              </p>
              <div className="mt-4 border-t border-slate-100 pt-3">
                <p className="text-xs font-semibold text-slate-600">Pronunciation &amp; Articulation Notes</p>
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-600">
                  {report.speech_metrics.pronunciation_feedback.map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-4">
              <h4 className="text-sm font-semibold text-slate-800">Filler Word Breakdown</h4>
              {fillerChartData.length > 0 ? (
                <div className="mt-3 h-44 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={fillerChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="word" tick={{ fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="mt-8 text-center text-xs text-emerald-600">
                  No filler words detected in this transcript.
                </p>
              )}
            </div>
          </div>

          {/* Facial & Visual Indicators */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div className="flex items-center gap-2">
              <Eye className="h-4 w-4 text-sky-600" />
              <h4 className="text-sm font-semibold text-slate-800">
                Facial &amp; Eye-Contact Framing Indicators
              </h4>
              <span className="ml-auto rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-slate-200">
                Engine: {report.facial_analysis.analysis_engine}
              </span>
            </div>

            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-lg bg-white p-3 ring-1 ring-slate-200/70">
                <p className="text-xs text-slate-500">Face Visibility</p>
                <p className="mt-0.5 text-sm font-semibold text-slate-900">
                  {report.facial_analysis.video_analyzed
                    ? `${Math.round(report.facial_analysis.face_visibility_ratio * 100)}% (${report.facial_analysis.face_detected_frames}/${report.facial_analysis.frames_sampled} frames)`
                    : 'No video submitted'}
                </p>
              </div>
              <div className="rounded-lg bg-white p-3 ring-1 ring-slate-200/70">
                <p className="text-xs text-slate-500">Head Orientation</p>
                <p className="mt-0.5 text-sm font-semibold text-slate-900">
                  {report.facial_analysis.head_orientation_summary}
                </p>
              </div>
              <div className="rounded-lg bg-white p-3 ring-1 ring-slate-200/70">
                <p className="text-xs text-slate-500">Eye-Contact Indicator</p>
                <p className="mt-0.5 text-sm font-semibold text-slate-900">
                  {report.facial_analysis.eye_contact_indicator}
                </p>
              </div>
            </div>

            <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <span>{report.facial_analysis.limitations_notice}</span>
            </div>
          </div>

          {/* Strengths & Suggestions */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
              <h4 className="flex items-center gap-1.5 text-sm font-semibold text-emerald-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Observed Strengths
              </h4>
              <ul className="mt-2 list-disc space-y-1.5 pl-4 text-sm text-emerald-900">
                {report.strengths.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4">
              <h4 className="flex items-center gap-1.5 text-sm font-semibold text-indigo-900">
                <Sparkles className="h-4 w-4 text-indigo-600" />
                Actionable Improvement Suggestions
              </h4>
              <ul className="mt-2 list-disc space-y-1.5 pl-4 text-sm text-indigo-900">
                {report.improvement_suggestions.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
