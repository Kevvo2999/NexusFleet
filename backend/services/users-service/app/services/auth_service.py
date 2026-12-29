"""Autenticación: login, emisión y renovación de tokens."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.firebase import (
    FirebaseTokenError,
    FirebaseUnavailableError,
    verify_id_token,
)
from app.core.security import (
    TokenError,
    access_token_expires_in,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import Organization, User
from app.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
)

GENERIC_LOGIN_ERROR = "Email o contraseña incorrectos."

# Hash de referencia para igualar el coste cuando el email no existe.
_DUMMY_PASSWORD_HASH = hash_password("nexus-dummy-password")


async def authenticate(
    db: AsyncSession, payload: LoginRequest
) -> User:
    """Valida credenciales sin revelar si el email existe."""
    result = await db.execute(
        select(User)
        .join(Organization, Organization.id == User.organization_id)
        .where(
            User.email == payload.email.lower().strip(),
            User.is_active.is_(True),
            Organization.is_active.is_(True),
        )
    )
    user = result.scalar_one_or_none()

    # Si el usuario no existe se ejecuta igualmente una verificación de hash
    # ficticia para no filtrar información por el tiempo de respuesta.
    if user is None or user.password_hash is None:
        verify_password(
            payload.password.get_secret_value(),
            _DUMMY_PASSWORD_HASH,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_LOGIN_ERROR,
        )

    if not verify_password(
        payload.password.get_secret_value(), user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_LOGIN_ERROR,
        )

    return user


GENERIC_FIREBASE_ERROR = "No fue posible validar la sesión de Firebase."


async def authenticate_firebase(db: AsyncSession, id_token: str) -> User:
    """Valida un ID token de Firebase y devuelve el usuario enlazado.

    Firebase solo prueba la identidad (quién es). La organización y el rol
    siempre salen de users_db: un usuario de Firebase que no exista aquí no
    obtiene acceso.
    """
    try:
        claims = await verify_id_token(id_token)
    except FirebaseUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La autenticación con Firebase no está disponible.",
        ) from exc
    except FirebaseTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_FIREBASE_ERROR,
        ) from exc

    firebase_uid = claims["sub"]
    email = (claims.get("email") or "").lower().strip()

    active = (User.is_active.is_(True), Organization.is_active.is_(True))
    base = select(User).join(Organization, Organization.id == User.organization_id)

    # 1) Usuario ya enlazado a este UID de Firebase.
    result = await db.execute(base.where(User.firebase_uid == firebase_uid, *active))
    user = result.scalar_one_or_none()
    if user is not None:
        return user

    # 2) Primer inicio de sesión: se enlaza por correo solo si la cuenta ya
    #    existe en NEXUS FLEET, está activa y aún no tiene otro UID asignado.
    #    El correo debe estar verificado: cualquiera puede crear en Firebase una
    #    cuenta con un correo ajeno, y así tomaría la de otra persona.
    if email and claims.get("email_verified") is True:
        result = await db.execute(
            base.where(User.email == email, User.firebase_uid.is_(None), *active)
        )
        user = result.scalar_one_or_none()
        if user is not None:
            user.firebase_uid = firebase_uid
            await db.commit()
            await db.refresh(user)
            return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=GENERIC_FIREBASE_ERROR,
    )


def issue_tokens(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
        expires_in=access_token_expires_in(),
    )


async def refresh_access_token(
    db: AsyncSession, payload: RefreshRequest
) -> AccessTokenResponse:
    try:
        claims = decode_token(payload.refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token inválido o expirado.",
        ) from exc

    result = await db.execute(
        select(User)
        .join(Organization, Organization.id == User.organization_id)
        .where(
            User.id == claims["sub"],
            User.organization_id == claims["organization_id"],
            User.is_active.is_(True),
            Organization.is_active.is_(True),
        )
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token inválido o expirado.",
        )

    return AccessTokenResponse(
        access_token=create_access_token(user),
        expires_in=access_token_expires_in(),
    )
