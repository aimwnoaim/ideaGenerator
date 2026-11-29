import os
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from libs.schemas.models import Compute, Goal, ProfileUpdate, StudentProfile
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .repositories import ProfileRepository, UserRepository
from .tables import ProfileRow, UserRow

password_hash = PasswordHash.recommended()
JWT_SECRET = os.getenv("JWT_SECRET", "unsafe-local-development-secret-change-this")


class ProfileService:
    def __init__(self, db: Session) -> None:
        self.users = UserRepository(db)
        self.profiles = ProfileRepository(db)

    def ready(self) -> None:
        self.users.ping()

    def user_exists(self, user_id: str) -> bool:
        return self.users.by_id(user_id) is not None

    def register(self, email: str, password: str) -> str:
        normalized = email.lower().strip()
        if self.users.by_email(normalized):
            raise ValueError("email already registered")
        user = UserRow(
            id=f"u_{uuid.uuid4().hex[:16]}",
            email=normalized,
            password_hash=password_hash.hash(password),
        )
        self.users.add(user)
        return self.token(user.id)

    def login(self, email: str, password: str) -> str | None:
        user = self.users.by_email(email.lower().strip())
        if not user or not password_hash.verify(password, user.password_hash):
            return None
        return self.token(user.id)

    @staticmethod
    def token(user_id: str) -> str:
        return jwt.encode(
            {"sub": user_id, "exp": datetime.now(UTC) + timedelta(hours=8)},
            JWT_SECRET,
            algorithm="HS256",
        )

    def profile(self, user_id: str) -> StudentProfile | None:
        row = self.profiles.by_user(user_id)
        if not row:
            return None
        return StudentProfile(
            user_id=user_id,
            skills=row.skills,
            hours_per_week=row.hours_per_week,
            weeks_available=row.weeks_available,
            team_size=row.team_size,
            compute=Compute(row.compute),
            goal=Goal(row.goal),
            interests=row.interests,
            profile_version=row.profile_version,
        )

    def save_profile(self, user_id: str, data: ProfileUpdate) -> StudentProfile:
        row = self.profiles.by_user(user_id)
        next_version = 1 if row is None else row.profile_version + 1
        if row is None:
            row = ProfileRow(
                user_id=user_id,
                skills=data.skills,
                hours_per_week=data.hours_per_week,
                weeks_available=data.weeks_available,
                team_size=data.team_size,
                compute=str(data.compute),
                goal=str(data.goal),
                interests=data.interests,
                profile_version=next_version,
            )
        else:
            row.skills = data.skills
            row.hours_per_week = data.hours_per_week
            row.weeks_available = data.weeks_available
            row.team_size = data.team_size
            row.compute = str(data.compute)
            row.goal = str(data.goal)
            row.interests = data.interests
            row.profile_version = next_version
        self.profiles.save(row)
        return StudentProfile(user_id=user_id, **data.model_dump(), profile_version=next_version)
