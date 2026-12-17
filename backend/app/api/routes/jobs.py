from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import JobResponse
from app.db.models import Job
from app.db.session import get_session

router=APIRouter(prefix="/jobs",tags=["jobs"])
@router.get("/{job_id}",response_model=JobResponse)
async def job_status(job_id:UUID,user:CurrentUser,db:AsyncSession=Depends(get_session))->Job:
    job=await db.scalar(select(Job).where(Job.id==job_id,Job.user_id==user.id))
    if job is None: raise HTTPException(404,"Job not found")
    return job
