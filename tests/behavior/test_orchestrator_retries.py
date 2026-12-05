import asyncio
import sys

import httpx
import pytest
from services.orchestrator import app as orchestrator


@pytest.mark.skipif(sys.platform == "win32", reason="asyncio HTTPX MockTransport stalls on Windows")
def test_service_read_error_retries_once(monkeypatch):
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadError("recorded mid-response disconnect")
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setitem(orchestrator.SERVICES, "M10", "https://scorer.example")

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await orchestrator._post(client, "M10", "/score", {"idea": "x"})

    result = asyncio.run(exercise())
    assert result == {"ok": True}
    assert calls == 2
