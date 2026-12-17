from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import AccountCreate, AccountResponse, AccountUpdate
from app.db.models import Account, Transaction
from app.db.session import get_session

router = APIRouter(prefix="/accounts", tags=["accounts"])
@router.get("", response_model=list[AccountResponse])
async def list_accounts(user: CurrentUser, db: AsyncSession = Depends(get_session)) -> list[Account]:
    return list((await db.scalars(select(Account).where(Account.user_id == user.id).order_by(Account.created_at))).all())
@router.post("", response_model=AccountResponse, status_code=201)
async def create_account(payload: AccountCreate, user: CurrentUser, db: AsyncSession = Depends(get_session)) -> Account:
    account = Account(user_id=user.id, **payload.model_dump()); db.add(account); await db.commit(); await db.refresh(account); return account
@router.patch("/{account_id}", response_model=AccountResponse)
async def update_account(account_id: UUID, payload: AccountUpdate, user: CurrentUser, db: AsyncSession = Depends(get_session)) -> Account:
    account = await db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user.id))
    if account is None: raise HTTPException(status_code=404, detail="Account not found")
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(account, key, value)
    await db.commit(); await db.refresh(account); return account
@router.delete("/{account_id}", status_code=204)
async def delete_account(account_id: UUID, user: CurrentUser, db: AsyncSession = Depends(get_session)) -> None:
    account = await db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user.id))
    if account is None: raise HTTPException(status_code=404, detail="Account not found")
    has_transactions = await db.scalar(select(Transaction.id).where(Transaction.account_id == account.id, Transaction.user_id == user.id).limit(1))
    if has_transactions: raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Account with transactions cannot be deleted")
    await db.delete(account); await db.commit()
