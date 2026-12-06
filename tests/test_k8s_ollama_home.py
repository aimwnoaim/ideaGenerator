from pathlib import Path


def test_ollama_statefulsets_use_writable_home_for_non_root_user() -> None:
    manifest = (Path(__file__).parents[1] / "k8s" / "base" / "stateful.yaml").read_text(
        encoding="utf-8"
    )
    assert manifest.count("{name: HOME, value: /models}") == 2
    assert manifest.count("{name: OLLAMA_MODELS, value: /models}") == 2


def test_model_import_job_uses_writable_home_for_non_root_user() -> None:
    manifest = (Path(__file__).parents[1] / "k8s" / "jobs" / "model-import.yaml").read_text(
        encoding="utf-8"
    )
    assert "{name: HOME, value: /models}" in manifest
