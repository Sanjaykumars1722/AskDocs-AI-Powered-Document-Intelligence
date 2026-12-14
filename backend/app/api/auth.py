"""Authentication and profile management endpoints."""

from fastapi import APIRouter, Depends, status

from app.api.deps import get_current_user
from app.models.schemas import (
    AuthResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserPublic,
    UserRegisterRequest,
)
from app.services.auth_service import login_user, register_user, update_user_profile

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterRequest) -> AuthResponse:
    return await register_user(payload)


@router.post("/login", response_model=AuthResponse)
async def login(payload: UserLoginRequest) -> AuthResponse:
    return await login_user(payload)


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: UserPublic = Depends(get_current_user)) -> UserPublic:
    return current_user


@router.patch("/me", response_model=UserPublic)
async def patch_me(
    payload: UserProfileUpdateRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    return await update_user_profile(current_user.id, payload)
