from fastapi import HTTPException
from libs.schemas.models import Verdict, VerdictRequest, WhatIfVerdictRequest

from services.module_api import create_module

from .engine import apply_whatif, evaluate


def verdict(payload: VerdictRequest) -> Verdict:
    return evaluate(payload)


def whatif(payload: WhatIfVerdictRequest) -> Verdict:
    """Apply one structured user change and return the next immutable verdict version."""
    try:
        return apply_whatif(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


app = create_module(
    "M11", "M11 Deterministic Verdict Engine", {"/verdict": verdict, "/whatif": whatif}
)
