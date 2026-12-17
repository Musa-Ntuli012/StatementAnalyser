"""Privacy-preserving, database-backed login throttling."""
import hmac
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LoginAttempt


def identifier_hash(email:str,secret:str)->str:
    return hmac.digest(secret.encode(),email.strip().casefold().encode(),"sha256").hex()

async def is_rate_limited(db:AsyncSession,identifier:str,*,limit:int=5,window_minutes:int=15)->bool:
    cutoff=datetime.now(UTC)-timedelta(minutes=window_minutes)
    failures=await db.scalar(select(func.count()).select_from(LoginAttempt).where(LoginAttempt.identifier_hash==identifier,LoginAttempt.succeeded.is_(False),LoginAttempt.created_at>=cutoff))
    return int(failures or 0)>=limit

async def record_attempt(db:AsyncSession,identifier:str,*,succeeded:bool)->None:
    db.add(LoginAttempt(identifier_hash=identifier,succeeded=succeeded))

async def clear_old_attempts(db:AsyncSession,*,days:int=1)->int:
    result=await db.execute(delete(LoginAttempt).where(LoginAttempt.created_at<datetime.now(UTC)-timedelta(days=days)))
    await db.commit();return int(result.rowcount or 0)
