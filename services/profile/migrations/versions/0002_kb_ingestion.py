"""Add idempotent ingestion metadata and stale-card tracking."""

from alembic import op

revision = "0002_kb_ingestion"
down_revision = "0001_phase1_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS reasons JSONB NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute("ALTER TABLE cards ADD COLUMN IF NOT EXISTS stale BOOLEAN NOT NULL DEFAULT false")
    op.execute("ALTER TABLE niches ADD COLUMN IF NOT EXISTS external_id VARCHAR(64)")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS niches_external_id_idx ON niches (external_id) WHERE external_id IS NOT NULL"
    )
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS card_sources_url_idx ON card_sources (url)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS cards_name_idx ON cards USING gin (to_tsvector('english', name))"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS cards_name_idx")
    op.execute("DROP INDEX IF EXISTS card_sources_url_idx")
    op.execute("DROP INDEX IF EXISTS niches_external_id_idx")
    op.execute("ALTER TABLE niches DROP COLUMN IF EXISTS external_id")
    op.execute("ALTER TABLE cards DROP COLUMN IF EXISTS stale")
    op.execute("ALTER TABLE ingestion_runs DROP COLUMN IF EXISTS reasons")
