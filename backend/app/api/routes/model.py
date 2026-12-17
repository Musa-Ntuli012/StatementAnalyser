from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import JobResponse, ModelVersionResponse
from app.core.config import get_settings
from app.db.models import Job, ModelVersion
from app.db.session import get_session
from app.services.jobs import enqueue

router=APIRouter(prefix="/model",tags=["model"]);settings=get_settings()
@router.get("/versions",response_model=list[ModelVersionResponse])
async def versions(user:CurrentUser,db:AsyncSession=Depends(get_session))->list[ModelVersion]:return list((await db.scalars(select(ModelVersion).where(ModelVersion.user_id==user.id).order_by(ModelVersion.version.desc()))).all())
@router.post("/retrain",response_model=JobResponse,status_code=202)
async def train(user:CurrentUser,db:AsyncSession=Depends(get_session)) -> Job:
    return await enqueue(db,user_id=user.id,kind="retrain_model")

@router.post("/versions/{version_id}/activate",response_model=ModelVersionResponse)
async def activate(version_id:UUID,user:CurrentUser,db:AsyncSession=Depends(get_session))->ModelVersion:
    item=await db.scalar(select(ModelVersion).where(ModelVersion.id==version_id,ModelVersion.user_id==user.id))
    if item is None:raise HTTPException(404,"Model version not found")
    if not (settings.model_dir/item.file_name).exists():raise HTTPException(409,"Model file is unavailable")
    await db.execute(update(ModelVersion).where(ModelVersion.user_id==user.id).values(is_active=False));item.is_active=True;await db.commit();await db.refresh(item);return item
