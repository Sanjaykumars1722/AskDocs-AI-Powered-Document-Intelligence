"""RAG question-answering and conversation history endpoints."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.schemas import (
    ChatAskRequest,
    ChatAskResponse,
    ChatHistoryResponse,
    UserPublic,
)
from app.services.chat_service import (
    ask_document_question,
    delete_user_conversation,
    get_user_chat_history,
)

router = APIRouter(prefix="/chat", tags=["RAG Chat"])


@router.post("/ask", response_model=ChatAskResponse)
async def ask_question(
    payload: ChatAskRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> ChatAskResponse:
    return await ask_document_question(current_user.id, payload)


@router.get("/history", response_model=ChatHistoryResponse)
async def chat_history(
    current_user: UserPublic = Depends(get_current_user),
) -> ChatHistoryResponse:
    conversations = await get_user_chat_history(current_user.id)
    return ChatHistoryResponse(conversations=conversations, total=len(conversations))


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> dict:
    await delete_user_conversation(current_user.id, conversation_id)
    return {"message": "Conversation deleted successfully.", "conversation_id": conversation_id}
