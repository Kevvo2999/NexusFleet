"""Reporte de servicios en Excel: resumen, detalle, firmas y correcciones."""

import asyncio
import io
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

import xlsxwriter
from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients import UpstreamError, UsersInternalClient
from app.core.config import Settings
from app.core.deps import Identity
from app.models import OrderCorrection, ServiceRequest, ServiceStatus, ServiceType
from app.services.work_service import png_size, signature_key
from app.storage import SignatureStorage, StorageUnavailable

MAX_DAYS = 366
IMAGE_BOX = (150, 48)  # píxeles disponibles para la firma dentro de la celda

STATUS_LABELS = {
    ServiceStatus.PENDING: "Pendiente",
    ServiceStatus.ACCEPTED: "Aceptada",
    ServiceStatus.IN_PROGRESS: "En proceso",
    ServiceStatus.COMPLETED: "Pendiente de entrega",
}
TYPE_LABELS = {ServiceType.WASH: "Lavado", ServiceType.MAINTENANCE: "Mantenimiento"}
FIELD_LABELS = {
    "worker_name": "Realizado por",
    "service": "Servicio",
    "vehicle_color": "Color",
    "has_baby_seat": "Silla para bebé",
}


@dataclass
class ReportData:
    start: date
    end: date
    zone: ZoneInfo
    title: str
    orders: list[ServiceRequest]
    corrections: list[OrderCorrection]
    organizations: dict[str, str]
    users: dict[str, str]
    signatures: dict[UUID, bytes] = field(default_factory=dict)

    def local(self, moment: datetime) -> datetime:
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        # Excel no admite zonas horarias: se escribe la hora local sin zona.
        return moment.astimezone(self.zone).replace(tzinfo=None)


async def build_report(
    db: AsyncSession,
    identity: Identity,
    users: UsersInternalClient,
    storage: SignatureStorage,
    settings: Settings,
    *,
    start: date,
    end: date,
    counterpart: UUID | None,
    request_id: str,
) -> bytes:
    if end < start:
        raise _invalid("La fecha final no puede ser anterior a la inicial.")
    if (end - start).days >= MAX_DAYS:
        raise _invalid("El período no puede superar un año.")

    zone = ZoneInfo(settings.report_timezone)
    org = identity.organization_id
    scope = or_(ServiceRequest.requester_org_id == org, ServiceRequest.provider_org_id == org)
    if counterpart is not None:
        scope = and_(
            scope,
            or_(
                ServiceRequest.requester_org_id == counterpart,
                ServiceRequest.provider_org_id == counterpart,
            ),
        )
    orders = list(
        await db.scalars(
            select(ServiceRequest)
            .where(
                scope,
                ServiceRequest.status.in_(STATUS_LABELS),
                ServiceRequest.created_at >= _utc(start, zone),
                ServiceRequest.created_at < _utc(end + timedelta(days=1), zone),
            )
            .order_by(ServiceRequest.created_at, ServiceRequest.id)
            .limit(settings.report_max_orders + 1)
        )
    )
    if len(orders) > settings.report_max_orders:
        raise _invalid(
            f"El período tiene más de {settings.report_max_orders} órdenes. Elige uno más corto."
        )
    corrections = list(
        await db.scalars(
            select(OrderCorrection)
            .where(OrderCorrection.service_request_id.in_([order.id for order in orders]))
            .order_by(OrderCorrection.corrected_at)
        )
    )

    organization_ids = {org} | {
        value for order in orders for value in (order.requester_org_id, order.provider_org_id)
    }
    if counterpart is not None:
        organization_ids.add(counterpart)
    user_ids = {order.registered_by for order in orders if order.registered_by} | {
        correction.corrected_by for correction in corrections
    }
    try:
        names = await users.get_names(organization_ids, user_ids, request_id)
    except UpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de usuarios no está disponible.",
            headers={"Retry-After": "5"},
        ) from exc

    organizations = names["organizations"]
    title = organizations.get(str(org), "Empresa")
    if counterpart is not None and orders:
        # Sin órdenes en común no se revela el nombre de la otra empresa.
        title += f" y {organizations.get(str(counterpart), 'otra empresa')}"
    data = ReportData(
        start, end, zone, title, orders, corrections, organizations, names["users"]
    )
    data.signatures = await _load_signatures(orders, storage)
    return await asyncio.to_thread(render, data)


def _invalid(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)


def _utc(day: date, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, zone).astimezone(timezone.utc)


