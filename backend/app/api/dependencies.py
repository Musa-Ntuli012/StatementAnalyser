from datetime import UTC, datetime
from typing import Annotated, cast

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_token
from app.db.models import Session, User
from app.db.session import get_session

SESSION_COOKIE = "statement_session"
async def current_user(
    db: Annotated[AsyncSession, Depends(get_session)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    result = await db.execute(select(Session, User).join(User).where(Session.token_hash == hash_token(token), Session.expires_at > datetime.now(UTC)))
    row = result.first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    session, user = row
    session.last_seen_at = datetime.now(UTC)
    return cast(User, user)
CurrentUser = Annotated[User, Depends(current_user)]
