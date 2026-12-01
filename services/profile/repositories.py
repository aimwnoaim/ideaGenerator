"""The only M2 layer that issues SQL queries."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .tables import ProfileRow, UserRow


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def by_email(self, email: str) -> UserRow | None:
        return self.session.scalar(select(UserRow).where(UserRow.email == email.lower()))

    def by_id(self, user_id: str) -> UserRow | None:
        return self.session.get(UserRow, user_id)

    def add(self, user: UserRow) -> None:
        self.session.add(user)
        self.session.commit()

    def ping(self) -> None:
        self.session.execute(text("SELECT 1"))


class ProfileRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def by_user(self, user_id: str) -> ProfileRow | None:
        return self.session.get(ProfileRow, user_id)

    def save(self, profile: ProfileRow) -> None:
        self.session.add(profile)
        self.session.commit()
        self.session.refresh(profile)
