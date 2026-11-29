"""Create application and knowledge-base tables."""

from alembic import op

revision = "0001_phase1_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    statements = """
      CREATE EXTENSION IF NOT EXISTS vector;
      CREATE TABLE users (id VARCHAR(64) PRIMARY KEY, email VARCHAR(320) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
      CREATE TABLE profiles (user_id VARCHAR(64) PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        skills JSONB NOT NULL DEFAULT '[]', hours_per_week INTEGER NOT NULL,
        weeks_available INTEGER NOT NULL, team_size INTEGER NOT NULL, compute VARCHAR(32) NOT NULL,
        goal VARCHAR(32) NOT NULL, interests JSONB NOT NULL DEFAULT '[]',
        profile_version INTEGER NOT NULL DEFAULT 1);
      CREATE TABLE ideas (id VARCHAR(64) PRIMARY KEY, user_id VARCHAR(64) NOT NULL REFERENCES users(id),
        title TEXT NOT NULL, source VARCHAR(32) NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
      CREATE TABLE idea_versions (id BIGSERIAL PRIMARY KEY, idea_id VARCHAR(64) NOT NULL REFERENCES ideas(id),
        version INTEGER NOT NULL, text TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        UNIQUE(idea_id, version));
      CREATE TABLE verdicts (id BIGSERIAL PRIMARY KEY, version_id BIGINT NOT NULL REFERENCES idea_versions(id),
        verdict VARCHAR(32) NOT NULL, score DOUBLE PRECISION NOT NULL, confidence DOUBLE PRECISION NOT NULL,
        payload JSONB NOT NULL DEFAULT '{}');
      CREATE TABLE dimension_scores (id BIGSERIAL PRIMARY KEY, verdict_id BIGINT NOT NULL REFERENCES verdicts(id),
        dimension VARCHAR(32) NOT NULL, score DOUBLE PRECISION NOT NULL, confidence DOUBLE PRECISION NOT NULL,
        evidence JSONB NOT NULL DEFAULT '[]');
      CREATE TABLE approvals (id BIGSERIAL PRIMARY KEY, run_id VARCHAR(64) NOT NULL, action VARCHAR(32) NOT NULL,
        decision VARCHAR(32) NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
      CREATE TABLE traces_index (id BIGSERIAL PRIMARY KEY, run_id VARCHAR(64) NOT NULL UNIQUE,
        cost DOUBLE PRECISION NOT NULL DEFAULT 0, latency BIGINT NOT NULL DEFAULT 0,
        status VARCHAR(32) NOT NULL DEFAULT 'running');
      CREATE TABLE conversations (id BIGSERIAL PRIMARY KEY, idea_id VARCHAR(64) NOT NULL REFERENCES ideas(id),
        turns JSONB NOT NULL DEFAULT '[]');
      CREATE TABLE niches (id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE, size INTEGER NOT NULL DEFAULT 0,
        trend_slope DOUBLE PRECISION NOT NULL DEFAULT 0);
      CREATE TABLE cards (id VARCHAR(64) PRIMARY KEY, name TEXT NOT NULL, one_liner TEXT NOT NULL,
        problem TEXT NOT NULL, customer TEXT NOT NULL, niche_id BIGINT REFERENCES niches(id),
        metadata JSONB NOT NULL DEFAULT '{}');
      CREATE TABLE card_sources (id BIGSERIAL PRIMARY KEY, card_id VARCHAR(64) NOT NULL REFERENCES cards(id),
        platform VARCHAR(64) NOT NULL, url TEXT NOT NULL, fetched_at TIMESTAMPTZ NOT NULL,
        UNIQUE(card_id, url));
      CREATE TABLE niche_stats (id BIGSERIAL PRIMARY KEY, niche_id BIGINT NOT NULL REFERENCES niches(id),
        month DATE NOT NULL, launches INTEGER NOT NULL DEFAULT 0, mentions INTEGER NOT NULL DEFAULT 0,
        UNIQUE(niche_id, month));
      CREATE TABLE ingestion_runs (run_id VARCHAR(64) PRIMARY KEY, source VARCHAR(64) NOT NULL,
        added INTEGER NOT NULL DEFAULT 0, dropped INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now());
      CREATE TABLE chunks (chunk_id VARCHAR(128) PRIMARY KEY, card_id VARCHAR(64) NOT NULL REFERENCES cards(id),
        content TEXT NOT NULL, published_at DATE, embedding vector(768));
      CREATE INDEX chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
      CREATE INDEX chunks_fts_idx ON chunks USING gin (to_tsvector('english', content));
    """
    for statement in statements.split(";"):
        if statement.strip():
            op.get_bind().exec_driver_sql(statement)


def downgrade():
    op.execute("""DROP TABLE IF EXISTS chunks, ingestion_runs, niche_stats, niches, card_sources, cards,
      conversations, traces_index, approvals, dimension_scores, verdicts, idea_versions, ideas,
      profiles, users CASCADE""")
