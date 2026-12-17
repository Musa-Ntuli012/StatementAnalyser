from calendar import monthrange
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import (
    AnomalyResponse,
    CategoryBreakdownItem,
    RecurringResponse,
    SummaryResponse,
    TrendItem,
)
from app.db.session import get_session
from app.domain.insights import (
    category_breakdown,
    detect_anomalies,
    detect_recurring,
    monthly_totals,
)
from app.services.insights import load_insight_transactions

router=APIRouter(tags=["insights"])
def month_bounds(month:str)->tuple[date,date]:
    try: year,number=map(int,month.split("-")); start=date(year,number,1); return start,date(year,number,monthrange(year,number)[1])
    except (ValueError,TypeError) as exc: raise HTTPException(422, "Month must be a valid YYYY-MM value") from exc
@router.get("/insights/summary",response_model=SummaryResponse)
async def summary(user:CurrentUser,month:str=Query(pattern=r"^\d{4}-\d{2}$"),account_id:UUID|None=None,db:AsyncSession=Depends(get_session))->SummaryResponse:
    start,end=month_bounds(month); totals=monthly_totals(await load_insight_transactions(db,user_id=user.id,date_from=start,date_to=end,account_id=account_id));return SummaryResponse(month=month,**totals)
@router.get("/insights/categories",response_model=list[CategoryBreakdownItem])
async def categories(user:CurrentUser,month:str=Query(pattern=r"^\d{4}-\d{2}$"),account_id:UUID|None=None,db:AsyncSession=Depends(get_session))->list[CategoryBreakdownItem]:
    start,end=month_bounds(month);return [CategoryBreakdownItem(**item) for item in category_breakdown(await load_insight_transactions(db,user_id=user.id,date_from=start,date_to=end,account_id=account_id))]
@router.get("/insights/trend",response_model=list[TrendItem])
async def trend(user:CurrentUser,months:int=Query(12,ge=1,le=24),account_id:UUID|None=None,db:AsyncSession=Depends(get_session))->list[TrendItem]:
    today=date.today(); cursor=date(today.year,today.month,1); result=[]
    for offset in reversed(range(months)):
        total_months=cursor.year*12+cursor.month-1-offset; start=date(total_months//12,total_months%12+1,1);end=date(start.year,start.month,monthrange(start.year,start.month)[1]);totals=monthly_totals(await load_insight_transactions(db,user_id=user.id,date_from=start,date_to=end,account_id=account_id));result.append(TrendItem(month=start.strftime("%Y-%m"),**totals))
    return result
@router.get("/recurring",response_model=list[RecurringResponse])
async def recurring(user:CurrentUser,account_id:UUID|None=None,db:AsyncSession=Depends(get_session))->list[RecurringResponse]: return [RecurringResponse(**item.__dict__) for item in detect_recurring(await load_insight_transactions(db,user_id=user.id,account_id=account_id))]
@router.get("/anomalies",response_model=list[AnomalyResponse])
async def anomalies(user:CurrentUser,account_id:UUID|None=None,db:AsyncSession=Depends(get_session))->list[AnomalyResponse]: return [AnomalyResponse(**item.__dict__) for item in detect_anomalies(await load_insight_transactions(db,user_id=user.id,account_id=account_id))]
