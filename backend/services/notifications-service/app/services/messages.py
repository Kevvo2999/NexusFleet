"""Textos de los avisos según el evento y la organización que lo recibe."""

from typing import Any

SERVICE_NAMES = {"WASH": "lavado", "MAINTENANCE": "mantenimiento"}
ORDER_STATUS_NAMES = {
    "PENDING": "Pendiente",
    "ACCEPTED": "Aceptada",
    "IN_PROGRESS": "En proceso",
    "COMPLETED": "Completada",
    "REJECTED": "Rechazada",
    "CANCELLED": "Cancelada",
}


INCIDENT_STATUS_NAMES = {
    "REPORTED": "Reportado",
    "IN_REVIEW": "En revisión",
    "RESOLVED": "Resuelto",
    "CLOSED": "Cerrado",
    "DISMISSED": "Descartado",
}
SEVERITY_NAMES = {"LOW": "baja", "MEDIUM": "media", "HIGH": "alta", "CRITICAL": "crítica"}


def audience(event_type: str, data: dict[str, Any]) -> list[str]:
    """Organizaciones a las que interesa el evento."""
    if event_type.startswith("orden."):
        organizations = {data["requester_org_id"], data["provider_org_id"]}
    elif event_type.startswith("incidente."):
        organizations = {
            data["owner_org_id"], data.get("provider_org_id"), data.get("workshop_org_id")
        }
    else:
        organizations = set()
    return sorted(str(org) for org in organizations if org)


def entity_id(event_type: str, data: dict[str, Any]) -> str:
    return str(data["order_id"] if event_type.startswith("orden.") else data["incident_id"])


def render(event_type: str, data: dict[str, Any], organization_id: str) -> tuple[str, str] | None:
    """Devuelve (título, texto) o None si el evento no genera avisos."""
    if event_type == "orden.creada":
        service, order = _order(data)
        if organization_id == str(data["provider_org_id"]):
            return f"Nueva solicitud de {service}", f"{order}: esperando tu respuesta."
        return f"Solicitud de {service} enviada", f"{order}: esperando respuesta del proveedor."

    if event_type == "orden.estado-cambiado":
        service, order = _order(data)
        previous, current = _change(data, ORDER_STATUS_NAMES)
        body = f"{order}: pasó de {previous} a {current}.{_comment(data)}"
        return f"Solicitud de {service}: {current}", body

    if event_type == "orden.entregada":
        return f"Vehículo {data['plate'] or ''} entregado".replace("  ", " "), (
            f"{_order(data)[1]}: la entrega quedó firmada."
        )

    if event_type == "orden.corregida":
        return f"Corrección en {_order(data)[1].lower()}", f"Motivo: {data['reason']}"

    if event_type == "incidente.reportado":
        severity = SEVERITY_NAMES.get(data["severity"], data["severity"])
        return f"Incidente en {data['plate']} (gravedad {severity})", data["title"]

    if event_type == "incidente.estado-cambiado":
        previous, current = _change(data, INCIDENT_STATUS_NAMES)
        body = f"{data['title']}: pasó de {previous} a {current}.{_comment(data)}"
        return f"Incidente en {data['plate']}: {current}", body

    if event_type == "incidente.derivado":
        if organization_id == str(data["workshop_org_id"]):
            severity = SEVERITY_NAMES.get(data["severity"], data["severity"])
            return f"Te derivaron un incidente: {data['plate']} (gravedad {severity})", data["title"]
        return f"Incidente en {data['plate']} derivado al taller", data["title"]

    if event_type == "incidente.diagnostico-agregado":
        return f"Nuevo diagnóstico en {data['plate']}", f"{data['title']}: {data['diagnosis']}"

    return None  # p. ej. evidencias: una foto más no amerita otro aviso


def _order(data: dict[str, Any]) -> tuple[str, str]:
    # El final es la parte aleatoria: el comienzo de un UUID v7 es la hora.
    return SERVICE_NAMES.get(data["type"], "servicio"), f"Orden {data['order_id'][-8:]}"


def _change(data: dict[str, Any], names: dict[str, str]) -> tuple[str, str]:
    return (
        names.get(data["from_status"], data["from_status"]),
        names.get(data["to_status"], data["to_status"]),
    )


def _comment(data: dict[str, Any]) -> str:
    return f" Comentario: {data['comment']}" if data.get("comment") else ""
