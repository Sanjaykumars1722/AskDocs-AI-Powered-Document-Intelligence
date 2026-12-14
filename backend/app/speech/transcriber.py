"""Audio transcription using OpenAI Whisper API, optional local Whisper, or mock test mode."""

import logging
import wave
from pathlib import Path
from typing import Any, Dict, List

from app.core.config import get_settings
from app.utils.openai_client import get_openai_client, has_openai_key, is_mock_mode

logger = logging.getLogger("askdocs.speech.transcriber")


def get_wav_duration_seconds(file_path: Path) -> float:
    """Read exact duration in seconds from a PCM WAV file if readable."""
    if file_path.suffix.lower() != ".wav":
        return 0.0
    try:
        with wave.open(str(file_path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return round(frames / float(rate), 2)
    except Exception:
        pass
    return 0.0


def transcribe_audio(file_path: Path) -> Dict[str, Any]:
    """
    Transcribe an interview audio file.
    Priority:
      1. OpenAI Whisper API (when OPENAI_API_KEY is set)
      2. Local openai-whisper package (if installed)
      3. Deterministic mock transcript (only when ENABLE_MOCK_AI=true)
    """
    settings = get_settings()

    if has_openai_key():
        client = get_openai_client()
        assert client is not None
        with file_path.open("rb") as audio_file:
            resp = client.audio.transcriptions.create(
                model=settings.OPENAI_WHISPER_MODEL,
                file=audio_file,
                response_format="verbose_json",
            )
        text = (getattr(resp, "text", None) or "").strip()
        duration = float(getattr(resp, "duration", 0.0) or 0.0)
        raw_segments = getattr(resp, "segments", None) or []
        segments: List[Dict[str, Any]] = []
        for seg in raw_segments:
            segments.append(
                {
                    "start": float(getattr(seg, "start", 0.0) if not isinstance(seg, dict) else seg.get("start", 0.0)),
                    "end": float(getattr(seg, "end", 0.0) if not isinstance(seg, dict) else seg.get("end", 0.0)),
                    "text": (getattr(seg, "text", "") if not isinstance(seg, dict) else seg.get("text", "")).strip(),
                    "avg_logprob": getattr(seg, "avg_logprob", None) if not isinstance(seg, dict) else seg.get("avg_logprob"),
                }
            )
        if duration <= 0:
            duration = get_wav_duration_seconds(file_path) or max(1.0, len(text.split()) / 2.2)
        return {
            "transcript": text,
            "duration_seconds": round(duration, 2),
            "segments": segments,
            "mode": "openai_whisper",
        }

    # Try optional local Whisper if installed
    try:
        import whisper  # type: ignore

        model = whisper.load_model("base")
        result = model.transcribe(str(file_path))
        text = (result.get("text") or "").strip()
        segments = [
            {
                "start": float(s.get("start", 0.0)),
                "end": float(s.get("end", 0.0)),
                "text": (s.get("text") or "").strip(),
                "avg_logprob": s.get("avg_logprob"),
            }
            for s in (result.get("segments") or [])
        ]
        duration = segments[-1]["end"] if segments else (get_wav_duration_seconds(file_path) or 10.0)
        return {
            "transcript": text,
            "duration_seconds": round(float(duration), 2),
            "segments": segments,
            "mode": "local_whisper",
        }
    except ImportError:
        pass
    except Exception as exc:
        logger.warning("Local Whisper failed: %s", exc)

    if is_mock_mode():
        wav_dur = get_wav_duration_seconds(file_path)
        duration = wav_dur if wav_dur > 0 else 18.0
        mock_text = (
            "In my previous project, we faced high latency on our document search endpoint. "
            "Um, I profiled the database queries and, like, introduced a FAISS vector cache "
            "which reduced median response time from 900 milliseconds to 120 milliseconds. "
            "We also added automated integration tests before deploying to production."
        )
        return {
            "transcript": mock_text,
            "duration_seconds": round(duration, 2),
            "segments": [
                {"start": 0.0, "end": round(duration * 0.45, 2), "text": mock_text[:120], "avg_logprob": -0.22},
                {"start": round(duration * 0.50, 2), "end": round(duration, 2), "text": mock_text[120:], "avg_logprob": -0.19},
            ],
            "mode": "mock",
        }

    # This triggers the clean 503 configuration message from get_openai_client()
    get_openai_client()
    raise RuntimeError("Transcription unavailable.")
