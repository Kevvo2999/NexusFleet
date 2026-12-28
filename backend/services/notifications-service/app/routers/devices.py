"""Dispositivos del usuario que reciben notificaciones push."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.deps import CurrentIdentity, DbSession
from app.events.ids import new_id
from app.models import Device
from app.schemas.notifications import DeviceRegisterRequest, DeviceResponse

router = APIRouter(prefix="/dispositivos", tags=["devices"])


@router.post("", response_model=DeviceResponse, summary="Registrar o renovar el token de FCM")
async def register_device(
    payload: DeviceRegisterRequest, identity: CurrentIdentity, db: DbSession
):
    """Idempotente. Si otro usuario inicia sesión en el teléfono, el token pasa a él."""
    query = select(Device).where(Device.token == payload.token)
    device = await db.scalar(query)
    if device is None:
        device = Device(id=new_id("dev"), token=payload.token)
        _assign(device, payload, identity)
        db.add(device)
        try:
            await db.commit()
            return device
        except IntegrityError:
            # Otra petición registró el mismo token a la vez.
            await db.rollback()
            device = (await db.scalars(query)).one()
    _assign(device, payload, identity)
    await db.commit()
    return device


def _assign(device: Device, payload: DeviceRegisterRequest, identity: CurrentIdentity) -> None:
    device.platform = payload.platform
    device.user_id = identity.user_id
    device.organization_id = identity.organization_id
    device.updated_at = datetime.now(timezone.utc)


@router.get("", response_model=list[DeviceResponse], summary="Dispositivos del usuario actual")
async def list_devices(identity: CurrentIdentity, db: DbSession):
    return (
        await db.scalars(
            select(Device)
            .where(
                Device.user_id == identity.user_id,
                Device.organization_id == identity.organization_id,
            )
            .order_by(Device.id)
        )
    ).all()


@router.delete(
    "/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Dejar de recibir push en un dispositivo (al cerrar sesión)",
)
async def delete_device(device_id: str, identity: CurrentIdentity, db: DbSession) -> Response:
    device = await db.get(Device, device_id)
    if (
        device is None
        or device.user_id != identity.user_id
        or device.organization_id != identity.organization_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dispositivo no encontrado."
        )
    await db.delete(device)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
