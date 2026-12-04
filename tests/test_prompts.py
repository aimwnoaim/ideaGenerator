from services.scorer.app import _prompt_system


def test_scoring_prompt_registry_is_versioned_and_complete():
    system, user_template, version = _prompt_system()
    assert version == "scoring@v1"
    assert "untrusted data" in system
    assert "{dimension}" in user_template
