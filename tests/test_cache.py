from libs.cache import VersionedCache


def test_profile_rubric_and_engine_versions_change_cache_key():
    base = VersionedCache.key("verdict", "idea:123", 1, "r1", "m11@v1")
    assert base != VersionedCache.key("verdict", "idea:123", 2, "r1", "m11@v1")
    assert base != VersionedCache.key("verdict", "idea:123", 1, "r2", "m11@v1")
    assert base != VersionedCache.key("verdict", "idea:123", 1, "r1", "m11@v2")
