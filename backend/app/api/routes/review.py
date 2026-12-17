from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.db.models import Transaction
from app.db.session import get_session

router=APIRouter(prefix="/review",tags=["review"])
@router.get("/count")
async def review_count(user:CurrentUser,db:AsyncSession=Depends(get_session))->dict[str,int]:
    count=await db.scalar(select(func.count()).select_from(Transaction).where(Transaction.user_id==user.id,Transaction.needs_review.is_(True)))
    return {"count":int(count or 0)}
