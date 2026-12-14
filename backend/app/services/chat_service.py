"""Chat conversation and RAG question-answering service."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import HTTPException, status

from app.core.database import db_manager
from app.models.schemas import (
    ChatAskRequest,
    ChatAskResponse,
    ChatMessageOut,
    ConversationOut,
    SourceReference,
)
from app.rag.pipeline import answer_question_with_rag


def _to_message_out(msg: Dict[str, Any]) -> ChatMessageOut:
    sources = [SourceReference(**s) for s in msg.get("sources", [])]
    return ChatMessageOut(
        id=msg["id"],
        role=msg["role"],
        content=msg["content"],
        sources=sources,
        grounded=bool(msg.get("grounded", True)),
        created_at=msg["created_at"],
    )


def _to_conversation_out(conv: Dict[str, Any]) -> ConversationOut:
    return ConversationOut(
        id=str(conv["_id"]),
        title=conv.get("title", "New Conversation"),
        created_at=conv["created_at"],
        updated_at=conv["updated_at"],
        messages=[_to_message_out(m) for m in conv.get("messages", [])],
    )


async def ask_document_question(user_id: str, payload: ChatAskRequest) -> ChatAskResponse:
    conversations = db_manager.collection("conversations")
    now_iso = datetime.now(timezone.utc).isoformat()
    question_text = payload.question.strip()

    conv_doc = None
    if payload.conversation_id:
        conv_doc = await conversations.find_one(
            {"_id": payload.conversation_id, "user_id": user_id}
        )
        if not conv_doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )

    # Verify requested document_ids belong to user if provided
    if payload.document_ids:
        user_docs = await db_manager.collection("documents").find(
            {"user_id": user_id, "_id": {"$in": payload.document_ids}}
        ).to_list(length=100)
        allowed_ids = [str(d["_id"]) for d in user_docs]
        if not allowed_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected documents were not found for your account.",
            )
    else:
        allowed_ids = None

    prior_messages = [
        {"role": m["role"], "content": m["content"]}
        for m in (conv_doc.get("messages", []) if conv_doc else [])
    ]

    rag_result = answer_question_with_rag(
        user_id=user_id,
        question=question_text,
        document_ids=allowed_ids,
        top_k=payload.top_k,
        chat_history=prior_messages,
    )

    user_msg = {
        "id": str(uuid.uuid4()),
        "role": "user",
        "content": question_text,
        "sources": [],
        "grounded": True,
        "created_at": now_iso,
    }
    assistant_msg = {
        "id": str(uuid.uuid4()),
        "role": "assistant",
        "content": rag_result["answer"],
        "sources": rag_result["sources"],
        "grounded": rag_result["grounded"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    if conv_doc is None:
        conv_id = str(uuid.uuid4())
        title = question_text[:52] + ("..." if len(question_text) > 52 else "")
        new_conv = {
            "_id": conv_id,
            "user_id": user_id,
            "title": title,
            "created_at": now_iso,
            "updated_at": assistant_msg["created_at"],
            "messages": [user_msg, assistant_msg],
        }
        await conversations.insert_one(new_conv)
    else:
        conv_id = str(conv_doc["_id"])
        title = conv_doc.get("title", "Conversation")
        await conversations.update_one(
            {"_id": conv_id, "user_id": user_id},
            {
                "$push": {"messages": {"$each": [user_msg, assistant_msg]}},
                "$set": {"updated_at": assistant_msg["created_at"]},
            },
        )

    return ChatAskResponse(
        conversation_id=conv_id,
        title=title,
        user_message=_to_message_out(user_msg),
        assistant_message=_to_message_out(assistant_msg),
        mode=rag_result["mode"],
    )


async def get_user_chat_history(user_id: str) -> List[ConversationOut]:
    cursor = db_manager.collection("conversations").find({"user_id": user_id}).sort("updated_at", -1)
    convs = await cursor.to_list(length=100)
    return [_to_conversation_out(c) for c in convs]


async def delete_user_conversation(user_id: str, conversation_id: str) -> None:
    res = await db_manager.collection("conversations").delete_one(
        {"_id": conversation_id, "user_id": user_id}
    )
    if res.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
