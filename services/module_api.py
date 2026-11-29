"""Shared health contract and endpoint factory for thin module skeletons."""

from collections.abc import Callable

from fastapi import FastAPI, HTTPException
from libs.schemas.models import HealthResponse


def create_module(
    module: str,
    title: str,
    routes: dict[str, Callable],
    ready_check: Callable[[], None] | None = None,
) -> FastAPI:
    app = FastAPI(title=title, version="0.1.0")

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", module=module)

    @app.get("/ready", response_model=HealthResponse)
    def ready() -> HealthResponse:
        if ready_check is not None:
            try:
                ready_check()
            except Exception as exc:
                raise HTTPException(503, "module dependency is unavailable") from exc
        return HealthResponse(status="ready", module=module)

    for path, handler in routes.items():
        app.add_api_route(path, handler, methods=["POST"])
    return app
