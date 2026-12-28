"""Clientes HTTP hacia users-service, vehicles-service y services-service.

Las llamadas son internas (red Docker), con timeouts cortos y propagación del
``X-Request-ID`` para poder seguir una petición en los logs de todos los
servicios.
"""

from uuid import UUID

import httpx


class UpstreamError(Exception):
    """Un servicio interno no respondió o devolvió un error."""

    def __init__(self, service: str) -> None:
        super().__init__(service)
        self.service = service


class UpstreamNotFound(UpstreamError):
    """El recurso consultado no existe en el servicio interno."""


class InternalClient:
    """Lectura de un recurso interno por id."""

    service: str
    path: str

    def __init__(self, base_url: str, timeout: float) -> None:
        self._client = httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=timeout)

    async def close(self) -> None:
        await self._client.aclose()

    async def get(self, resource_id: UUID, request_id: str) -> dict:
        try:
            response = await self._client.get(
                f"{self.path}/{resource_id}", headers={"X-Request-ID": request_id}
            )
            if response.status_code == 404:
                raise UpstreamNotFound(self.service)
            if response.status_code != 200:
                raise UpstreamError(self.service)
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError(self.service) from exc


class UsersInternalClient(InternalClient):
    service = "users-service"
    path = "/internal/organization-links"

    async def is_linked(self, requester: UUID, provider: UUID, request_id: str) -> bool:
        """Vínculo activo entre la empresa y un proveedor (lavadero o taller)."""
        try:
            response = await self._client.get(
                f"{self.path}/check",
                params={"requester": str(requester), "provider": str(provider)},
                headers={"X-Request-ID": request_id},
            )
            if response.status_code != 200:
                raise UpstreamError(self.service)
            return bool(response.json()["linked"])
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise UpstreamError(self.service) from exc


class VehiclesInternalClient(InternalClient):
    service = "vehicles-service"
    path = "/internal/vehicles"


class OrdersInternalClient(InternalClient):
    service = "services-service"
    path = "/internal/requests"
