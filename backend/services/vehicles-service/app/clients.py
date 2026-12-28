"""Cliente HTTP interno hacia users-service, dueño de las sucursales."""

import httpx


class UpstreamError(Exception):
    """users-service no respondió o devolvió un error."""


class UsersInternalClient:
    def __init__(self, base_url: str, timeout: float) -> None:
        self._client = httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=timeout)

    async def close(self) -> None:
        await self._client.aclose()

    async def _call(self, method: str, path: str, request_id: str, **options) -> dict | None:
        """Respuesta JSON, o None si el recurso no existe."""
        try:
            response = await self._client.request(
                method, path, headers={"X-Request-ID": request_id}, **options
            )
            if response.status_code == 404:
                return None
            if response.status_code != 200:
                raise UpstreamError(f"HTTP {response.status_code}")
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError(type(exc).__name__) from exc

    async def get_branch(
        self, organization_id: str, branch_id: str, request_id: str
    ) -> dict | None:
        return await self._call(
            "GET",
            f"/internal/branches/{branch_id}",
            request_id,
            params={"organization_id": organization_id},
        )

    async def resolve_branch(
        self, organization_id: str, name: str, request_id: str
    ) -> dict | None:
        """Sucursal con ese nombre; users-service la crea si no existe."""
        return await self._call(
            "POST",
            "/internal/branches/resolve",
            request_id,
            json={"organization_id": organization_id, "name": name},
        )
