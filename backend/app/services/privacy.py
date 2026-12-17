from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Account,
    AuditEvent,
    Category,
    CategoryCorrection,
    Rule,
    StatementImport,
    Transaction,
    User,
)


async def export_user_data(db:AsyncSession,user_id:UUID)->dict[str,object]:
    user=await db.scalar(select(User).where(User.id==user_id))
    if user is None: return {}
    async def rows(model:object)->list[dict[str,object]]:
        values=(await db.scalars(select(model).where(model.user_id==user_id))).all()  # type: ignore[call-overload, attr-defined]
        return [{column.name:getattr(value,column.name) for column in value.__table__.columns if column.name not in {"password_hash","token_hash"}} for value in values]
    return {"schema_version":"1.0","exported_for":str(user.id),"profile":{"email":user.email,"display_name":user.display_name,"settings":user.settings},"accounts":await rows(Account),"imports":await rows(StatementImport),"transactions":await rows(Transaction),"categories":await rows(Category),"rules":await rows(Rule),"corrections":await rows(CategoryCorrection),"audit_events":await rows(AuditEvent)}
