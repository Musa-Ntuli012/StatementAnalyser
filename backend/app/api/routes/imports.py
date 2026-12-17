import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.api.schemas import (
    ConfirmImportResponse,
    ImportPreviewResponse,
    ImportResponse,
    ImportRowResponse,
)
from app.core.config import get_settings
from app.db.models import Job, StatementImport
from app.db.session import get_session
from app.services.imports import (
    ColumnMapping,
    ImportError,
    confirm_import,
    rollback_import,
    stage_import,
)
from app.services.jobs import enqueue

router = APIRouter(prefix="/imports", tags=["imports"]); settings = get_settings()
def safe_name(name: str | None) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", (name or "statement.csv"))
    return cleaned[:255]
@router.get("", response_model=list[ImportResponse])
async def list_imports(user: CurrentUser, db: AsyncSession = Depends(get_session)) -> list[StatementImport]:
    return list((await db.scalars(select(StatementImport).where(StatementImport.user_id == user.id).order_by(StatementImport.created_at.desc()))).all())
@router.post("/preview", response_model=ImportPreviewResponse, status_code=201)
async def preview_import(user: CurrentUser, account_id: Annotated[UUID, Form()], date_column: Annotated[str, Form()], description_column: Annotated[str, Form()], file: Annotated[UploadFile, File()], amount_column: Annotated[str | None, Form()] = None, balance_column: Annotated[str | None, Form()] = None, debit_column: Annotated[str | None, Form()] = None, credit_column: Annotated[str | None, Form()] = None, date_format: Annotated[str, Form()] = "%Y-%m-%d", db: AsyncSession = Depends(get_session)) -> ImportPreviewResponse:
    if not (file.filename or "").lower().endswith(".csv"): raise HTTPException(415, "Only CSV files are accepted")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024: raise HTTPException(413, "File exceeds the upload limit")
    try: result = await stage_import(db, user_id=user.id, account_id=account_id, file_name=safe_name(file.filename), content=content, mapping=ColumnMapping(date=date_column, description=description_column, amount=amount_column, balance=balance_column, debit=debit_column, credit=credit_column, date_format=date_format))
    except ImportError as exc: raise HTTPException(422, str(exc)) from exc
    return ImportPreviewResponse(import_=ImportResponse.model_validate(result.statement_import), sample_rows=[ImportRowResponse.model_validate(row) for row in result.sample_rows])
@router.post("/{import_id}/confirm", response_model=ConfirmImportResponse)
async def confirm(import_id: UUID, user: CurrentUser, idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)], db: AsyncSession = Depends(get_session)) -> ConfirmImportResponse:
    try:
        item = await confirm_import(db, user_id=user.id, import_id=import_id, idempotency_key=idempotency_key)
        job = await db.scalar(select(Job).where(Job.user_id == user.id, Job.kind == "categorise_import", Job.payload["import_id"].astext == str(item.id)).order_by(Job.created_at.desc()).limit(1))
        if job is None:
            job = await enqueue(db, user_id=user.id, kind="categorise_import", payload={"import_id": str(item.id)})
        return ConfirmImportResponse(import_=ImportResponse.model_validate(item), job=job)
    except ImportError as exc: raise HTTPException(409, str(exc)) from exc
@router.post("/{import_id}/rollback", response_model=ImportResponse)
async def rollback(import_id: UUID, user: CurrentUser, db: AsyncSession = Depends(get_session)) -> StatementImport:
    try: return await rollback_import(db, user_id=user.id, import_id=import_id)
    except ImportError as exc: raise HTTPException(409, str(exc)) from exc
