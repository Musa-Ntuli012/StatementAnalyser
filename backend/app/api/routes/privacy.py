import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import SESSION_COOKIE, CurrentUser
from app.api.schemas import DemoRequest, DemoResponse, EraseRequest
from app.core.security import verify_password
from app.db.models import Category, Transaction, User
from app.db.session import get_session
from app.services.audit import record_audit
from app.services.demo import generate_demo_data
from app.services.privacy import export_user_data

router=APIRouter(tags=["privacy"])
def serialise(value:object)->object:
    if isinstance(value, date | datetime | UUID | Decimal): return str(value)
    raise TypeError(f"Cannot serialise {type(value).__name__}")
@router.get("/exports/personal-data")
async def personal_export(user:CurrentUser,db:AsyncSession=Depends(get_session))->Response:
    await record_audit(db,user_id=user.id,event_type="personal_data_exported");await db.commit();data=await export_user_data(db,user.id)
    return Response(json.dumps(data,default=serialise,indent=2),media_type="application/json",headers={"Content-Disposition":"attachment; filename=statement-analyser-export.json","Cache-Control":"no-store"})
@router.get("/exports/transactions.csv")
async def transaction_export(user:CurrentUser,db:AsyncSession=Depends(get_session))->StreamingResponse:
    rows=(await db.execute(select(Transaction,Category).outerjoin(Category).where(Transaction.user_id==user.id).order_by(Transaction.posted_on))).all();stream=io.StringIO();writer=csv.writer(stream);writer.writerow(["date","description","amount_cents","category"])
    for transaction,category in rows: writer.writerow([transaction.posted_on.isoformat(),transaction.raw_description,transaction.amount_cents,category.name if category else ""])
    await record_audit(db,user_id=user.id,event_type="transactions_exported",metadata={"row_count":len(rows)});await db.commit();return StreamingResponse(iter([stream.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=transactions.csv","Cache-Control":"no-store"})
@router.post("/demo/generate",response_model=DemoResponse)
async def demo(payload:DemoRequest,user:CurrentUser,db:AsyncSession=Depends(get_session))->DemoResponse:
    count=await generate_demo_data(db,user_id=user.id,seed=payload.seed);await record_audit(db,user_id=user.id,event_type="demo_data_generated",metadata={"row_count":count});await db.commit();return DemoResponse(transactions_created=count)
@router.post("/privacy/erase",status_code=204)
async def erase(payload:EraseRequest,response:Response,user:CurrentUser,db:AsyncSession=Depends(get_session))->None:
    stored=await db.scalar(select(User).where(User.id==user.id))
    if stored is None or not verify_password(stored.password_hash,payload.password): raise HTTPException(403,"Password is incorrect")
    await db.delete(stored);await db.commit();response.delete_cookie(SESSION_COOKIE,path="/")
