"""Utilidades compartidas por las pruebas."""

from app.clients import UpstreamError

ORG_A = "org-aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
ORG_B = "org-bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
USER_A = "usr-11111111-1111-1111-1111-111111111111"
USER_B = "usr-22222222-2222-2222-2222-222222222222"

BRANCH_CENTRO = "suc-0192f3a0-5b6c-7d7e-8f90-1a2b3c4d5e01"
BRANCH_NORTE = "suc-0192f3a0-5b6c-7d7e-8f90-1a2b3c4d5e02"
BRANCH_CLOSED = "suc-0192f3a0-5b6c-7d7e-8f90-1a2b3c4d5e03"
BRANCH_B = "suc-0192f3a0-5b6c-7d7e-8f90-1a2b3c4d5e04"


class FakeUsers:
    """Doble de users-service con las sucursales de cada empresa."""

    def __init__(self) -> None:
        self.down = False
        self.branches = {
            BRANCH_CENTRO: (ORG_A, "Centro", True),
            BRANCH_NORTE: (ORG_A, "Norte", True),
            BRANCH_CLOSED: (ORG_A, "Cerrada", False),
            BRANCH_B: (ORG_B, "Centro", True),
        }

    def _check(self) -> None:
        if self.down:
            raise UpstreamError("ConnectError")

    async def get_branch(self, organization_id, branch_id, request_id):
        self._check()
        org, _, active = self.branches.get(branch_id, (None, None, None))
        return {"id": branch_id, "is_active": active} if org == organization_id else None

    async def resolve_branch(self, organization_id, name, request_id):
        self._check()
        for branch_id, (org, branch_name, _) in self.branches.items():
            if org == organization_id and branch_name.casefold() == name.casefold():
                return {"id": branch_id}
        return None


def identity_headers(
    *,
    organization_id: str = ORG_A,
    user_id: str = USER_A,
    role: str = "ADMIN",
) -> dict[str, str]:
    return {
        "X-User-Id": user_id,
        "X-Org-Id": organization_id,
        "X-User-Role": role,
    }


def vehicle_payload(**overrides) -> dict:
    payload = {
        "plate": "ABC-123",
        "brand": "Toyota",
        "model": "Corolla",
        "year": 2022,
        "branch_id": BRANCH_CENTRO,
    }
    payload.update(overrides)
    return payload
