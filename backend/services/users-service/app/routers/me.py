"""Perfil del usuario autenticado."""

from fastapi import APIRouter

from app.core.deps import CurrentUser
from app.models import User
from app.schemas.users import UserRead

router = APIRouter(tags=["users"])


@router.get("/usuarios/yo", response_model=UserRead)
async def read_me(user: CurrentUser) -> User:
    return user
