from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Category, Transaction
from app.domain.insights import InsightTransaction


async def load_insight_transactions(db:AsyncSession,*,user_id:UUID,date_from:date|None=None,date_to:date|None=None,account_id:UUID|None=None)->list[InsightTransaction]:
    query=select(Transaction,Category).outerjoin(Category,Transaction.category_id==Category.id).where(Transaction.user_id==user_id)
    if account_id: query=query.where(Transaction.account_id==account_id)
    if date_from: query=query.where(Transaction.posted_on>=date_from)
    if date_to: query=query.where(Transaction.posted_on<=date_to)
    rows=(await db.execute(query.order_by(Transaction.posted_on))).all()
    return [InsightTransaction(str(transaction.id),transaction.posted_on,transaction.amount_cents,transaction.clean_description or transaction.raw_description,category.slug if category else None) for transaction,category in rows]
