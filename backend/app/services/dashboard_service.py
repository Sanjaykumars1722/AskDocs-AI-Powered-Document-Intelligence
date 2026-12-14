"""Dashboard aggregation and analytics service."""

from app.core.database import db_manager
from app.models.schemas import DashboardStatsResponse, TrendPoint
from app.services.document_service import _to_doc_out
from app.services.interview_service import _to_report_out
from app.utils.openai_client import has_openai_key, is_mock_mode


async def get_dashboard_stats(user_id: str) -> DashboardStatsResponse:
    docs_col = db_manager.collection("documents")
    convs_col = db_manager.collection("conversations")
    reports_col = db_manager.collection("interview_reports")

    all_docs = await docs_col.find({"user_id": user_id}).sort("created_at", -1).to_list(length=200)
    all_convs = await convs_col.find({"user_id": user_id}).sort("updated_at", -1).to_list(length=200)
    all_reports = (
        await reports_col.find({"user_id": user_id}).sort("created_at", -1).to_list(length=200)
    )

    total_chunks = sum(int(d.get("chunk_count", 0)) for d in all_docs)
    total_questions = sum(
        1 for c in all_convs for m in c.get("messages", []) if m.get("role") == "user"
    )

    if all_reports:
        avg_wpm = round(
            sum(float(r["speech_metrics"]["words_per_minute"]) for r in all_reports) / len(all_reports),
            1,
        )
        avg_fluency = round(
            sum(float(r["speech_metrics"]["fluency_score"]) for r in all_reports) / len(all_reports),
            1,
        )
        avg_overall = round(
            sum(float(r["overall_communication_score"]) for r in all_reports) / len(all_reports),
            1,
        )
    else:
        avg_wpm = 0.0
        avg_fluency = 0.0
        avg_overall = 0.0

    # Chronological trend for charts (latest 10)
    chron_reports = list(reversed(all_reports[:10]))
    trend = [
        TrendPoint(
            label=f"Session {idx + 1}",
            fluency_score=float(r["speech_metrics"]["fluency_score"]),
            words_per_minute=float(r["speech_metrics"]["words_per_minute"]),
            overall_score=float(r["overall_communication_score"]),
        )
        for idx, r in enumerate(chron_reports)
    ]

    return DashboardStatsResponse(
        total_documents=len(all_docs),
        total_chunks=total_chunks,
        total_conversations=len(all_convs),
        total_questions_asked=total_questions,
        total_interviews=len(all_reports),
        average_wpm=avg_wpm,
        average_fluency_score=avg_fluency,
        average_overall_score=avg_overall,
        recent_documents=[_to_doc_out(d) for d in all_docs[:5]],
        recent_reports=[_to_report_out(r) for r in all_reports[:5]],
        interview_trend=trend,
        system_status={
            "database_backend": db_manager.backend_type,
            "openai_configured": has_openai_key(),
            "mock_ai_enabled": is_mock_mode(),
        },
    )
