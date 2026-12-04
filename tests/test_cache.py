from libs.cache import VersionedCache
from services.gateway import app as gateway

from tests.helpers import profile


def test_profile_rubric_engine_and_weight_versions_change_gateway_verdict_cache_key(monkeypatch):
    student = profile()
    base = gateway.verdict_cache_key("Build a tool", student)
    assert gateway.verdict_cache_key(" Build a tool ", student) == base
    assert (
        gateway.verdict_cache_key("Build a tool", student.model_copy(update={"profile_version": 2}))
        != base
    )
    monkeypatch.setattr(gateway, "RUBRIC_VERSION", "rubrics@v3")
    assert gateway.verdict_cache_key("Build a tool", student) != base
    monkeypatch.setattr(gateway, "RUBRIC_VERSION", "rubrics@v2")
    monkeypatch.setattr(gateway, "PROMPT_VERSION", "scoring@v2")
    assert gateway.verdict_cache_key("Build a tool", student) != base
    monkeypatch.setattr(gateway, "PROMPT_VERSION", "scoring@v1")
    monkeypatch.setattr(gateway, "ENGINE_VERSION", "m11@v3")
    assert gateway.verdict_cache_key("Build a tool", student) != base
    monkeypatch.setattr(gateway, "ENGINE_VERSION", "m11@v2")
    monkeypatch.setattr(gateway, "PROFILE_WEIGHTS_VERSION", "decision-config@v2")
    assert gateway.verdict_cache_key("Build a tool", student) != base


def test_versioned_cache_key_changes_contract_versions():
    base = VersionedCache.key("verdict", "idea:123", 1, "r1", "m11@v1")
    assert base != VersionedCache.key("verdict", "idea:123", 2, "r1", "m11@v1")
    assert base != VersionedCache.key("verdict", "idea:123", 1, "r2", "m11@v1")
    assert base != VersionedCache.key("verdict", "idea:123", 1, "r1", "m11@v2")
