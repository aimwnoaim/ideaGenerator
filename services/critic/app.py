from libs.schemas.models import ClaimCheckRequest, ClaimCheckResponse, ClaimCheckResult
from services.module_api import create_module


def check(payload: ClaimCheckRequest) -> ClaimCheckResponse:
    available = set(payload.available_evidence_ids)
    return ClaimCheckResponse(
        results=[
            ClaimCheckResult(
                claim=item.claim,
                supported=bool(item.evidence_ids) and set(item.evidence_ids).issubset(available),
                evidence_ids=item.evidence_ids,
                reason="Evidence ids are present in this run."
                if set(item.evidence_ids).issubset(available)
                else "Claim cites an evidence id absent from this run.",
            )
            for item in payload.claims
        ]
    )


app = create_module("M12", "M12 Critic and Guardrails", {"/check": check})
