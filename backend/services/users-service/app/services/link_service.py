"""Vínculos entre organizaciones (renta ↔ lavado/taller)."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LinkStatus, Organization, OrganizationLink
from app.schemas.links import OrganizationLinkCreateRequest


async def list_links(db: AsyncSession, organization_id: UUID) -> list[OrganizationLink]:
    result = await db.execute(
        select(OrganizationLink)
        .where(
            or_(
                OrganizationLink.requester_org_id == organization_id,
                OrganizationLink.provider_org_id == organization_id,
            )
        )
        .order_by(OrganizationLink.created_at)
    )
    return list(result.scalars().all())


async def has_active_link(
    db: AsyncSession, requester_org_id: UUID, provider_org_id: UUID
) -> bool:
    """Comprueba si existe un vínculo ACTIVE entre dos organizaciones activas."""
    result = await db.execute(
        select(OrganizationLink.id)
        .join(
            Organization,
            Organization.id == OrganizationLink.provider_org_id,
        )
        .where(
            OrganizationLink.requester_org_id == requester_org_id,
            OrganizationLink.provider_org_id == provider_org_id,
            OrganizationLink.status == LinkStatus.ACTIVE,
            Organization.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none() is not None


async def create_link(
    db: AsyncSession,
    requester_org_id: UUID,
    payload: OrganizationLinkCreateRequest,
) -> OrganizationLink:
    if payload.provider_org_id == requester_org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes vincular una organización consigo misma.",
        )

    provider = await db.get(Organization, payload.provider_org_id)
    if provider is None or not provider.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organización destino no encontrada.",
        )

    existing = await db.execute(
        select(OrganizationLink.id).where(
            OrganizationLink.requester_org_id == requester_org_id,
            OrganizationLink.provider_org_id == payload.provider_org_id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El vínculo ya existe.",
        )

    link = OrganizationLink(
        requester_org_id=requester_org_id,
        provider_org_id=payload.provider_org_id,
        status=LinkStatus.ACTIVE,
    )
    db.add(link)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El vínculo ya existe.",
        ) from exc

    await db.refresh(link)
    return link
