from libs.schemas.models import ScoutRequest, ScoutResponse
from services.module_api import create_module


def scout(payload: ScoutRequest) -> ScoutResponse:
    return ScoutResponse(
        status="stub", sources=["hackernews", "github", "producthunt"], scheduled=True
    )


app = create_module("M4", "M4 Scout Agents", {"/scout": scout})
