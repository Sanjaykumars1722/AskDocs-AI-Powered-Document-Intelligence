"""Speech fluency, pace, pause, filler-word, and pronunciation metrics computation."""

import re
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

FILLER_PATTERNS: List[Tuple[str, str]] = [
    ("um", r"\bum+\b"),
    ("uh", r"\buh+\b"),
    ("like", r"\blike\b"),
    ("you know", r"\byou know\b"),
    ("actually", r"\bactually\b"),
    ("basically", r"\bbasically\b"),
    ("literally", r"\bliterally\b"),
    ("i mean", r"\bi mean\b"),
    ("sort of", r"\bsort of\b"),
    ("kind of", r"\bkind of\b"),
    ("so", r"\bso\b"),
]


def _analyze_wav_pauses(audio_path: Path) -> Optional[Tuple[int, float, float]]:
    """
    Detect silence pauses in a PCM WAV file using short-window RMS energy.
    Returns (pause_count, pause_seconds, speaking_seconds) or None if unreadable.
    """
    if audio_path.suffix.lower() != ".wav" or not audio_path.exists():
        return None
    try:
        with wave.open(str(audio_path), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            rate = wf.getframerate()
            n_frames = wf.getnframes()
            if rate <= 0 or n_frames <= 0 or sampwidth not in (1, 2):
                return None
            raw = wf.readframes(n_frames)

        dtype = np.int16 if sampwidth == 2 else np.uint8
        samples = np.frombuffer(raw, dtype=dtype).astype(np.float32)
        if sampwidth == 1:
            samples = samples - 128.0
        if n_channels > 1:
            samples = samples.reshape(-1, n_channels).mean(axis=1)

        max_amp = float(np.max(np.abs(samples))) if samples.size else 0.0
        if max_amp == 0.0:
            total_dur = n_frames / float(rate)
            return 1, round(total_dur, 2), 0.0

        win_samples = max(1, int(rate * 0.1))  # 100ms windows
        n_wins = len(samples) // win_samples
        if n_wins < 3:
            return None

        trimmed = samples[: n_wins * win_samples].reshape(n_wins, win_samples)
        rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
        threshold = max(max_amp * 0.04, 1e-3)
        silent = rms < threshold

        # Count contiguous silent runs >= 400ms (4 windows)
        pause_count = 0
        pause_windows = 0
        run = 0
        for is_sil in silent:
            if is_sil:
                run += 1
            else:
                if run >= 4:
                    pause_count += 1
                    pause_windows += run
                run = 0
        if run >= 4:
            pause_count += 1
            pause_windows += run

        total_dur = n_frames / float(rate)
        pause_secs = round(pause_windows * 0.1, 2)
        speaking_secs = round(max(0.0, total_dur - pause_secs), 2)
        return pause_count, pause_secs, speaking_secs
    except Exception:
        return None


def _analyze_segment_pauses(
    segments: Optional[List[Dict[str, Any]]],
    duration_seconds: float,
) -> Tuple[int, float, float]:
    """Estimate pauses from Whisper segment gaps when raw WAV analysis isn't used."""
    if not segments:
        est_pause = round(duration_seconds * 0.12, 2)
        return 1 if duration_seconds >= 5 else 0, est_pause, round(max(0.5, duration_seconds - est_pause), 2)

    pause_count = 0
    pause_seconds = 0.0
    for idx in range(1, len(segments)):
        gap = float(segments[idx].get("start", 0.0)) - float(segments[idx - 1].get("end", 0.0))
        if gap >= 0.4:
            pause_count += 1
            pause_seconds += gap

    speaking_duration = max(0.5, duration_seconds - pause_seconds)
    return pause_count, round(pause_seconds, 2), round(speaking_duration, 2)


def compute_speech_metrics(
    transcript: str,
    duration_seconds: float,
    segments: Optional[List[Dict[str, Any]]] = None,
    audio_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Calculate WPM, duration, pauses, filler words, fluency score, and pronunciation notes."""
    clean_transcript = (transcript or "").strip()
    words = re.findall(r"[A-Za-z0-9']+", clean_transcript)
    word_count = len(words)

    safe_duration = max(float(duration_seconds or 0.0), 1.0)

    wav_stats = _analyze_wav_pauses(audio_path) if audio_path else None
    if wav_stats is not None:
        pause_count, pause_seconds, speaking_duration = wav_stats
        if speaking_duration <= 0.0 and word_count > 0:
            speaking_duration = round(safe_duration * 0.85, 2)
    else:
        pause_count, pause_seconds, speaking_duration = _analyze_segment_pauses(
            segments, safe_duration
        )

    wpm = round((word_count / safe_duration) * 60.0, 1) if word_count > 0 else 0.0

    if wpm == 0:
        pace_label = "No speech detected"
    elif wpm < 110:
        pace_label = "Deliberate / Slow"
    elif wpm <= 165:
        pace_label = "Balanced / Optimal"
    else:
        pace_label = "Fast"

    # Filler word detection
    lowered = clean_transcript.lower()
    filler_breakdown: Dict[str, int] = {}
    total_fillers = 0
    for label, pattern in FILLER_PATTERNS:
        matches = re.findall(pattern, lowered)
        if matches:
            filler_breakdown[label] = len(matches)
            total_fillers += len(matches)

    # Fluency score (0 - 100)
    if word_count == 0:
        fluency_score = 0.0
    else:
        score = 92.0
        # Penalize pace deviation outside 120-160 WPM
        if wpm < 120:
            score -= min(25.0, (120.0 - wpm) * 0.45)
        elif wpm > 160:
            score -= min(25.0, (wpm - 160.0) * 0.4)

        # Penalize filler density
        filler_ratio = total_fillers / max(word_count, 1)
        score -= min(30.0, filler_ratio * 220.0)

        # Penalize excessive pause ratio (>30% silence)
        pause_ratio = pause_seconds / safe_duration
        if pause_ratio > 0.30:
            score -= min(20.0, (pause_ratio - 0.30) * 60.0)

        fluency_score = round(max(10.0, min(99.0, score)), 1)

    # Pronunciation & clarity feedback (from Whisper segment logprobs + lexical checks)
    pronunciation_feedback: List[str] = []
    logprobs = [
        float(s["avg_logprob"])
        for s in (segments or [])
        if s.get("avg_logprob") is not None
    ]
    if logprobs:
        avg_lp = sum(logprobs) / len(logprobs)
        if avg_lp >= -0.35:
            pronunciation_feedback.append(
                "High transcription acoustic confidence across segments, indicating clear articulation."
            )
        elif avg_lp >= -0.65:
            pronunciation_feedback.append(
                "Moderate acoustic confidence; slowing slightly on multi-syllable technical terms may improve clarity."
            )
        else:
            pronunciation_feedback.append(
                "Lower acoustic confidence detected in some segments; check microphone distance and enunciation of key terms."
            )
    else:
        pronunciation_feedback.append(
            "Acoustic phoneme-level confidence was unavailable for this audio source; clarity is estimated from transcript structure."
        )

    repeated = re.findall(r"\b(\w+)\s+\1\b", lowered)
    if repeated:
        unique_rep = ", ".join(sorted(set(repeated))[:3])
        pronunciation_feedback.append(
            f"Detected repeated consecutive words ({unique_rep}); pausing briefly before restarting a phrase improves delivery."
        )

    if total_fillers > 2:
        top_filler = max(filler_breakdown.items(), key=lambda kv: kv[1])[0]
        pronunciation_feedback.append(
            f"Frequent filler usage ('{top_filler}'); replacing fillers with a silent half-second pause sounds more deliberate."
        )

    return {
        "duration_seconds": round(safe_duration, 2),
        "speaking_duration_seconds": round(speaking_duration, 2),
        "word_count": word_count,
        "words_per_minute": wpm,
        "pace_label": pace_label,
        "pause_count": pause_count,
        "estimated_pause_seconds": round(pause_seconds, 2),
        "filler_word_count": total_fillers,
        "filler_words_breakdown": filler_breakdown,
        "fluency_score": fluency_score,
        "pronunciation_feedback": pronunciation_feedback,
    }
