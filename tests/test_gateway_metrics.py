from fastapi.testclient import TestClient
from services.gateway import app as gateway


def test_metrics_endpoint_includes_m12_and_m13_samples(monkeypatch):
    class Response:
        def __init__(self, text: str):
            self.text = text

        def raise_for_status(self):
            return None

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, url: str):
            if "critic" in url:
                return Response("critic_blocked_injections_total 2\n")
            return Response("idea_cost_per_verdict_usd 0.12\n")

    async def no_cache(_key):
        return "0"

    monkeypatch.setattr(gateway, "redis", type("Cache", (), {"get": no_cache})())
    monkeypatch.setattr(gateway.httpx, "AsyncClient", lambda **_kwargs: Client())
    response = TestClient(gateway.app).get("/metrics")
    assert response.status_code == 200
    assert "critic_blocked_injections_total 2" in response.text
    assert "idea_cost_per_verdict_usd 0.12" in response.text
