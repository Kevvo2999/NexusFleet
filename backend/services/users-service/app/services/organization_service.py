"""Servicios de organizaciones y su registro inicial."""

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import LinkStatus, Organization, OrganizationLink, User, UserRole
from app.schemas.auth import RegisterOrganizationRequest


async def get_organization(db: AsyncSession, organization_id: str) -> Organization:
    organization = await db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organización no encontrada.",
        )
    return organization


async def get_visible_organization(
    db: AsyncSession, viewer_org_id: str, organization_id: str
) -> Organization:
    if organization_id != viewer_org_id:
        link = OrganizationLink
        linked = await db.scalar(
            select(link.id).where(
                link.status == LinkStatus.ACTIVE,
                or_(
                    and_(
                        link.requester_org_id == viewer_org_id,
                        link.provider_org_id == organization_id,
                    ),
                    and_(
                        link.requester_org_id == organization_id,
                        link.provider_org_id == viewer_org_id,
                    ),
                ),
            ).limit(1)
        )
        if linked is None:
            # 404 intencional: no se revela que existe una empresa sin vínculo.
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organización no encontrada.",
            )
    return await get_organization(db, organization_id)


async def email_exists(db: AsyncSession, email: str) -> bool:
    result = await db.execute(select(User.id).where(User.email == email))
    return result.scalar_one_or_none() is not None


async def register_organization(
    db: AsyncSession, payload: RegisterOrganizationRequest
) -> tuple[Organization, User]:
    """Crea la organización y su primer usuario ADMIN en una sola transacción."""
    email = payload.email.lower().strip()
    if await email_exists(db, email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email.",
        )

    organization = Organization(
        name=payload.organization_name.strip(),
        type=payload.organization_type,
    )
    db.add(organization)
    await db.flush()

    admin = User(
        organization_id=organization.id,
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password.get_secret_value()),
        role=UserRole.ADMIN,
    )
    db.add(admin)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email.",
        ) from exc

    await db.refresh(organization)
    await db.refresh(admin)
    return organization, admin
