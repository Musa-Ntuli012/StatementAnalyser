import hashlib
import random
from datetime import date
from uuid import UUID

from dateutil.relativedelta import relativedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Account, Category, StatementImport, Transaction
from app.domain.dedupe import transaction_fingerprint


async def generate_demo_data(db:AsyncSession,*,user_id:UUID,seed:int=42)->int:
    if await db.scalar(select(Transaction.id).where(Transaction.user_id==user_id).limit(1)): return 0
    rng=random.Random(seed)  # noqa: S311 - reproducible synthetic data, not security
    account=await db.scalar(select(Account).where(Account.user_id==user_id).limit(1))
    if account is None: account=Account(user_id=user_id,name="Demo cheque account",kind="cheque",bank_label="Demo Bank",adapter_id="synthetic",opening_balance_cents=250000);db.add(account);await db.flush()
    categories={item.slug:item for item in (await db.scalars(select(Category).where(Category.user_id==user_id))).all()}
    statement=StatementImport(user_id=user_id,account_id=account.id,file_name="synthetic-demo.csv",file_sha256=hashlib.sha256(f"demo-{seed}".encode()).hexdigest(),adapter_id="synthetic",status="confirmed",row_count=0,new_count=0,duplicate_count=0,error_count=0,idempotency_key=f"demo-{seed}");db.add(statement);await db.flush()
    today=date.today().replace(day=1); count=0
    templates=[("WOOLWORTHS",-rng.randint(45000,75000),"groceries"),("GAUTRAIN",-4200,"transport"),("NETFLIX",-19900,"dining"),("BANK SERVICE FEE",-24900,"bank-fees")]
    for offset in range(11,-1,-1):
        month=today-relativedelta(months=offset); rows=[(month.replace(day=25),"SALARY",3200000,"income"),(month.replace(day=1),"RENT",-950000,"housing")]+[(month.replace(day=min(5+i*4,28)),name,amount,category) for i,(name,amount,category) in enumerate(templates)]
        for posted,description,amount,slug in rows:
            fingerprint=transaction_fingerprint(str(account.id),posted,amount,description+str(offset));db.add(Transaction(user_id=user_id,account_id=account.id,import_id=statement.id,posted_on=posted,amount_cents=amount,balance_cents=None,raw_description=description,clean_description=description,category_id=categories[slug].id if slug in categories else None,category_source="system_rule",confidence=100,category_explanation="Synthetic demo label",needs_review=False,fingerprint=fingerprint));count+=1
    statement.row_count=count;statement.new_count=count;await db.commit();return count
