"""Página de demostración del tiempo real (solo fuera de producción).

Se sirve desde el propio gateway para compartir origen con la API y el
WebSocket, sin necesidad de configurar CORS.
"""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["demo"], include_in_schema=False)
PAGE = Path(__file__).resolve().parent.parent / "static" / "monitor.html"


@router.get("/demo/monitor", response_class=HTMLResponse)
async def monitor() -> HTMLResponse:
    return HTMLResponse(PAGE.read_text(encoding="utf-8"))
