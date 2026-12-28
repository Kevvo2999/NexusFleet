"""Sucursales de una organización.

El nombre es un atributo: puede cambiar y solo es único dentro de su empresa,
sin distinguir mayúsculas ni espacios repetidos. Las demás entidades guardan el
identificador ``suc-``, nunca el nombre.
"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Branch, Organization
from app.schemas.branches import BranchUpdateRequest


def _clean(name: str) -> tuple[str, str]:
    """Nombre sin espacios de más y su clave para comparar."""
    name = " ".join(name.split())
    return name, name.casefold()


async def _save(db: AsyncSession, branch: Branch) -> Branch:
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una sucursal con ese nombre.",
        ) from exc
    await db.refresh(branch)
    return branch


async def list_branches(
    db: AsyncSession, organization_id: str, *, active: bool | None = None
) -> list[Branch]:
    statement = select(Branch).where(Branch.organization_id == organization_id)
    if active is not None:
        statement = statement.where(Branch.is_active.is_(active))
    return list(await db.scalars(statement.order_by(Branch.name_key)))


async def get_branch(db: AsyncSession, organization_id: str, branch_id: str) -> Branch:
    branch = await db.get(Branch, branch_id)
    if branch is None or branch.organization_id != organization_id:
        # 404 intencional: no se revela la existencia de sucursales ajenas.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Sucursal no encontrada."
        )
    return branch


async def create_branch(db: AsyncSession, organization_id: str, name: str) -> Branch:
    name, key = _clean(name)
    branch = Branch(organization_id=organization_id, name=name, name_key=key)
    db.add(branch)
    return await _save(db, branch)


async def update_branch(
    db: AsyncSession, organization_id: str, branch_id: str, payload: BranchUpdateRequest
) -> Branch:
    branch = await get_branch(db, organization_id, branch_id)
    if payload.name is not None:
        branch.name, branch.name_key = _clean(payload.name)
    if payload.is_active is not None:
        branch.is_active = payload.is_active
    return await _save(db, branch)


async def resolve_branch(db: AsyncSession, organization_id: str, name: str) -> Branch:
    """Devuelve la sucursal con ese nombre y la crea si no existe. Es idempotente."""
    if await db.get(Organization, organization_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Organización no encontrada."
        )
    statement = select(Branch).where(
        Branch.organization_id == organization_id, Branch.name_key == _clean(name)[1]
    )
    branch = await db.scalar(statement)
    if branch is not None:
        return branch
    try:
        return await create_branch(db, organization_id, name)
    except HTTPException:  # otra petición la creó a la vez
        branch = await db.scalar(statement)
        if branch is None:
            raise
        return branch
