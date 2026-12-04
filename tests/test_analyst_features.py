from datetime import date

from services.analyst.app import (
    _distance,
    _label,
    _slope,
    _trend,
    computed_features,
    niche_identity,
)


def test_niche_ids_are_stable_for_same_member_set():
    assert niche_identity(["card_b", "card_a"]) == niche_identity(["card_a", "card_b"])


def test_embedding_distance_and_trend_slope_are_deterministic():
    assert _distance([1.0, 0.0], [1.0, 0.0]) == 0
    assert _slope([(date(2026, 1, 1), 1), (date(2026, 2, 1), 3)]) > 0
    assert _trend(1, 0.2) == "rising"
    assert _trend(150, 0.0) == "saturated"


def test_name_and_features_are_rule_deterministic():
    records = [
        {"name": "AI DevOps", "one_liner": "Deployment automation for DevOps teams"},
        {"name": "DevOps Platform", "one_liner": "Automation for deployment"},
    ]
    assert _label(records) == _label(records)
    rows = [
        {
            "url": "https://a.example",
            "platform": "github",
            "trend_slope": 0.2,
            "chunk_id": "a#c0",
            "content": "Slow deploy is painful",
        },
        {
            "url": "https://b.example",
            "platform": "hackernews",
            "trend_slope": 0.4,
            "chunk_id": "b#c0",
            "content": "A normal service",
        },
    ]
    assert computed_features(rows, competitor_count=3) == {
        "n_sources": 2,
        "n_platforms": 2,
        "trend_growth": 0.30000000000000004,
        "complaint_count": 1,
        "competitor_count": 3,
        "evidence_ids": ["a#c0", "b#c0"],
    }
