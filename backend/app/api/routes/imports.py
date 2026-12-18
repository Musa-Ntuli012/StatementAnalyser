import asyncio
import csv
import hashlib
import io
import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.pdf_statement import PdfStatementError, extract_pdf_statement
from app.api.dependencies import CurrentUser
from app.api.schemas import (
    ConfirmImportResponse,
    ImportPreviewResponse,
    ImportResponse,
    ImportRowCorrection,
    ImportRowResponse,
    ImportRowsPage,
)
from app.core.config import get_settings
from app.db.models import ImportRow, Job, StatementImport, Transaction
from app.db.session import get_session
from app.domain.dedupe import transaction_fingerprint
from app.services.imports import (
    ColumnMapping,
    ImportError,
    confirm_import,
    rollback_import,
    stage_import,
)
from app.services.jobs import enqueue

router = APIRouter(prefix="/imports", tags=["imports"])
settings = get_settings()
PDF_EXTRACTION_SLOTS = asyncio.Semaphore(2)


def safe_name(name: str | None) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", (name or "statement.csv"))
    return cleaned[:255]


def decimal_amount(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


@router.get("", response_model=list[ImportResponse])
async def list_imports(
    user: CurrentUser, db: AsyncSession = Depends(get_session)
) -> list[StatementImport]:
    return list(
        (
            await db.scalars(
                select(StatementImport)
                .where(StatementImport.user_id == user.id)
                .order_by(StatementImport.created_at.desc())
            )
        ).all()
    )


@router.post("/preview", response_model=ImportPreviewResponse, status_code=201)
async def preview_import(
    user: CurrentUser,
    account_id: Annotated[UUID, Form()],
    date_column: Annotated[str, Form()],
    description_column: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    amount_column: Annotated[str | None, Form()] = None,
    balance_column: Annotated[str | None, Form()] = None,
    debit_column: Annotated[str | None, Form()] = None,
    credit_column: Annotated[str | None, Form()] = None,
    pdf_password: Annotated[str | None, Form()] = None,
    date_format: Annotated[str, Form()] = "%Y-%m-%d",
    db: AsyncSession = Depends(get_session),
) -> ImportPreviewResponse:
    extension = (file.filename or "").lower().rsplit(".", 1)[-1]
    if extension not in {"csv", "pdf"}:
        raise HTTPException(415, "Only CSV and PDF files are accepted")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "File exceeds the upload limit")
    mapping = ColumnMapping(
        date=date_column,
        description=description_column,
        amount=amount_column,
        balance=balance_column,
        debit=debit_column,
        credit=credit_column,
        date_format=date_format,
    )
    source_sha256 = hashlib.sha256(content).hexdigest()
    adapter_id = "generic"
    ocr_used = False
    if extension == "pdf":
        try:
            async with PDF_EXTRACTION_SLOTS:
                extraction = await asyncio.to_thread(
                    extract_pdf_statement, content, password=pdf_password
                )
            transactions = extraction.transactions
            ocr_used = extraction.used_ocr
        except PdfStatementError as exc:
            raise HTTPException(422, str(exc)) from exc
        stream = io.StringIO()
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "Date",
                "Description",
                "Amount",
                "Balance",
                "Source Page",
                "Extraction Confidence",
            ],
        )
        writer.writeheader()
        for transaction in transactions:
            amount = decimal_amount(transaction.amount_cents)
            balance = (
                ""
                if transaction.balance_cents is None
                else decimal_amount(transaction.balance_cents)
            )
            writer.writerow(
                {
                    "Date": transaction.posted_on,
                    "Description": transaction.description,
                    "Amount": amount,
                    "Balance": balance,
                    "Source Page": transaction.page_number,
                    "Extraction Confidence": transaction.confidence,
                }
            )
        content = stream.getvalue().encode("utf-8")
        mapping = ColumnMapping(
            date="Date", description="Description", amount="Amount", balance="Balance"
        )
        adapter_id = extraction.adapter_id
    try:
        result = await stage_import(
            db,
            user_id=user.id,
            account_id=account_id,
            file_name=safe_name(file.filename),
            content=content,
            mapping=mapping,
            source_sha256=source_sha256,
            adapter_id=adapter_id,
        )
    except ImportError as exc:
        raise HTTPException(422, str(exc)) from exc
    return ImportPreviewResponse(
        import_=ImportResponse.model_validate(result.statement_import),
        sample_rows=[ImportRowResponse.model_validate(row) for row in result.sample_rows],
        warning_count=result.warning_count,
        ocr_used=ocr_used,
    )


