"""Trabajadores, trabajo realizado, entrega con firma y correcciones."""

import base64
import io
import struct
import zlib
from datetime import datetime, timezone
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from openpyxl import load_workbook
from sqlalchemy import select

from app.models import OutboxEvent
from tests.helpers import (
    ORG_A,
    ORG_B,
    ORG_C,
    USER_B,
    add_vehicle,
    create_request,
    identity_headers,
    transition,
)

PROVIDER = identity_headers(organization_id=ORG_B, user_id=USER_B)
OPERATOR = identity_headers(organization_id=ORG_B, user_id=USER_B, role="OPERATOR")
TODAY = datetime.now(timezone.utc).astimezone(ZoneInfo("America/Guayaquil")).date().isoformat()


def png(width: int = 300, height: int = 100) -> str:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    pixels = zlib.compress((b"\0" + b"\xff" * width) * height)
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    content = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels)
    return base64.b64encode(content + chunk(b"IEND", b"")).decode()


async def add_worker(client, name="Ana Pérez", headers=PROVIDER) -> dict:
    response = await client.post("/v1/trabajadores", json={"full_name": name}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def register(client, order, worker, headers=OPERATOR, **changes):
    body = {"worker_id": worker["id"], "service": "Lavado completo", "vehicle_color": "Rojo"}
    return await client.put(
        f"/v1/ordenes/{order['id']}/trabajo", json=body | changes, headers=headers
    )


async def deliver(client, order, headers=OPERATOR, signature=None, name="Luis Vega"):
    body = {
        "signer_name": name,
        "signer_type": "COMPANY_EMPLOYEE",
        "signature_png": signature or png(),
    }
    return await client.post(f"/v1/ordenes/{order['id']}/entrega", json=body, headers=headers)


async def correct(client, order, headers=PROVIDER, **body):
    extra = {"Idempotency-Key": body.pop("key")} if "key" in body else {}
    return await client.post(
        f"/v1/ordenes/{order['id']}/correcciones", json=body, headers=headers | extra
    )


async def completed_order(client, upstreams) -> dict:
    order = await create_request(client, vehicle_id=add_vehicle(upstreams))
    for status in ("ACCEPTED", "IN_PROGRESS", "COMPLETED"):
        assert (await transition(client, order["id"], status)).status_code == 200
    return order


async def delivered_order(client, upstreams, **work) -> tuple[dict, dict]:
    order, worker = await completed_order(client, upstreams), await add_worker(client)
    assert (await register(client, order, worker, **work)).status_code == 200
    response = await deliver(client, order)
    assert response.status_code == 200, response.text
    return response.json(), worker


async def test_workers_are_unique_and_isolated_per_organization(client):
    worker = await add_worker(client)
    again = await client.post("/v1/trabajadores", json={"full_name": " ana  PÉREZ "}, headers=PROVIDER)
    assert again.status_code == 409
    await add_worker(client, headers=identity_headers(organization_id=ORG_C))
    assert (
        await client.post("/v1/trabajadores", json={"full_name": "Otro"}, headers=OPERATOR)
    ).status_code == 403

    off = await client.patch(f"/v1/trabajadores/{worker['id']}", json={"is_active": False}, headers=PROVIDER)
    assert off.json()["is_active"] is False
    assert (await client.get("/v1/trabajadores?active=true", headers=OPERATOR)).json() == []
    foreign = await client.patch(
        f"/v1/trabajadores/{worker['id']}", json={"is_active": True}, headers=identity_headers()
    )
    assert foreign.status_code == 404


async def test_work_rules(client, upstreams):
    worker = await add_worker(client)
    order = await create_request(client, vehicle_id=add_vehicle(upstreams))
    assert order["vehicle_plate"] == "PBA-1234" and order["vehicle_model"] == "Toyota Corolla"
    assert (await register(client, order, worker)).status_code == 409  # aún no se acepta
    await transition(client, order["id"], "ACCEPTED")

    first = await register(client, order, worker, has_baby_seat=True)
    again = await register(client, order, worker, has_baby_seat=True)
    assert first.json()["worker_name"] == "Ana Pérez" and first.json()["has_baby_seat"] is True
    assert first.json()["version"] == again.json()["version"] == 3
    assert (await register(client, order, worker, headers=identity_headers())).status_code == 403

    other = await add_worker(client, "Beto Ruiz")
    await client.patch(f"/v1/trabajadores/{other['id']}", json={"is_active": False}, headers=PROVIDER)
    assert (await register(client, order, other)).status_code == 409


async def test_delivery_needs_completed_work_and_signature(client, upstreams):
    order, worker = await completed_order(client, upstreams), await add_worker(client)
    assert "quién hizo" in (await deliver(client, order)).json()["detail"]
    await register(client, order, worker)
    fake = base64.b64encode(b"x" * 100).decode()
    assert (await deliver(client, order, signature=fake)).status_code == 422
    assert (await deliver(client, order, headers=identity_headers())).status_code == 403

    upstreams.storage.down = True
    assert (await deliver(client, order)).status_code == 503
    pending = await client.get("/v1/ordenes?status=COMPLETED&delivered=false", headers=PROVIDER)
    assert [o["id"] for o in pending.json()] == [order["id"]]
    upstreams.storage.down = False

    first, again = await deliver(client, order), await deliver(client, order)
    assert first.status_code == again.status_code == 200
    assert first.json()["version"] == again.json()["version"]
    assert (await deliver(client, order, name="Otra Persona")).status_code == 409
    assert (await register(client, order, worker, vehicle_color="Azul")).status_code == 409

    path = f"/v1/ordenes/{order['id']}/firma"
    signature = await client.get(path, headers=identity_headers())  # también la dueña
    assert signature.content == base64.b64decode(png())
    foreign = await client.get(path, headers=identity_headers(organization_id=ORG_C))
    assert foreign.status_code == 404


async def test_corrections_keep_every_previous_value(client, upstreams, session_factory):
    order, _ = await delivered_order(client, upstreams)
    other = await add_worker(client, "Beto Ruiz")
    change = {"reason": "Se anotó mal el trabajador", "worker_id": other["id"], "key": "correccion-1"}

    assert (await correct(client, order, headers=OPERATOR, **change)).status_code == 403
    first, again = await correct(client, order, **change), await correct(client, order, **change)
    assert first.status_code == 201 and first.json()["version"] == again.json()["version"]
    assert first.json()["changes"] == {"worker_name": {"from": "Ana Pérez", "to": "Beto Ruiz"}}
    reused = await correct(client, order, **change | {"reason": "Otro motivo"})
    assert reused.status_code == 422
    assert (await correct(client, order, reason="Sin cambios", service="Lavado completo")).status_code == 422
    await correct(client, order, reason="El color era otro", vehicle_color="Vino")

    listed = await client.get(f"/v1/ordenes/{order['id']}/correcciones", headers=identity_headers())
    assert [c["reason"] for c in listed.json()] == ["Se anotó mal el trabajador", "El color era otro"]
    current = await client.get(f"/v1/ordenes/{order['id']}", headers=PROVIDER)
    assert current.json()["worker_name"] == "Beto Ruiz"

    async with session_factory() as s:
        events = [e.payload for e in await s.scalars(select(OutboxEvent).order_by(OutboxEvent.lamport))]
    assert [e["type"] for e in events][-4:] == [
        "orden.trabajo-registrado", "orden.entregada", "orden.corregida", "orden.corregida",
    ]
    # Los eventos no llevan nombres de personas.
    assert not any(name in str(events) for name in ("Ana Pérez", "Beto Ruiz", "Luis Vega"))


async def test_correction_requires_a_delivered_order(client, upstreams):
    order = await completed_order(client, upstreams)
    assert (await correct(client, order, reason="Todavía no", service="Otro")).status_code == 409


async def report(client, headers=PROVIDER, **params):
    return await client.get(
        "/v1/reportes/ordenes.xlsx", params={"from": TODAY, "to": TODAY} | params, headers=headers
    )


def rows(book, name):
    return [list(row) for row in book[name].iter_rows(min_row=4, values_only=True)]


async def test_report_contains_orders_signatures_and_corrections(client, upstreams):
    order, _ = await delivered_order(client, upstreams, service='=HYPERLINK("http://x")')
    await correct(client, order, reason="El color era otro", vehicle_color="Vino")
    await completed_order(client, upstreams)

    response = await report(client)
    assert response.status_code == 200, response.text
    book = load_workbook(io.BytesIO(response.content))
    assert book.sheetnames == ["Resumen", "Detalle", "Firmas", "Correcciones"]
    assert rows(book, "Resumen")[1] == ["TOTAL", 2, 1, 1, 0]
    first, second = rows(book, "Detalle")
    assert first[2:4] == ["Empresa a", "PBA-1234"]
    assert first[9:11] == ["Ana Pérez", "Entregado"] and second[10] == "Pendiente de entrega"
    # Un texto que empieza por "=" se guarda como texto, no como fórmula.
    assert book["Detalle"]["I4"].data_type == "s"
    with ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.read("xl/media/image1.png") == base64.b64decode(png())
    assert rows(book, "Correcciones")[0][3:7] == ["Color", "Rojo", "Vino", "El color era otro"]


async def test_report_limits_and_degradation(client, upstreams):
    await delivered_order(client, upstreams)
    assert (await report(client, headers=OPERATOR)).status_code == 403
    assert (await report(client, to="2020-01-01")).status_code == 422
    assert (await report(client, **{"from": "2020-01-01"})).status_code == 422

    upstreams.storage.down = True
    book = load_workbook(io.BytesIO((await report(client)).content))
    assert rows(book, "Firmas")[0][5] == "Firma no disponible"

    foreign = await report(client, headers=identity_headers(organization_id=ORG_C))
    assert rows(load_workbook(io.BytesIO(foreign.content)), "Detalle") == []
    probe = await report(client, headers=identity_headers(organization_id=ORG_C), organization_id=ORG_A)
    title = load_workbook(io.BytesIO(probe.content))["Resumen"]["A2"].value
    assert "Empresa a" not in title  # no revela el nombre de una empresa ajena
