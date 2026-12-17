from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import (
    BulkCategoryRequest,
    CategoryCorrectionRequest,
    TransactionPage,
    TransactionResponse,
)
from app.db.models import Category, CategoryCorrection, Rule, Transaction
from app.db.session import get_session

router=APIRouter(prefix="/transactions",tags=["transactions"])
@router.get("",response_model=TransactionPage)
async def list_transactions(user:CurrentUser,db:AsyncSession=Depends(get_session),q:str|None=None,category_id:UUID|None=None,account_id:UUID|None=None,needs_review:bool|None=None,date_from:date|None=None,date_to:date|None=None,page:int=Query(1,ge=1),page_size:int=Query(50,ge=1,le=200))->TransactionPage:
    filters=[Transaction.user_id==user.id]
    if q: filters.append(or_(Transaction.raw_description.ilike(f"%{q}%"),Transaction.clean_description.ilike(f"%{q}%")))
    if category_id: filters.append(Transaction.category_id==category_id)
    if account_id: filters.append(Transaction.account_id==account_id)
    if needs_review is not None: filters.append(Transaction.needs_review==needs_review)
    if date_from: filters.append(Transaction.posted_on>=date_from)
    if date_to: filters.append(Transaction.posted_on<=date_to)
    total=int(await db.scalar(select(func.count()).select_from(Transaction).where(*filters)) or 0)
    items=list((await db.scalars(select(Transaction).where(*filters).order_by(Transaction.posted_on.desc(),Transaction.id).offset((page-1)*page_size).limit(page_size))).all())
    return TransactionPage(items=[TransactionResponse.model_validate(x) for x in items],total=total,page=page,page_size=page_size)
@router.patch("/{transaction_id}/category",response_model=TransactionResponse)
async def correct_category(transaction_id:UUID,payload:CategoryCorrectionRequest,user:CurrentUser,db:AsyncSession=Depends(get_session))->Transaction:
    transaction=await db.scalar(select(Transaction).where(Transaction.id==transaction_id,Transaction.user_id==user.id))
    category=await db.scalar(select(Category).where(Category.id==payload.category_id,Category.user_id==user.id))
    if transaction is None: raise HTTPException(404,"Transaction not found")
    if category is None: raise HTTPException(404,"Category not found")
    previous=transaction.category_id;created_rule=None
    if payload.create_rule:
        pattern=(payload.rule_pattern or transaction.clean_description or transaction.raw_description).strip()
        created_rule=Rule(user_id=user.id,category_id=category.id,name=f"Match {pattern[:60]}",match_type="contains",pattern=pattern,priority=100,is_active=True);db.add(created_rule);await db.flush()
    transaction.category_id=category.id;transaction.category_source="user";transaction.confidence=100;transaction.category_explanation=f"Set by you to {category.name}";transaction.needs_review=False
    db.add(CategoryCorrection(user_id=user.id,transaction_id=transaction.id,previous_category_id=previous,new_category_id=category.id,created_rule_id=created_rule.id if created_rule else None));await db.commit();await db.refresh(transaction);return transaction

@router.post("/actions/bulk-category",response_model=dict[str,int])
async def bulk_category(payload: BulkCategoryRequest,user:CurrentUser,db:AsyncSession=Depends(get_session))->dict[str,int]:
    category=await db.scalar(select(Category).where(Category.id==payload.category_id,Category.user_id==user.id))
    if category is None: raise HTTPException(404,"Category not found")
    transactions=(await db.scalars(select(Transaction).where(Transaction.id.in_(payload.transaction_ids),Transaction.user_id==user.id))).all()
    for transaction in transactions:
        previous=transaction.category_id;transaction.category_id=category.id;transaction.category_source="user";transaction.confidence=100;transaction.category_explanation=f"Bulk set by you to {category.name}";transaction.needs_review=False
        db.add(CategoryCorrection(user_id=user.id,transaction_id=transaction.id,previous_category_id=previous,new_category_id=category.id,created_rule_id=None))
    await db.commit();return {"updated":len(transactions)}
