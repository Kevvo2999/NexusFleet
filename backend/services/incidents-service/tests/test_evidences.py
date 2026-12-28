"""Subida directa a MinIO, verificación, deduplicación y aislamiento."""

from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.models import OutboxEvent
from tests.helpers import ORDER_ID, ORG_OTHER, ORG_RENT, ORG_WASH, PHOTO, SHA256, create, headers, move

BODY = {
    "sha256": SHA256,
    "filename": "puerta.jpg",
    "content_type": "image/jpeg",
    "size_bytes": len(PHOTO),
}


async def announce(client, incident_id, org=ORG_RENT, **changes):
    return await client.post(
        f"/v1/incidentes/{incident_id}/evidencias", json={**BODY, **changes}, headers=headers(org)
    )


async def confirm(client, incident_id, evidence_id, org=ORG_RENT):
    return await client.post(
        f"/v1/incidentes/{incident_id}/evidencias/{evidence_id}/confirmacion", headers=headers(org)
    )


async def upload(client, deps, incident_id, org=ORG_RENT) -> dict:
    evidence = (await announce(client, incident_id, org)).json()["evidence"]
    deps.storage.objects[f"{ORG_RENT}/blobs/{SHA256}.jpg"] = (SHA256, len(PHOTO))
    return (await confirm(client, incident_id, evidence["id"], org)).json()


async def test_upload_url_is_signed_for_exactly_that_file(client):
    incident = await create(client)
    body = (await announce(client, incident["id"])).json()

    assert body["evidence"]["status"] == "PENDING" and body["evidence"]["download_url"] is None
    url = urlparse(body["upload"]["url"])
    assert url.netloc == "localhost:9000"  # dirección pública, no la interna
    assert url.path == f"/nexus-evidencias/{ORG_RENT}/blobs/{SHA256}.jpg"
    signed = parse_qs(url.query)["X-Amz-SignedHeaders"][0].split(";")
    assert {"content-length", "content-type", "x-amz-checksum-sha256"} <= set(signed)


async def test_confirm_requires_the_real_file(client, deps, session_factory):
    incident = await create(client)
    evidence = (await announce(client, incident["id"])).json()["evidence"]

    assert (await confirm(client, incident["id"], evidence["id"])).status_code == 409
    deps.storage.down = True
    assert (await confirm(client, incident["id"], evidence["id"])).status_code == 503
    deps.storage.down = False

    ready = await upload(client, deps, incident["id"])
    assert ready["id"] == evidence["id"] and ready["status"] == "READY" and ready["download_url"]
    assert (await confirm(client, incident["id"], evidence["id"])).status_code == 200  # idempotente
    async with session_factory() as s:
        types = list(await s.scalars(select(OutboxEvent.event_type).order_by(OutboxEvent.lamport)))
    assert types == ["incidente.reportado", "incidente.evidencia-agregada"]


async def test_same_file_is_stored_once_per_owner(client, deps):
    first, second = await create(client), await create(client)
    await upload(client, deps, first["id"])

    repeated = (await announce(client, second["id"])).json()
    assert repeated["upload"] is None and repeated["evidence"]["status"] == "READY"
    current = (await client.get(f"/v1/incidentes/{second['id']}", headers=headers())).json()
    assert current["version"] == 2


async def test_evidences_are_isolated_between_organizations(client, deps):
    incident = await create(client, org=ORG_WASH, order_id=ORDER_ID)
    evidence = await upload(client, deps, incident["id"], org=ORG_WASH)

    path = f"/v1/incidentes/{incident['id']}/evidencias"
    assert len((await client.get(path, headers=headers(ORG_RENT))).json()) == 1
    assert (await client.get(path, headers=headers(ORG_OTHER))).status_code == 404
    assert (await confirm(client, incident["id"], evidence["id"], ORG_OTHER)).status_code == 404


async def test_single_evidence(client, deps):
    incident, other = await create(client), await create(client)
    ready = await upload(client, deps, incident["id"])

    path = f"/v1/incidentes/{incident['id']}/evidencias/{ready['id']}"
    assert (await client.get(path, headers=headers())).json()["status"] == "READY"
    assert (await client.get(path, headers=headers(ORG_OTHER))).status_code == 404
    foreign = f"/v1/incidentes/{other['id']}/evidencias/{ready['id']}"
    assert (await client.get(foreign, headers=headers())).status_code == 404


async def test_rejects_big_files_other_types_and_closed_incidents(client):
    incident = await create(client)
    assert (await announce(client, incident["id"], size_bytes=60 * 1024 * 1024)).status_code == 413
    assert (await announce(client, incident["id"], content_type="text/html")).status_code == 422
    assert (await announce(client, incident["id"], sha256="../otro")).status_code == 422

    await move(client, incident["id"], "DISMISSED")
    assert (await announce(client, incident["id"])).status_code == 409
