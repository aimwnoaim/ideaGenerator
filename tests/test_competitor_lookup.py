from libs.schemas.models import CompetitorLookupRequest, SearchResponse
from services.kb import app as kb

from tests.helpers import evidence


def test_competitor_lookup_returns_named_unique_candidates_with_evidence(monkeypatch):
    items = evidence()
    monkeypatch.setattr(kb, "search", lambda request: SearchResponse(evidence=items))
    calls = []

    def card(request):
        calls.append(request.card_id)
        return type(
            "Card",
            (),
            {"id": request.card_id, "name": f"Product {request.card_id}", "customer": "students"},
        )()

    monkeypatch.setattr(kb, "card_by_id", card)
    result = kb.competitors(CompetitorLookupRequest(idea="student meal planner", limit=5))
    assert len(result.candidates) == len(items)
    assert result.candidates[0].name.startswith("Product ")
    assert result.candidates[0].evidence.evidence_id == items[0].evidence_id
