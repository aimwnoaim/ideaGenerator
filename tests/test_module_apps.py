import pytest
from fastapi.routing import APIRoute
from services.agentops.app import app as agentops
from services.analyst.app import app as analyst
from services.critic.app import app as critic
from services.gateway.app import app as gateway
from services.ideation.app import app as ideation
from services.kb.app import app as kb
from services.orchestrator.app import app as orchestrator
from services.profile.app import app as profile
from services.scorer.app import app as scorer
from services.scouts.app import app as scouts
from services.tools.app import app as tools
from services.validators.app import app as validators
from services.verdict.app import app as verdict

APPS = {
    "gateway": gateway,
    "profile": profile,
    "orchestrator": orchestrator,
    "scouts": scouts,
    "tools": tools,
    "kb": kb,
    "analyst": analyst,
    "ideation": ideation,
    "validators": validators,
    "scorer": scorer,
    "verdict": verdict,
    "critic": critic,
    "agentops": agentops,
}


@pytest.mark.parametrize("module", list(APPS), ids=list(APPS))
def test_each_service_exposes_health_readiness_and_openapi(module):
    app = APPS[module]
    paths = app.openapi()["paths"]
    health_route = next(
        route for route in app.routes if isinstance(route, APIRoute) and route.path == "/health"
    )
    health = health_route.endpoint()
    assert health.status == "ok", module
    assert "/ready" in paths
