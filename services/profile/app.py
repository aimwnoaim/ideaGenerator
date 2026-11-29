from fastapi import Depends, FastAPI, HTTPException
from libs.schemas.models import (
    AuthResponse,
    HealthResponse,
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    StudentProfile,
)
from sqlalchemy.orm import Session

from .db import get_session
from .logic import ProfileService

app = FastAPI(title="M2 Profile, Session and Cache", version="0.1.0")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", module="M2")


@app.get("/ready", response_model=HealthResponse)
def ready(db: Session = Depends(get_session)) -> HealthResponse:
    try:
        ProfileService(db).ready()
    except Exception as exc:
        raise HTTPException(503, "database unavailable") from exc
    return HealthResponse(status="ready", module="M2")


@app.post("/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_session)):
    try:
        return AuthResponse(
            access_token=ProfileService(db).register(payload.email, payload.password)
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_session)):
    token = ProfileService(db).login(payload.email, payload.password)
    if not token:
        raise HTTPException(401, "invalid credentials")
    return AuthResponse(access_token=token)


@app.get("/users/{user_id}/profile", response_model=StudentProfile)
def get_profile(user_id: str, db: Session = Depends(get_session)):
    profile = ProfileService(db).profile(user_id)
    if profile is None:
        raise HTTPException(404, "profile not found")
    return profile


@app.put("/users/{user_id}/profile", response_model=StudentProfile)
def put_profile(user_id: str, payload: ProfileUpdate, db: Session = Depends(get_session)):
    if not ProfileService(db).user_exists(user_id):
        raise HTTPException(404, "user not found")
    return ProfileService(db).save_profile(user_id, payload)
