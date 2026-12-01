from datetime import UTC, datetime

from libs.schemas.models import RawIdea
from services.kb.ingestion import canonical_url, extract_card, make_chunks


def raw_idea(**updates):
    values = {
        "name": "Example Public App",
        "summary": "A public product that helps students organize research notes.",
        "url": "https://Example.org/ideas/one/?ref=feed#about",
        "source": "hackernews",
        "external_id": "42",
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    values.update(updates)
    return RawIdea(**values)


def test_canonical_url_removes_fragment_and_normalizes_host():
    assert canonical_url("https://Example.org/ideas/one/?ref=feed#about") == (
        "https://example.org/ideas/one?ref=feed"
    )


def test_rule_fallback_emits_a_valid_idea_card():
    card = extract_card(raw_idea())
    assert card.id.startswith("card_")
    assert card.source == "hackernews"
    assert card.problem
    assert card.customer == "Unknown; not stated in source"


def test_chunk_ids_retain_card_identity_and_overlap():
    chunks = make_chunks("card_abc123", "x" * 1500, size=700, overlap=100)
    assert [chunk_id for chunk_id, _ in chunks] == [
        "card_abc123#c0",
        "card_abc123#c1",
        "card_abc123#c2",
    ]
    assert len(chunks[0][1]) == 700
    assert chunks[0][1][-100:] == chunks[1][1][:100]
