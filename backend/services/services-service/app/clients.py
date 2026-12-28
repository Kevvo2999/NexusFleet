"""Clientes HTTP hacia users-service y vehicles-service.

Las llamadas son internas (red Docker), con timeouts cortos y propagación del
``X-Request-ID`` para poder seguir una petición en los logs de todos los
servicios.
"""

from collections.abc import Iterable
from uuid import UUID

import httpx


class UpstreamError(Exception):
    """Un servicio interno no respondió o devolvió un error."""

    def __init__(self, service: str) -> None:
        super().__init__(service)
        self.service = service


class UpstreamNotFound(UpstreamError):
    """El recurso consultado no existe en el servicio interno."""


class UsersInternalClient:
    def __init__(self, base_url: str, timeout: float) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def check_link(
        self,
        requester_org_id: UUID,
        provider_org_id: UUID,
        request_id: str,
    ) -> bool:
        try:
            response = await self._client.get(
                "/internal/organization-links/check",
                params={
                    "requester": str(requester_org_id),
                    "provider": str(provider_org_id),
                },
                headers={"X-Request-ID": request_id},
            )
        except httpx.HTTPError as exc:
            raise UpstreamError("users-service") from exc

        if response.status_code != 200:
            raise UpstreamError("users-service")

        try:
            return bool(response.json().get("linked"))
        except ValueError as exc:
            raise UpstreamError("users-service") from exc


    async def get_names(
        self, organization_ids: Iterable[UUID], user_ids: Iterable[UUID], request_id: str
    ) -> dict[str, dict[str, str]]:
        """Nombres por id: ``{"organizations": {...}, "users": {...}}``."""
        try:
            response = await self._client.post(
                "/internal/names",
                json={
                    "organization_ids": [str(value) for value in organization_ids],
                    "user_ids": [str(value) for value in user_ids],
                },
                headers={"X-Request-ID": request_id},
            )
            if response.status_code != 200:
                raise UpstreamError("users-service")
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError("users-service") from exc


class VehiclesInternalClient:
    def __init__(self, base_url: str, timeout: float) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_vehicle(self, vehicle_id: UUID, request_id: str) -> dict:
        try:
            response = await self._client.get(
                f"/internal/vehicles/{vehicle_id}",
                headers={"X-Request-ID": request_id},
            )
        except httpx.HTTPError as exc:
            raise UpstreamError("vehicles-service") from exc

        if response.status_code == 404:
            raise UpstreamNotFound("vehicles-service")
        if response.status_code != 200:
            raise UpstreamError("vehicles-service")

        try:
            return response.json()
        except ValueError as exc:
            raise UpstreamError("vehicles-service") from exc

    async def update_status(
        self,
        vehicle_id: UUID,
        new_status: str,
        changed_by: UUID,
        request_id: str,
    ) -> dict:
        try:
            response = await self._client.patch(
                f"/internal/vehicles/{vehicle_id}/status",
                json={
                    "status": new_status,
                    "changed_by": str(changed_by),
                },
                headers={"X-Request-ID": request_id},
            )
        except httpx.HTTPError as exc:
            raise UpstreamError("vehicles-service") from exc

        if response.status_code == 404:
            raise UpstreamNotFound("vehicles-service")
        if response.status_code != 200:
            raise UpstreamError("vehicles-service")

        try:
            return response.json()
        except ValueError as exc:
            raise UpstreamError("vehicles-service") from exc
