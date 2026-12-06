import asyncio

import httpx
from services.gateway.app import _post_orchestrator


def test_gateway_reconnects_after_orchestrator_read_disconnect(monkeypatch):
    attempts = 0
    client_type = httpx.AsyncClient

    async def handler(_request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ReadError("orchestrator restarted mid-request")
        return httpx.Response(200, json={"status": "complete"})

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: client_type(transport=httpx.MockTransport(handler), **kwargs),
    )

    async def exercise():
        return await _post_orchestrator("http://orchestrator/validate", {"run_id": "run_1"})

    result = asyncio.run(exercise())
    assert result == {"status": "complete"}
    assert attempts == 2
