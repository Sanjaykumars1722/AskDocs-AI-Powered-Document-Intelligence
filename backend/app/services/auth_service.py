"""Authentication and user profile service."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import HTTPException, status

from app.core.database import db_manager
from app.core.security import create_access_token, hash_password, verify_password
from app.models.schemas import (
    AuthResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserPublic,
    UserRegisterRequest,
)


def _to_user_public(doc: Dict[str, Any]) -> UserPublic:
    return UserPublic(
        id=str(doc["_id"]),
        email=doc["email"],
        full_name=doc["full_name"],
        target_role=doc.get("target_role", "Software Engineer"),
        preferred_interview_focus=doc.get(
            "preferred_interview_focus", "Technical & Behavioral Clarity"
        ),
        created_at=doc["created_at"],
    )


async def register_user(payload: UserRegisterRequest) -> AuthResponse:
    users = db_manager.collection("users")
    normalized_email = payload.email.strip().lower()

    existing = await users.find_one({"email": normalized_email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    user_id = str(uuid.uuid4())
    user_doc = {
        "_id": user_id,
        "email": normalized_email,
        "full_name": payload.full_name.strip(),
        "password_hash": hash_password(payload.password),
        "target_role": "Software Engineer",
        "preferred_interview_focus": "Technical & Behavioral Clarity",
        "created_at": now_iso,
    }
    await users.insert_one(user_doc)

    token = create_access_token(subject=user_id, extra_claims={"email": normalized_email})
    return AuthResponse(access_token=token, user=_to_user_public(user_doc))


async def login_user(payload: UserLoginRequest) -> AuthResponse:
    users = db_manager.collection("users")
    normalized_email = payload.email.strip().lower()
    user_doc = await users.find_one({"email": normalized_email})

    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(subject=str(user_doc["_id"]), extra_claims={"email": normalized_email})
    return AuthResponse(access_token=token, user=_to_user_public(user_doc))


async def get_user_by_id(user_id: str) -> UserPublic:
    users = db_manager.collection("users")
    user_doc = await users.find_one({"_id": user_id})
    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return _to_user_public(user_doc)


async def update_user_profile(user_id: str, payload: UserProfileUpdateRequest) -> UserPublic:
    users = db_manager.collection("users")
    updates: Dict[str, Any] = {}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name.strip()
    if payload.target_role is not None:
        updates["target_role"] = payload.target_role.strip()
    if payload.preferred_interview_focus is not None:
        updates["preferred_interview_focus"] = payload.preferred_interview_focus.strip()

    if updates:
        await users.update_one({"_id": user_id}, {"$set": updates})

    return await get_user_by_id(user_id)
