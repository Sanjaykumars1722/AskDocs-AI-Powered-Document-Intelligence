"""AI interview audio/video upload, analysis, report storage, and export service."""

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.core.database import db_manager
from app.models.schemas import (
    FacialAnalysisOut,
    InterviewAnalyzeRequest,
    InterviewReportOut,
    MediaUploadResponse,
    SpeechMetricsOut,
)
from app.speech.analyzer import generate_interview_coaching
from app.speech.metrics import compute_speech_metrics
from app.speech.transcriber import get_wav_duration_seconds, transcribe_audio
from app.utils.file_utils import (
    ALLOWED_AUDIO_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
    get_user_storage_dir,
    validate_and_read_upload,
)
from app.vision.video_processor import analyze_interview_video

logger = logging.getLogger("askdocs.services.interview")


def _to_report_out(doc: Dict[str, Any]) -> InterviewReportOut:
    return InterviewReportOut(
        id=str(doc["_id"]),
        user_id=doc["user_id"],
        question_prompt=doc["question_prompt"],
        audio_filename=doc["audio_filename"],
        video_filename=doc.get("video_filename"),
        transcript=doc["transcript"],
        transcription_mode=doc.get("transcription_mode", "openai_whisper"),
        speech_metrics=SpeechMetricsOut(**doc["speech_metrics"]),
        facial_analysis=FacialAnalysisOut(**doc["facial_analysis"]),
        overall_communication_score=float(doc["overall_communication_score"]),
        improvement_suggestions=list(doc.get("improvement_suggestions", [])),
        strengths=list(doc.get("strengths", [])),
        created_at=doc["created_at"],
    )


async def upload_interview_media(
    user_id: str,
    file: UploadFile,
    media_type: str,
) -> MediaUploadResponse:
    settings = get_settings()
    allowed = ALLOWED_AUDIO_EXTENSIONS if media_type == "audio" else ALLOWED_VIDEO_EXTENSIONS
    safe_name, ext, content = await validate_and_read_upload(
        upload=file,
        allowed_extensions=allowed,
        max_bytes=settings.max_media_size_bytes,
    )

    media_id = str(uuid.uuid4())
    user_media_dir = get_user_storage_dir(settings.storage_path, user_id, f"interview_{media_type}")
    stored_path = user_media_dir / f"{media_id}_{safe_name}"
    stored_path.write_bytes(content)

    duration = get_wav_duration_seconds(stored_path) if media_type == "audio" else None
    now_iso = datetime.now(timezone.utc).isoformat()

    record = {
        "_id": media_id,
        "user_id": user_id,
        "media_type": media_type,
        "filename": safe_name,
        "extension": ext,
        "file_size_bytes": len(content),
        "storage_path": str(stored_path),
        "duration_seconds": duration if duration and duration > 0 else None,
        "created_at": now_iso,
    }
    await db_manager.collection("media_files").insert_one(record)

    return MediaUploadResponse(
        media_id=media_id,
        media_type=media_type,
        filename=safe_name,
        file_size_bytes=len(content),
        duration_seconds=record["duration_seconds"],
        created_at=now_iso,
    )


async def run_interview_assessment(
    user_id: str,
    payload: InterviewAnalyzeRequest,
) -> InterviewReportOut:
    media_col = db_manager.collection("media_files")
    audio_doc = await media_col.find_one(
        {"_id": payload.audio_id, "user_id": user_id, "media_type": "audio"}
    )
    if not audio_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded audio file not found for your account.",
        )

    audio_path = Path(audio_doc["storage_path"])
    if not audio_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored audio file is missing on disk.",
        )

    video_doc = None
    video_path = None
    if payload.video_id:
        video_doc = await media_col.find_one(
            {"_id": payload.video_id, "user_id": user_id, "media_type": "video"}
        )
        if not video_doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Uploaded video file not found for your account.",
            )
        video_path = Path(video_doc["storage_path"])

    # 1. Transcribe speech
    transcription = transcribe_audio(audio_path)

    # 2. Compute speech metrics
    speech_metrics = compute_speech_metrics(
        transcript=transcription["transcript"],
        duration_seconds=transcription["duration_seconds"],
        segments=transcription.get("segments"),
        audio_path=audio_path,
    )

    # 3. Analyze optional video frames
    facial_analysis = analyze_interview_video(video_path)

    # 4. Generate strengths & improvement suggestions
    strengths, suggestions = generate_interview_coaching(
        question_prompt=payload.question_prompt or "",
        transcript=transcription["transcript"],
        speech_metrics=speech_metrics,
        facial_analysis=facial_analysis,
    )

    # 5. Compute overall communication readiness score (weighted speech + optional framing)
    fluency = float(speech_metrics["fluency_score"])
    if facial_analysis["video_analyzed"] and facial_analysis.get("eye_contact_score") is not None:
        vis_score = facial_analysis["face_visibility_ratio"] * 100.0
        eye_score = float(facial_analysis["eye_contact_score"])
        overall = round(fluency * 0.75 + ((vis_score + eye_score) / 2.0) * 0.25, 1)
    else:
        overall = round(fluency, 1)

    report_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    report_doc = {
        "_id": report_id,
        "user_id": user_id,
        "audio_id": payload.audio_id,
        "video_id": payload.video_id,
        "question_prompt": payload.question_prompt or "",
        "audio_filename": audio_doc["filename"],
        "video_filename": video_doc["filename"] if video_doc else None,
        "transcript": transcription["transcript"],
        "transcription_mode": transcription["mode"],
        "speech_metrics": speech_metrics,
        "facial_analysis": facial_analysis,
        "overall_communication_score": overall,
        "strengths": strengths,
        "improvement_suggestions": suggestions,
        "created_at": now_iso,
    }
    await db_manager.collection("interview_reports").insert_one(report_doc)
    logger.info("Generated interview report %s for user %s (score=%.1f)", report_id, user_id, overall)
    return _to_report_out(report_doc)


