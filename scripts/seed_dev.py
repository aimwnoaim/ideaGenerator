"""Idempotently seed public, synthetic examples for local development."""

import os

from sqlalchemy import create_engine, text

engine = create_engine(
    os.getenv("DATABASE_URL", "postgresql+psycopg://idea:idea@postgres:5432/idea_generator")
)
cards = [
    (
        "card_hn_01",
        "Example study planner",
        "Students repeat course-planning work",
        "Students",
        "fixture_hackernews",
        "https://example.com/phase1/hackernews/1",
    ),
    (
        "card_gh_02",
        "Example open project",
        "A public issue describes an export gap",
        "Developers",
        "fixture_github",
        "https://example.com/phase1/github/2",
    ),
    (
        "card_ph_03",
        "Example launched product",
        "A product addresses the study workflow",
        "Students",
        "fixture_producthunt",
        "https://example.com/phase1/producthunt/3",
    ),
]
with engine.begin() as connection:
    connection.execute(
        text("""INSERT INTO niches(name,size,trend_slope) VALUES
        ('student productivity',3,0) ON CONFLICT(name) DO NOTHING""")
    )
    for card_id, name, problem, customer, platform, url in cards:
        connection.execute(
            text("""INSERT INTO cards(id,name,one_liner,problem,customer,niche_id)
            VALUES (:id,:name,:line,:problem,:customer,
              (SELECT id FROM niches WHERE name='student productivity'))
            ON CONFLICT(id) DO UPDATE SET problem=EXCLUDED.problem"""),
            {
                "id": card_id,
                "name": name,
                "line": problem,
                "problem": problem,
                "customer": customer,
            },
        )
        connection.execute(
            text("""INSERT INTO card_sources(card_id,platform,url,fetched_at)
            VALUES (:id,:platform,:url,now()) ON CONFLICT(card_id,url) DO NOTHING"""),
            {"id": card_id, "platform": platform, "url": url},
        )
        connection.execute(
            text("""INSERT INTO chunks(chunk_id,card_id,content,published_at)
            VALUES (:chunk,:id,:content,CURRENT_DATE) ON CONFLICT(chunk_id) DO UPDATE SET content=EXCLUDED.content"""),
            {"chunk": f"{card_id}#c0", "id": card_id, "content": problem},
        )
print(f"Seeded {len(cards)} public example knowledge cards.")
