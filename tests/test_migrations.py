from pathlib import Path


def test_phase1_migration_covers_application_and_knowledge_base_tables():
    migration = (
        Path(__file__).resolve().parents[1]
        / "services/profile/migrations/versions/0001_phase1_schema.py"
    ).read_text()
    required = {
        "users",
        "profiles",
        "ideas",
        "idea_versions",
        "verdicts",
        "dimension_scores",
        "approvals",
        "traces_index",
        "conversations",
        "cards",
        "card_sources",
        "niches",
        "niche_stats",
        "ingestion_runs",
        "chunks",
    }
    assert all(f"CREATE TABLE {name} " in migration for name in required)
    assert "CREATE EXTENSION IF NOT EXISTS vector" in migration
    assert "to_tsvector" in migration


def test_kb_migration_adds_stale_detection_and_drop_reasons():
    migration = (
        Path(__file__).resolve().parents[1]
        / "services/profile/migrations/versions/0002_kb_ingestion.py"
    ).read_text()
    assert "ALTER TABLE cards ADD COLUMN IF NOT EXISTS stale" in migration
    assert "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS reasons" in migration
    assert "card_sources_url_idx" in migration
