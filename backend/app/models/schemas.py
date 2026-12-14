"""Pydantic request and response models for AskDocs AI Platform."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# ============================================================================
# Authentication & User Schemas
# ============================================================================


class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    target_role: Optional[str] = Field(None, max_length=120)
    preferred_interview_focus: Optional[str] = Field(None, max_length=200)


class UserPublic(BaseModel):
    id: str
    email: str
    full_name: str
    target_role: Optional[str] = "Software Engineer"
    preferred_interview_focus: Optional[str] = "Technical & Behavioral Clarity"
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


# ============================================================================
# Document Management Schemas
# ============================================================================


class DocumentOut(BaseModel):
    id: str
    user_id: str
    filename: str
    file_type: str
    file_size_bytes: int
    page_count: int
    chunk_count: int
    status: str
    created_at: str
    error_message: Optional[str] = None


class DocumentUploadResponse(BaseModel):
    document: DocumentOut
    message: str


class DocumentListResponse(BaseModel):
    documents: List[DocumentOut]
    total: int


# ============================================================================
# RAG Chat Schemas
# ============================================================================


class SourceReference(BaseModel):
    document_id: str
    document_name: str
    page_number: int
    chunk_index: int
    score: float
    snippet: str


class ChatAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    document_ids: Optional[List[str]] = None
    top_k: Optional[int] = Field(default=None, ge=1, le=15)


class ChatMessageOut(BaseModel):
    id: str
    role: str  # "user" or "assistant"
    content: str
    sources: List[SourceReference] = []
    grounded: bool = True
    created_at: str


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: List[ChatMessageOut] = []


class ChatAskResponse(BaseModel):
    conversation_id: str
    title: str
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    mode: str  # "openai" or "mock"


class ChatHistoryResponse(BaseModel):
    conversations: List[ConversationOut]
    total: int


# ============================================================================
# Interview Assessment Schemas
# ============================================================================


class MediaUploadResponse(BaseModel):
    media_id: str
    media_type: str  # "audio" or "video"
    filename: str
    file_size_bytes: int
    duration_seconds: Optional[float] = None
    created_at: str


class InterviewAnalyzeRequest(BaseModel):
    audio_id: str = Field(..., min_length=1)
    video_id: Optional[str] = None
    question_prompt: Optional[str] = Field(
        default="Tell me about a challenging technical problem you solved.",
        max_length=1000,
    )


class SpeechMetricsOut(BaseModel):
    duration_seconds: float
    speaking_duration_seconds: float
    word_count: int
    words_per_minute: float
    pace_label: str
    pause_count: int
    estimated_pause_seconds: float
    filler_word_count: int
    filler_words_breakdown: Dict[str, int]
    fluency_score: float
    pronunciation_feedback: List[str]


class FacialAnalysisOut(BaseModel):
    video_analyzed: bool
    frames_sampled: int
    face_detected_frames: int
    face_visibility_ratio: float
    head_orientation_summary: str
    eye_contact_indicator: str
    eye_contact_score: Optional[float] = None
    dominant_observed_expression: Optional[str] = None
    analysis_engine: str
    limitations_notice: str


class InterviewReportOut(BaseModel):
    id: str
    user_id: str
    question_prompt: str
    audio_filename: str
    video_filename: Optional[str] = None
    transcript: str
    transcription_mode: str
    speech_metrics: SpeechMetricsOut
    facial_analysis: FacialAnalysisOut
    overall_communication_score: float
    improvement_suggestions: List[str]
    strengths: List[str]
    created_at: str


class InterviewReportsListResponse(BaseModel):
    reports: List[InterviewReportOut]
    total: int


# ============================================================================
# Dashboard Schemas
# ============================================================================


class TrendPoint(BaseModel):
    label: str
    fluency_score: float
    words_per_minute: float
    overall_score: float


class DashboardStatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    total_conversations: int
    total_questions_asked: int
    total_interviews: int
    average_wpm: float
    average_fluency_score: float
    average_overall_score: float
    recent_documents: List[DocumentOut]
    recent_reports: List[InterviewReportOut]
    interview_trend: List[TrendPoint]
    system_status: Dict[str, Any]
