"""Interview coaching and structured improvement suggestion generator."""

import json
from typing import Any, Dict, List, Tuple

from app.core.config import get_settings
from app.utils.openai_client import get_openai_client, has_openai_key


def _deterministic_coaching(
    transcript: str,
    speech_metrics: Dict[str, Any],
    facial_analysis: Dict[str, Any],
) -> Tuple[List[str], List[str]]:
    """Build actionable strengths and suggestions directly from measured metrics."""
    strengths: List[str] = []
    suggestions: List[str] = []

    wpm = speech_metrics.get("words_per_minute", 0.0)
    fillers = speech_metrics.get("filler_word_count", 0)
    fluency = speech_metrics.get("fluency_score", 0.0)
    word_count = speech_metrics.get("word_count", 0)

    if 115 <= wpm <= 165:
        strengths.append(f"Well-paced delivery at {wpm} WPM, which is easy for interviewers to follow.")
    elif wpm > 165:
        suggestions.append(f"Your pace averaged {wpm} WPM; slow down slightly around key technical metrics and outcomes.")
    elif wpm > 0:
        suggestions.append(f"Your pace averaged {wpm} WPM; aim for 125–155 WPM to maintain conversational momentum.")

    if fillers <= 1 and word_count > 10:
        strengths.append("Minimal filler words used, keeping your explanation crisp and focused.")
    elif fillers > 1:
        suggestions.append(f"Reduce filler words ({fillers} detected) by using brief silent pauses between thoughts.")

    if fluency >= 75:
        strengths.append(f"Strong overall speech fluency score ({fluency}/100).")

    if word_count < 35:
        suggestions.append("Expand your answer using the STAR format (Situation, Task, Action, Result) with concrete outcomes.")
    elif any(k in transcript.lower() for k in ("reduced", "improved", "percent", "%", "ms", "result", "impact")):
        strengths.append("Included measurable impact or concrete technical details in your response.")
    else:
        suggestions.append("Add quantifiable results (e.g., latency reduction, users impacted, or test coverage) to strengthen your answer.")

    if facial_analysis.get("video_analyzed"):
        vis = facial_analysis.get("face_visibility_ratio", 0.0)
        if vis >= 0.75:
            strengths.append(f"Consistent camera framing ({int(vis * 100)}% face visibility across sampled frames).")
        else:
            suggestions.append("Keep your camera at eye level and stay centered within the frame for clearer visual presence.")

    if not strengths:
        strengths.append("Completed a structured recorded response ready for iterative practice.")
    if not suggestions:
        suggestions.append("Continue practicing concise 60–90 second answers tailored to your target role.")

    return strengths, suggestions


def generate_interview_coaching(
    question_prompt: str,
    transcript: str,
    speech_metrics: Dict[str, Any],
    facial_analysis: Dict[str, Any],
) -> Tuple[List[str], List[str]]:
    """
    Generate strengths and improvement suggestions using OpenAI LLM when available,
    falling back to metric-driven coaching in mock mode.
    """
    if not has_openai_key():
        return _deterministic_coaching(transcript, speech_metrics, facial_analysis)

    settings = get_settings()
    client = get_openai_client()
    assert client is not None

    system_msg = (
        "You are an objective interview communication coach. "
        "Given an interview question, transcript, speech metrics, and optional visual framing indicators, "
        "return ONLY valid JSON with two keys: 'strengths' (list of 2-4 concise strings) and "
        "'improvement_suggestions' (list of 2-4 actionable strings). "
        "Do NOT claim to measure emotions, personality, or inner confidence from facial appearance."
    )
    user_payload = {
        "question_prompt": question_prompt,
        "transcript": transcript,
        "speech_metrics": speech_metrics,
        "facial_indicators": {
            "video_analyzed": facial_analysis.get("video_analyzed"),
            "face_visibility_ratio": facial_analysis.get("face_visibility_ratio"),
            "head_orientation_summary": facial_analysis.get("head_orientation_summary"),
            "eye_contact_indicator": facial_analysis.get("eye_contact_indicator"),
        },
    }

    try:
        resp = client.chat.completions.create(
            model=settings.OPENAI_CHAT_MODEL,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": json.dumps(user_payload)},
            ],
            temperature=0.3,
            max_tokens=500,
            response_format={"type": "json_object"},
        )
        raw = (resp.choices[0].message.content or "{}").strip()
        parsed = json.loads(raw)
        strengths = [str(s) for s in parsed.get("strengths", []) if str(s).strip()]
        suggestions = [str(s) for s in parsed.get("improvement_suggestions", []) if str(s).strip()]
        if strengths and suggestions:
            return strengths[:4], suggestions[:4]
    except Exception:
        pass

    return _deterministic_coaching(transcript, speech_metrics, facial_analysis)