async def _load_signatures(
    orders: list[ServiceRequest], storage: SignatureStorage
) -> dict[UUID, bytes]:
    """Si MinIO falla, el reporte sale igual con el texto "Firma no disponible"."""
    limit = asyncio.Semaphore(16)
    unavailable = False

    async def load(order: ServiceRequest) -> tuple[UUID, bytes] | None:
        nonlocal unavailable
        async with limit:
            if unavailable:
                return None  # no se espera otro plazo por cada firma
            try:
                return order.id, await storage.load(signature_key(order))
            except StorageUnavailable:
                unavailable = True
                return None

    delivered = [order for order in orders if order.delivered_at is not None]
    return dict(item for item in await asyncio.gather(*map(load, delivered)) if item)


def _status(order: ServiceRequest) -> str:
    return "Entregado" if order.delivered_at else STATUS_LABELS[order.status]


def _yes_no(value: bool | None) -> str:
    return "Sí" if value else "No"


class _Sheet:
    """Hoja con título, encabezados y filas del mismo estilo."""

    def __init__(self, book, name: str, title: str, subtitle: str, columns, formats) -> None:
        self.sheet = book.add_worksheet(name)
        self.formats = formats
        self.columns = columns
        self.row = 3
        last = len(columns) - 1
        self.sheet.merge_range(0, 0, 0, last, title, formats["title"])
        self.sheet.merge_range(1, 0, 1, last, "", formats["subtitle"])
        self.sheet.write_string(1, 0, subtitle, formats["subtitle"])
        for index, (label, width) in enumerate(columns):
            self.sheet.set_column(index, index, width)
            self.sheet.write_string(2, index, label, formats["header"])
        # Alturas fijas: las firmas se ubican sumando las filas anteriores.
        for row, height in enumerate((30, 20, 34)):
            self.sheet.set_row_pixels(row, height)
        self.sheet.freeze_panes(3, 0)
        self.sheet.set_landscape()
        self.sheet.fit_to_pages(1, 0)
        self.sheet.repeat_rows(2)

    def add(self, values: list, *, height: int | None = None, style: str = "cell") -> int:
        for index, value in enumerate(values):
            if isinstance(value, datetime):
                self.sheet.write_datetime(self.row, index, value, self.formats["moment"])
            elif isinstance(value, date):
                self.sheet.write_datetime(self.row, index, value, self.formats["day"])
            elif isinstance(value, int):
                self.sheet.write_number(self.row, index, value, self.formats[style])
            else:
                # Siempre como texto: un nombre que empiece por "=" no es una fórmula.
                self.sheet.write_string(self.row, index, value or "", self.formats[style])
        if height:
            self.sheet.set_row_pixels(self.row, height)
        self.row += 1
        return self.row - 1

    def add_filter(self) -> None:
        if self.row > 3:
            self.sheet.autofilter(2, 0, self.row - 1, len(self.columns) - 1)


def render(data: ReportData) -> bytes:
    output = io.BytesIO()
    book = xlsxwriter.Workbook(output, {"in_memory": True})
    cell = {"border": 1, "border_color": "#D1D5DB", "valign": "vcenter", "text_wrap": True}
    formats = {
        "title": book.add_format(
            {"bold": True, "font_size": 16, "font_color": "#FFFFFF", "bg_color": "#B3141F",
             "align": "center", "valign": "vcenter"}
        ),
        "subtitle": book.add_format({"italic": True, "align": "center", "bg_color": "#F4F4F5"}),
        "header": book.add_format(
            {**cell, "bold": True, "font_color": "#FFFFFF", "bg_color": "#27272A",
             "align": "center"}
        ),
        "cell": book.add_format(cell),
        "total": book.add_format({**cell, "bold": True, "bg_color": "#F4F4F5"}),
        "day": book.add_format({**cell, "num_format": "dd/mm/yyyy", "align": "center"}),
        "moment": book.add_format({**cell, "num_format": "dd/mm/yyyy hh:mm", "align": "center"}),
    }
    period = f"{data.start:%d/%m/%Y}"
    if data.end != data.start:
        period += f" al {data.end:%d/%m/%Y}"
    subtitle = f"{data.title} | {period}"

    _summary(book, data, subtitle, formats)
    _detail(book, data, subtitle, formats)
    _signatures(book, data, subtitle, formats)
    _corrections(book, data, subtitle, formats)
    book.close()
    return output.getvalue()


