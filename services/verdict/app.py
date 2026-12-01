from libs.schemas.models import Verdict, VerdictRequest, WhatIfVerdictRequest

from services.module_api import create_module

from .engine import evaluate


def verdict(payload: VerdictRequest) -> Verdict:
    return evaluate(payload)


def whatif(payload: WhatIfVerdictRequest) -> Verdict:
    """M11 decides from candidate scores already recomputed by upstream scorer services."""
    return evaluate(payload.candidate)


app = create_module(
    "M11", "M11 Deterministic Verdict Engine", {"/verdict": verdict, "/whatif": whatif}
)
