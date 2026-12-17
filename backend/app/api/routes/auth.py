from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import SESSION_COOKIE, CurrentUser
from app.api.schemas import LoginRequest, SetupRequest, SetupStatus, UserResponse
from app.core.config import get_settings
from app.core.security import (
    hash_password,
    hash_token,
    new_session_token,
    session_expiry,
    verify_password,
)
from app.db.models import Category, Session, User
from app.db.session import get_session
from app.services.login_protection import identifier_hash, is_rate_limited, record_attempt

router = APIRouter(prefix="/auth", tags=["authentication"])
settings = get_settings()

def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.refresh_token_days * 86400, httponly=True, secure=settings.environment == "production", samesite="strict", path="/")
async def issue_session(db: AsyncSession, user: User, response: Response) -> None:
    token = new_session_token(); now = datetime.now(UTC)
    db.add(Session(user_id=user.id, token_hash=hash_token(token), expires_at=session_expiry(settings.refresh_token_days), last_seen_at=now))
    await db.commit(); set_session_cookie(response, token)
@router.get("/setup-status", response_model=SetupStatus)
async def setup_status(db: AsyncSession = Depends(get_session)) -> SetupStatus:
    count = await db.scalar(select(func.count()).select_from(User))
    return SetupStatus(setup_required=count == 0)
@router.post("/setup", response_model=UserResponse, status_code=201)
async def setup(payload: SetupRequest, response: Response, db: AsyncSession = Depends(get_session)) -> User:
    count = await db.scalar(select(func.count()).select_from(User))
    if count:
        raise HTTPException(status_code=409, detail="Setup has already been completed")
    user = User(email=str(payload.email).lower(), display_name=payload.display_name.strip(), password_hash=hash_password(payload.password), settings={"demo_mode": payload.demo_mode, "privacy_mode": False})
    db.add(user); await db.flush()
    defaults = [("Groceries","groceries","#7FB28A"),("Transport","transport","#8BA7B8"),("Housing","housing","#B89B72"),("Dining","dining","#C88D72"),("Shopping","shopping","#A993B8"),("Bank fees","bank-fees","#D9B35C"),("Income","income","#79A89B"),("Transfers","transfers","#8D9299"),("Other","other","#A39F95")]
    db.add_all([Category(user_id=user.id,name=name,slug=slug,colour=colour,is_system=True) for name,slug,colour in defaults])
    await issue_session(db, user, response); return user
@router.post("/login", response_model=UserResponse)
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_session)) -> User:
    email = str(payload.email).lower()
    identifier = identifier_hash(email, settings.secret_key.get_secret_value())
    if await is_rate_limited(db, identifier):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many attempts. Try again in 15 minutes")
    user = await db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(user.password_hash, payload.password):
        await record_attempt(db, identifier, succeeded=False)
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect")
    await record_attempt(db, identifier, succeeded=True)
    user.last_login_at = datetime.now(UTC); await issue_session(db, user, response); return user
@router.post("/logout", status_code=204)
async def logout(response: Response, request: Request, db: AsyncSession = Depends(get_session)) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        session = await db.scalar(select(Session).where(Session.token_hash == hash_token(token)))
        if session: await db.delete(session); await db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUser) -> User: return user