def _summary(book, data: ReportData, subtitle: str, formats: dict) -> None:
    columns = [("Fecha", 30), ("Total", 18), ("Entregados", 14), ("Pendientes", 14),
               ("Con silla para bebé", 20)]
    sheet = _Sheet(book, "Resumen", "REPORTE DE SERVICIOS DE VEHÍCULOS", subtitle, columns, formats)
    total, delivered, seats = Counter(), Counter(), Counter()
    for order in data.orders:
        day = data.local(order.created_at).date()
        total[day] += 1
        delivered[day] += order.delivered_at is not None
        seats[day] += bool(order.has_baby_seat)
    for day in sorted(total):
        sheet.add([day, total[day], delivered[day], total[day] - delivered[day], seats[day]])
    everything, done = total.total(), delivered.total()
    sheet.add(["TOTAL", everything, done, everything - done, seats.total()], style="total")

    sheet.row += 1
    waiting = sum(
        order.status == ServiceStatus.COMPLETED and order.delivered_at is None
        for order in data.orders
    )
    workers = {order.worker_id for order in data.orders if order.worker_id}
    sheet.add(["Listos, pendientes de entrega", waiting])
    sheet.add(["Trabajadores participantes", len(workers)])
    sheet.add(["Correcciones registradas", len(data.corrections)])
    sheet.add(["Generado", data.local(datetime.now(timezone.utc))])


def _detail(book, data: ReportData, subtitle: str, formats: dict) -> None:
    columns = [("N.º", 6), ("Fecha de ingreso", 17), ("Empresa", 24), ("Placa", 12),
               ("Modelo", 20), ("Color", 12), ("Silla para bebé", 10), ("Tipo", 15),
               ("Servicio", 32), ("Realizado por", 22), ("Estado", 20),
               ("Fecha de entrega", 17), ("Recibido por", 22), ("Cuenta de registro", 22),
               ("Corregido", 10)]
    sheet = _Sheet(book, "Detalle", "DETALLE DE SERVICIOS", subtitle, columns, formats)
    corrected = {correction.service_request_id for correction in data.corrections}
    for number, order in enumerate(data.orders, start=1):
        sheet.add([
            number,
            data.local(order.created_at),
            data.organizations.get(str(order.requester_org_id), ""),
            order.vehicle_plate,
            order.vehicle_model,
            order.vehicle_color,
            _yes_no(order.has_baby_seat),
            TYPE_LABELS[order.type],
            order.service,
            order.worker_name,
            _status(order),
            data.local(order.delivered_at) if order.delivered_at else "",
            order.signer_name,
            data.users.get(str(order.registered_by), ""),
            _yes_no(order.id in corrected),
        ])
    sheet.add_filter()


def _signatures(book, data: ReportData, subtitle: str, formats: dict) -> None:
    columns = [("N.º", 6), ("Placa", 12), ("Fecha de entrega", 17), ("Realizado por", 24),
               ("Recibido por", 24), ("Firma", 24)]
    sheet = _Sheet(book, "Firmas", "CONTROL DE ENTREGAS Y FIRMAS", subtitle, columns, formats)
    for number, order in enumerate(data.orders, start=1):
        if order.delivered_at is None:
            continue
        image = data.signatures.get(order.id)
        row = sheet.add(
            [number, order.vehicle_plate, data.local(order.delivered_at), order.worker_name,
             order.signer_name, "" if image else "Firma no disponible"],
            height=IMAGE_BOX[1] + 8,
        )
        if image:
            width, height = png_size(image)
            scale = min(IMAGE_BOX[0] / width, IMAGE_BOX[1] / height)
            sheet.sheet.insert_image(row, 5, f"{order.id}.png", {
                "image_data": io.BytesIO(image), "x_scale": scale, "y_scale": scale,
                "x_offset": 6, "y_offset": 4, "object_position": 1,
                "description": f"Firma de {order.signer_name}",
            })


def _corrections(book, data: ReportData, subtitle: str, formats: dict) -> None:
    columns = [("N.º de orden", 10), ("Placa", 12), ("Fecha", 17), ("Dato", 18), ("Antes", 28),
               ("Después", 28), ("Motivo", 40), ("Corregido por", 24)]
    sheet = _Sheet(book, "Correcciones", "CORRECCIONES DESPUÉS DE LA ENTREGA", subtitle, columns,
                   formats)
    numbered = {order.id: (number, order) for number, order in enumerate(data.orders, start=1)}
    for correction in data.corrections:
        number, order = numbered[correction.service_request_id]
        for name, change in correction.changes.items():
            before, after = (
                _yes_no(value) if name == "has_baby_seat" else value
                for value in (change["from"], change["to"])
            )
            sheet.add([
                number, order.vehicle_plate, data.local(correction.corrected_at),
                FIELD_LABELS[name], before, after, correction.reason,
                data.users.get(str(correction.corrected_by), ""),
            ])
    sheet.add_filter()
