"""Export public KB card metadata to repeatable JSONL without model weights."""

import argparse
import json
import os
from pathlib import Path

from sqlalchemy import create_engine, text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/snapshots/cards.jsonl")
    args = parser.parse_args()
    engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT c.name,c.one_liner,s.url,s.platform,s.fetched_at,c.metadata->>'published_at' published_at "
                        "FROM cards c JOIN LATERAL (SELECT url,platform,fetched_at FROM card_sources "
                        "WHERE card_id=c.id ORDER BY fetched_at DESC LIMIT 1) s ON true ORDER BY c.id"
                    )
                )
                .mappings()
                .all()
            )
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                record = {
                    "name": row["name"],
                    "summary": row["one_liner"],
                    "url": row["url"],
                    "source": row["platform"],
                    "published_at": row["published_at"],
                }
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"Exported {len(rows)} public card records to {output}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
