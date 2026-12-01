"""M13 repository is the only trace-index SQL access layer."""

from sqlalchemy import create_engine, text


class TraceIndexRepository:
    def __init__(self, database_url: str) -> None:
        self.engine = create_engine(database_url, pool_pre_ping=True)

    def ping(self) -> None:
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    def index(self, run_id: str, cost: float, latency: int, status: str) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text("""
                INSERT INTO traces_index(run_id, cost, latency, status)
                VALUES (:run_id, :cost, :latency, :status)
                ON CONFLICT (run_id) DO UPDATE SET cost=traces_index.cost + EXCLUDED.cost,
                  latency=traces_index.latency + EXCLUDED.latency, status=EXCLUDED.status
            """),
                {"run_id": run_id, "cost": cost, "latency": latency, "status": status},
            )

    def records(self, run_id: str) -> list[dict]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text("""
                SELECT run_id, cost, latency, status FROM traces_index WHERE run_id=:run_id
            """),
                {"run_id": run_id},
            ).mappings()
            return [dict(row) for row in rows]