async def list_interview_reports(user_id: str) -> List[InterviewReportOut]:
    cursor = (
        db_manager.collection("interview_reports")
        .find({"user_id": user_id})
        .sort("created_at", -1)
    )
    docs = await cursor.to_list(length=100)
    return [_to_report_out(d) for d in docs]


async def get_interview_report(user_id: str, report_id: str) -> InterviewReportOut:
    doc = await db_manager.collection("interview_reports").find_one(
        {"_id": report_id, "user_id": user_id}
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview report not found.",
        )
    return _to_report_out(doc)


async def delete_interview_report(user_id: str, report_id: str) -> None:
    reports = db_manager.collection("interview_reports")
    media_col = db_manager.collection("media_files")
    doc = await reports.find_one({"_id": report_id, "user_id": user_id})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview report not found.",
        )

    # Clean up associated media files for privacy
    for media_key in ("audio_id", "video_id"):
        mid = doc.get(media_key)
        if mid:
            m = await media_col.find_one({"_id": mid, "user_id": user_id})
            if m:
                raw_path = m.get("storage_path")
                if raw_path and Path(raw_path).exists():
                    Path(raw_path).unlink()
                await media_col.delete_one({"_id": mid, "user_id": user_id})

    await reports.delete_one({"_id": report_id, "user_id": user_id})


def format_report_markdown(report: InterviewReportOut) -> str:
    """Format an interview assessment report as downloadable Markdown."""
    sm = report.speech_metrics
    fa = report.facial_analysis
    lines = [
        "# AskDocs AI — Interview Assessment Report",
        f"- **Report ID:** {report.id}",
        f"- **Date:** {report.created_at}",
        f"- **Prompt:** {report.question_prompt}",
        f"- **Overall Communication Score:** {report.overall_communication_score}/100",
        "",
        "## Transcript",
        f"> {report.transcript}",
        "",
        "## Speech Metrics",
        f"- **Duration:** {sm.duration_seconds}s (Speaking: {sm.speaking_duration_seconds}s)",
        f"- **Word Count:** {sm.word_count}",
        f"- **Speaking Pace:** {sm.words_per_minute} WPM ({sm.pace_label})",
        f"- **Pauses Detected:** {sm.pause_count} ({sm.estimated_pause_seconds}s)",
        f"- **Filler Words:** {sm.filler_word_count} ({sm.filler_words_breakdown or 'None'})",
        f"- **Fluency Score:** {sm.fluency_score}/100",
        "",
        "### Pronunciation & Clarity Notes",
        *[f"- {note}" for note in sm.pronunciation_feedback],
        "",
        "## Facial & Visual Framing Indicators",
        f"- **Video Analyzed:** {'Yes' if fa.video_analyzed else 'No'}",
        f"- **Frames Sampled:** {fa.frames_sampled} (Face detected: {fa.face_detected_frames})",
        f"- **Face Visibility Ratio:** {int(fa.face_visibility_ratio * 100)}%",
        f"- **Head Orientation:** {fa.head_orientation_summary}",
        f"- **Eye Contact Indicator:** {fa.eye_contact_indicator}",
        f"- **Engine:** {fa.analysis_engine}",
        f"- *{fa.limitations_notice}*",
        "",
        "## Strengths",
        *[f"- {s}" for s in report.strengths],
        "",
        "## Improvement Suggestions",
        *[f"- {s}" for s in report.improvement_suggestions],
        "",
    ]
    return "\n".join(lines)
