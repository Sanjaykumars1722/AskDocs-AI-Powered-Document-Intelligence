"""Interview assessment endpoints for audio, video, analysis, and reports."""

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import PlainTextResponse

from app.api.deps import get_current_user
from app.models.schemas import (
    InterviewAnalyzeRequest,
    InterviewReportOut,
    InterviewReportsListResponse,
    MediaUploadResponse,
    UserPublic,
)
from app.services.interview_service import (
    delete_interview_report,
    format_report_markdown,
    get_interview_report,
    list_interview_reports,
    run_interview_assessment,
    upload_interview_media,
)

router = APIRouter(prefix="/interview", tags=["AI Interview Assessment"])


@router.post("/audio", response_model=MediaUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_audio(
    file: UploadFile = File(...),
    current_user: UserPublic = Depends(get_current_user),
) -> MediaUploadResponse:
    return await upload_interview_media(current_user.id, file, media_type="audio")


@router.post("/video", response_model=MediaUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    current_user: UserPublic = Depends(get_current_user),
) -> MediaUploadResponse:
    return await upload_interview_media(current_user.id, file, media_type="video")


@router.post("/analyze", response_model=InterviewReportOut, status_code=status.HTTP_201_CREATED)
async def analyze_interview(
    payload: InterviewAnalyzeRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> InterviewReportOut:
    return await run_interview_assessment(current_user.id, payload)


@router.get("/reports", response_model=InterviewReportsListResponse)
async def get_reports(
    current_user: UserPublic = Depends(get_current_user),
) -> InterviewReportsListResponse:
    reports = await list_interview_reports(current_user.id)
    return InterviewReportsListResponse(reports=reports, total=len(reports))


@router.get("/reports/{report_id}", response_model=InterviewReportOut)
async def get_single_report(
    report_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> InterviewReportOut:
    return await get_interview_report(current_user.id, report_id)


@router.get("/reports/{report_id}/download")
async def download_report(
    report_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> PlainTextResponse:
    report = await get_interview_report(current_user.id, report_id)
    md_content = format_report_markdown(report)
    headers = {
        "Content-Disposition": f'attachment; filename="interview-report-{report_id[:8]}.md"'
    }
    return PlainTextResponse(content=md_content, media_type="text/markdown", headers=headers)


@router.delete("/reports/{report_id}")
async def delete_report(
    report_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> dict:
    await delete_interview_report(current_user.id, report_id)
    return {"message": "Interview report and associated media deleted.", "report_id": report_id}