@router.post("/{import_id}/confirm", response_model=ConfirmImportResponse)
async def confirm(
    import_id: UUID,
    user: CurrentUser,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)],
    db: AsyncSession = Depends(get_session),
    accept_pdf_warnings: Annotated[bool, Header(alias="Accept-Pdf-Warnings")] = False,
) -> ConfirmImportResponse:
    has_warnings = await db.scalar(
        select(ImportRow.id)
        .where(
            ImportRow.import_id == import_id,
            ImportRow.user_id == user.id,
            ImportRow.raw["Extraction Confidence"].astext == "check",
        )
        .limit(1)
    )
    if has_warnings and not accept_pdf_warnings:
        raise HTTPException(
            409, "Review and accept the PDF extraction warnings before confirmation"
        )
    try:
        item = await confirm_import(
            db, user_id=user.id, import_id=import_id, idempotency_key=idempotency_key
        )
        job = await db.scalar(
            select(Job)
            .where(
                Job.user_id == user.id,
                Job.kind == "categorise_import",
                Job.payload["import_id"].astext == str(item.id),
            )
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        if job is None:
            job = await enqueue(
                db, user_id=user.id, kind="categorise_import", payload={"import_id": str(item.id)}
            )
        return ConfirmImportResponse(import_=ImportResponse.model_validate(item), job=job)
    except ImportError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/{import_id}/rollback", response_model=ImportResponse)
async def rollback(
    import_id: UUID, user: CurrentUser, db: AsyncSession = Depends(get_session)
) -> StatementImport:
    try:
        return await rollback_import(db, user_id=user.id, import_id=import_id)
    except ImportError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/{import_id}/rows", response_model=ImportRowsPage)
async def import_rows(
    import_id: UUID,
    user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    warnings_only: bool = False,
    db: AsyncSession = Depends(get_session),
) -> ImportRowsPage:
    owned = await db.scalar(
        select(StatementImport.id).where(
            StatementImport.id == import_id, StatementImport.user_id == user.id
        )
    )
    if owned is None:
        raise HTTPException(404, "Import not found")
    filters = [ImportRow.import_id == import_id, ImportRow.user_id == user.id]
    if warnings_only:
        filters.append(ImportRow.raw["Extraction Confidence"].astext == "check")
    total = int(await db.scalar(select(func.count()).select_from(ImportRow).where(*filters)) or 0)
    rows = list(
        (
            await db.scalars(
                select(ImportRow)
                .where(*filters)
                .order_by(ImportRow.row_number)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
    )
    return ImportRowsPage(
        items=[ImportRowResponse.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/{import_id}/rows/{row_id}", response_model=ImportRowResponse)
async def correct_import_row(
    import_id: UUID,
    row_id: UUID,
    payload: ImportRowCorrection,
    user: CurrentUser,
    db: AsyncSession = Depends(get_session),
) -> ImportRow:
    statement = await db.scalar(
        select(StatementImport)
        .where(StatementImport.id == import_id, StatementImport.user_id == user.id)
        .with_for_update()
    )
    if statement is None:
        raise HTTPException(404, "Import not found")
    if statement.status != "previewed":
        raise HTTPException(409, "Only preview rows can be corrected")
    row = await db.scalar(
        select(ImportRow).where(
            ImportRow.id == row_id, ImportRow.import_id == import_id, ImportRow.user_id == user.id
        )
    )
    if row is None:
        raise HTTPException(404, "Import row not found")
    fingerprint = transaction_fingerprint(
        str(statement.account_id), payload.posted_on, payload.amount_cents, payload.description
    )
    existing = await db.scalar(
        select(Transaction.id)
        .where(
            Transaction.user_id == user.id,
            Transaction.account_id == statement.account_id,
            Transaction.fingerprint == fingerprint,
        )
        .limit(1)
    )
    sibling_rows = (
        await db.scalars(
            select(ImportRow).where(
                ImportRow.import_id == import_id,
                ImportRow.user_id == user.id,
                ImportRow.id != row.id,
            )
        )
    ).all()
    duplicate = bool(existing) or any(
        sibling.parsed.get("fingerprint") == fingerprint and sibling.state in {"new", "duplicate"}
        for sibling in sibling_rows
    )
    row.parsed = {
        "posted_on": payload.posted_on.isoformat(),
        "description": payload.description.strip(),
        "amount_cents": payload.amount_cents,
        "balance_cents": payload.balance_cents,
        "fingerprint": fingerprint,
    }
    row.raw = {**row.raw, "Extraction Confidence": "corrected"}
    row.state = "duplicate" if duplicate else "new"
    row.error_code = None
    row.error_message = None
    all_rows = [*sibling_rows, row]
    statement.new_count = sum(item.state == "new" for item in all_rows)
    statement.duplicate_count = sum(item.state == "duplicate" for item in all_rows)
    statement.error_count = sum(item.state == "error" for item in all_rows)
    await db.commit()
    await db.refresh(row)
    return row


@router.delete("/{import_id}", status_code=204)
async def discard_import(
    import_id: UUID, user: CurrentUser, db: AsyncSession = Depends(get_session)
) -> None:
    statement = await db.scalar(
        select(StatementImport)
        .where(StatementImport.id == import_id, StatementImport.user_id == user.id)
        .with_for_update()
    )
    if statement is None:
        raise HTTPException(404, "Import not found")
    if statement.status == "confirmed":
        raise HTTPException(409, "Confirmed imports must be rolled back before deletion")
    await db.delete(statement)
    await db.commit()
