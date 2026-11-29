from libs.cache import VersionedCache
from libs.schemas.models import ProfileUpdate
from services.profile.logic import ProfileService
from services.profile.tables import Base, UserRow
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def test_profile_update_increments_version_and_selects_new_cache_key():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        service = ProfileService(db)
        user_id = "u_test"
        service.users.add(
            UserRow(id=user_id, email="student@example.edu", password_hash="not-used")
        )
        first_input = ProfileUpdate(
            skills=["python"],
            hours_per_week=10,
            weeks_available=12,
            team_size=1,
            compute="laptop",
            goal="course_project",
            interests=["education"],
        )
        second_input = first_input.model_copy(update={"hours_per_week": 15})
        first = service.save_profile(user_id, first_input)
        second = service.save_profile(user_id, second_input)
        key1 = VersionedCache.key("verdict", "idea-1", first.profile_version, "r1", "m11@v1")
        key2 = VersionedCache.key("verdict", "idea-1", second.profile_version, "r1", "m11@v1")
    engine.dispose()
    assert first.profile_version == 1
    assert second.profile_version == 2
    assert key1 != key2
