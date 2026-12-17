import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    RuleCreate,
    RuleResponse,
    RuleUpdate,
)
from app.db.models import Category, Rule, Transaction
from app.db.session import get_session

router=APIRouter(tags=["categories"])
def slugify(name: str) -> str: return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
@router.get("/categories",response_model=list[CategoryResponse])
async def categories(user:CurrentUser,db:AsyncSession=Depends(get_session))->list[Category]: return list((await db.scalars(select(Category).where(Category.user_id==user.id).order_by(Category.name))).all())
@router.post("/categories",response_model=CategoryResponse,status_code=201)
async def create_category(payload:CategoryCreate,user:CurrentUser,db:AsyncSession=Depends(get_session))->Category:
    slug=slugify(payload.name)
    if not slug: raise HTTPException(422,"Category name must contain letters or numbers")
    if await db.scalar(select(Category.id).where(Category.user_id==user.id,Category.slug==slug)): raise HTTPException(409,"Category already exists")
    item=Category(user_id=user.id,name=payload.name.strip(),slug=slug,colour=payload.colour,is_system=False);db.add(item);await db.commit();await db.refresh(item);return item
@router.get("/rules",response_model=list[RuleResponse])
async def rules(user:CurrentUser,db:AsyncSession=Depends(get_session))->list[Rule]: return list((await db.scalars(select(Rule).where(Rule.user_id==user.id).order_by(Rule.priority))).all())
@router.post("/rules",response_model=RuleResponse,status_code=201)
async def create_rule(payload:RuleCreate,user:CurrentUser,db:AsyncSession=Depends(get_session))->Rule:
    category=await db.scalar(select(Category).where(Category.id==payload.category_id,Category.user_id==user.id))
    if category is None: raise HTTPException(404,"Category not found")
    if payload.match_type=="regex":
        try: re.compile(payload.pattern)
        except re.error as exc: raise HTTPException(422,"Invalid regular expression") from exc
    item=Rule(user_id=user.id,**payload.model_dump(),is_active=True);db.add(item);await db.commit();await db.refresh(item);return item

@router.patch("/categories/{category_id}",response_model=CategoryResponse)
async def update_category(category_id:UUID,payload:CategoryUpdate,user:CurrentUser,db:AsyncSession=Depends(get_session))->Category:
    category=await db.scalar(select(Category).where(Category.id==category_id,Category.user_id==user.id))
    if category is None:raise HTTPException(404,"Category not found")
    if category.is_system and payload.name is not None:raise HTTPException(409,"System category names cannot be changed")
    values=payload.model_dump(exclude_unset=True)
    for key,value in values.items():setattr(category,key,value)
    await db.commit();await db.refresh(category);return category

@router.delete("/categories/{category_id}",status_code=204)
async def delete_category(category_id:UUID,user:CurrentUser,db:AsyncSession=Depends(get_session))->None:
    category=await db.scalar(select(Category).where(Category.id==category_id,Category.user_id==user.id))
    if category is None:raise HTTPException(404,"Category not found")
    if category.is_system:raise HTTPException(409,"System categories cannot be deleted")
    if await db.scalar(select(Transaction.id).where(Transaction.user_id==user.id,Transaction.category_id==category.id).limit(1)):raise HTTPException(409,"Category is used by transactions")
    if await db.scalar(select(Rule.id).where(Rule.user_id==user.id,Rule.category_id==category.id).limit(1)):raise HTTPException(409,"Delete category rules first")
    await db.delete(category);await db.commit()

@router.patch("/rules/{rule_id}",response_model=RuleResponse)
async def update_rule(rule_id:UUID,payload:RuleUpdate,user:CurrentUser,db:AsyncSession=Depends(get_session))->Rule:
    rule=await db.scalar(select(Rule).where(Rule.id==rule_id,Rule.user_id==user.id))
    if rule is None:raise HTTPException(404,"Rule not found")
    values=payload.model_dump(exclude_unset=True)
    if (category_id:=values.get("category_id")) and not await db.scalar(select(Category.id).where(Category.id==category_id,Category.user_id==user.id)):raise HTTPException(404,"Category not found")
    if (pattern:=values.get("pattern")) and rule.match_type=="regex":
        try:re.compile(str(pattern))
        except re.error as exc:raise HTTPException(422,"Invalid regular expression") from exc
    for key,value in values.items():setattr(rule,key,value)
    await db.commit();await db.refresh(rule);return rule

@router.delete("/rules/{rule_id}",status_code=204)
async def delete_rule(rule_id:UUID,user:CurrentUser,db:AsyncSession=Depends(get_session))->None:
    rule=await db.scalar(select(Rule).where(Rule.id==rule_id,Rule.user_id==user.id))
    if rule is None:raise HTTPException(404,"Rule not found")
    await db.delete(rule);await db.commit()
