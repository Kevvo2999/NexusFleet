"""Textos de los avisos según el evento y la organización que lo recibe."""

from typing import Any

SERVICE_NAMES = {"WASH": "lavado", "MAINTENANCE": "mantenimiento"}
STATUS_NAMES = {
    "PENDING": "Pendiente",
    "ACCEPTED": "Aceptada",
    "IN_PROGRESS": "En proceso",
    "COMPLETED": "Completada",
    "REJECTED": "Rechazada",
    "CANCELLED": "Cancelada",
}


def render(event_type: str, data: dict[str, Any], organization_id: str) -> tuple[str, str] | None:
    """Devuelve (título, texto) o None si el evento no genera avisos."""
    service = SERVICE_NAMES.get(data["type"], "servicio")
    order = f"Orden {str(data['order_id'])[:8]}"

    if event_type == "orden.creada":
        if organization_id == str(data["provider_org_id"]):
            return f"Nueva solicitud de {service}", f"{order}: esperando tu respuesta."
        return f"Solicitud de {service} enviada", f"{order}: esperando respuesta del proveedor."

    if event_type == "orden.estado-cambiado":
        previous = STATUS_NAMES.get(data["from_status"], data["from_status"])
        current = STATUS_NAMES.get(data["to_status"], data["to_status"])
        body = f"{order}: pasó de {previous} a {current}."
        if data.get("comment"):
            body += f" Comentario: {data['comment']}"
        return f"Solicitud de {service}: {current}", body

    return None
