from services.kb.app import reciprocal_rank_fusion


def test_rrf_fuses_vector_and_keyword_ranks():
    vector = [{"chunk_id": "a#c0"}, {"chunk_id": "b#c0"}, {"chunk_id": "c#c0"}]
    keyword = [{"chunk_id": "c#c0"}, {"chunk_id": "a#c0"}, {"chunk_id": "d#c0"}]
    result = reciprocal_rank_fusion(vector, keyword, limit=4)
    assert [row["chunk_id"] for _, row in result] == ["a#c0", "c#c0", "b#c0", "d#c0"]
    assert result[0][0] > result[2][0]


def test_rrf_respects_limit_and_is_deterministic():
    rows = [{"chunk_id": f"card_{index}#c0"} for index in range(10)]
    assert reciprocal_rank_fusion(rows, rows, limit=3) == reciprocal_rank_fusion(
        rows, rows, limit=3
    )
    assert len(reciprocal_rank_fusion(rows, rows, limit=3)) == 3
