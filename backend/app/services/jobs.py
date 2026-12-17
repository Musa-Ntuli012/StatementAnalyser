from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Job


async def enqueue(db:AsyncSession,*,user_id:UUID,kind:str,payload:dict[str,object]|None=None)->Job:
    job=Job(user_id=user_id,kind=kind,status="queued",progress=0,payload=payload or {},result=None,error_code=None);db.add(job);await db.commit();await db.refresh(job);return job
async def claim_next(db:AsyncSession)->Job|None:
    job=await db.scalar(select(Job).where(Job.status=="queued").order_by(Job.created_at).with_for_update(skip_locked=True).limit(1))
    if job: job.status="running";job.started_at=datetime.now(UTC);await db.commit();await db.refresh(job)
    return job
