"""Avisos de la organización (el gateway los expone en /v1/notificaciones)."""

from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import and_, exists, func, select
from sqlalchemy.exc import IntegrityError

from app.core.deps import CurrentIdentity, DbSession, Identity
from app.models import Notification, NotificationRead, PushDelivery
from app.schemas.notifications import NotificationPage, NotificationResponse

router = APIRouter(prefix="/notificaciones", tags=["notifications"])


def _read_by(identity: Identity):
    return exists().where(
        and_(
            NotificationRead.notification_id == Notification.id,
            NotificationRead.user_id == identity.user_id,
        )
    )


async def _responses(
    db: DbSession, rows: Sequence[tuple[Notification, bool]]
) -> list[NotificationResponse]:
    push: dict[str, dict[str, int]] = {}
    for notification_id, state, total in await db.execute(
        select(PushDelivery.notification_id, PushDelivery.status, func.count())
        .where(PushDelivery.notification_id.in_([n.id for n, _ in rows]))
        .group_by(PushDelivery.notification_id, PushDelivery.status)
    ):
        push.setdefault(notification_id, {})[state] = total

    return [
        NotificationResponse(
            id=n.id,
            event_type=n.event_type,
            entity_id=n.entity_id,
            version=n.entity_version,
            title=n.title,
            body=n.body,
            read=read,
            created_at=n.created_at,
            push=push.get(n.id, {}),
        )
        for n, read in rows
    ]


@router.get("", response_model=NotificationPage, summary="Avisos, del más reciente al más antiguo")
async def list_notifications(
    identity: CurrentIdentity,
    db: DbSession,
    unread: bool = Query(default=False, description="Solo los no leídos"),
    before: str | None = Query(default=None, max_length=48),
    limit: int = Query(default=50, ge=1, le=100),
):
    mine = Notification.organization_id == identity.organization_id
    is_read = _read_by(identity)
    query = select(Notification, is_read).where(mine)
    if unread:
        query = query.where(~is_read)
    if before:
        query = query.where(Notification.id < before)  # ntf- es UUID v7: ordena por tiempo
    rows = (await db.execute(query.order_by(Notification.id.desc()).limit(limit + 1))).all()
    page = rows[:limit]

    return NotificationPage(
        notifications=await _responses(db, page),
        unread=await db.scalar(
            select(func.count()).select_from(Notification).where(mine, ~is_read)
        ),
        next_before=page[-1][0].id if len(rows) > limit else None,
    )


async def _mark_read(db: DbSession, identity: Identity, notification_ids: list[str]) -> None:
    for notification_id in notification_ids:
        try:
            async with db.begin_nested():
                db.add(NotificationRead(notification_id=notification_id, user_id=identity.user_id))
        except IntegrityError:
            pass  # ya estaba leído
    await db.commit()


async def _get_notification(
    db: DbSession, identity: Identity, notification_id: str
) -> Notification:
    notification = await db.get(Notification, notification_id)
    if notification is None or notification.organization_id != identity.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aviso no encontrado.")
    return notification


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(notification_id: str, identity: CurrentIdentity, db: DbSession):
    notification = await _get_notification(db, identity, notification_id)
    read = await db.get(NotificationRead, (notification_id, identity.user_id))
    return (await _responses(db, [(notification, read is not None)]))[0]


@router.post("/leidas", status_code=status.HTTP_204_NO_CONTENT, summary="Marcar todo como leído")
async def read_all(identity: CurrentIdentity, db: DbSession) -> Response:
    ids = await db.scalars(
        select(Notification.id).where(
            Notification.organization_id == identity.organization_id, ~_read_by(identity)
        )
    )
    await _mark_read(db, identity, list(ids))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{notification_id}/leida",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Marcar un aviso como leído por el usuario actual",
)
async def read_one(notification_id: str, identity: CurrentIdentity, db: DbSession) -> Response:
    await _get_notification(db, identity, notification_id)
    await _mark_read(db, identity, [notification_id])
    return Response(status_code=status.HTTP_204_NO_CONTENT)
