import json
import logging

import pytest

from app.core.logging import JsonFormatter


@pytest.mark.parametrize("url", ["/ws/v1/estados?token=abc.def-1_2", "/ws/v1/estados?since=5&token=abc.def-1_2&x=1"])
def test_websocket_token_is_not_logged(url):
    # Mismo formato con el que uvicorn registra una conexión WebSocket.
    record = logging.LogRecord(
        "uvicorn.error", logging.INFO, "", 0, '%s - "WebSocket %s" [accepted]', ("127.0.0.1:1", url), None
    )
    message = json.loads(JsonFormatter().format(record))["message"]
    assert "abc.def" not in message
    assert message == f'127.0.0.1:1 - "WebSocket {url.replace("abc.def-1_2", "***")}" [accepted]'
