from libs.schemas.models import EvidenceItem


def require_evidence(items: list[EvidenceItem]) -> list[EvidenceItem]:
    if not items:
        raise ValueError("validation abstains: no evidence was retrieved")
    return items
