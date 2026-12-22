"""Endpoints públicos de autenticación."""

from fastapi import APIRouter, status

from app.core.deps import DbSession
from app.schemas.auth import (
    AccessTokenResponse,
    FirebaseLoginRequest,
    LoginRequest,
    RefreshRequest,
    RegisterOrganizationRequest,
    TokenResponse,
)
from app.schemas.organizations import RegisterOrganizationResponse
from app.services import auth_service, organization_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register-organization",
    response_model=RegisterOrganizationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_organization(
    payload: RegisterOrganizationRequest, db: DbSession
) -> RegisterOrganizationResponse:
    organization, admin = await organization_service.register_organization(db, payload)
    return RegisterOrganizationResponse(organization=organization, user=admin)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = await auth_service.authenticate(db, payload)
    return auth_service.issue_tokens(user)


@router.post("/firebase", response_model=TokenResponse)
async def firebase_login(
    payload: FirebaseLoginRequest, db: DbSession
) -> TokenResponse:
    """Intercambia un ID token de Firebase por los JWT propios de NEXUS FLEET."""
    user = await auth_service.authenticate_firebase(db, payload.id_token)
    return auth_service.issue_tokens(user)


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(payload: RefreshRequest, db: DbSession) -> AccessTokenResponse:
    return await auth_service.refresh_access_token(db, payload)
