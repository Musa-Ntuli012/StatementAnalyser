"""Transactional statement import use cases, independent of the HTTP layer."""
import csv
import hashlib
import io
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.registry import detect_mapping
from app.db.models import Account, ImportRow, StatementImport, Transaction
from app.domain.dedupe import transaction_fingerprint
from app.domain.money import MoneyParseError, parse_zar_cents


class ImportError(ValueError):
    pass

@dataclass(frozen=True)
class ColumnMapping:
    date: str
    description: str
    amount: str | None = None
    balance: str | None = None
    debit: str | None = None
    credit: str | None = None
    date_format: str = "%Y-%m-%d"

@dataclass(frozen=True)
class PreviewResult:
    statement_import: StatementImport
    sample_rows: list[ImportRow]
    warning_count: int


def decode_csv(content: bytes) -> str:
    if not content or b"\x00" in content:
        raise ImportError("The file is empty or is not a text CSV")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportError("Use UTF-8 or Windows-1252 encoding")

def read_csv(text: str) -> tuple[list[str], list[dict[str, str]]]:
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
    except csv.Error as exc:
        raise ImportError("Could not detect the CSV delimiter") from exc
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ImportError("The CSV has no header row")
    headers = [header.strip() for header in reader.fieldnames if header]
    rows = [{(key or "").strip(): (value or "").strip() for key, value in row.items()} for row in reader]
    return headers, rows

def parse_row(row: dict[str, str], mapping: ColumnMapping) -> tuple[dict[str, object], str | None]:
    try:
        posted_on = datetime.strptime(row[mapping.date], mapping.date_format).date()
    except (KeyError, ValueError):
        return {}, "bad_date"
    description = row.get(mapping.description, "").strip()
    if not description:
        return {"posted_on": posted_on.isoformat()}, "missing_description"
    try:
        if mapping.amount:
            amount = parse_zar_cents(row[mapping.amount])
        else:
            debit_raw = row.get(mapping.debit or "", "").strip()
            credit_raw = row.get(mapping.credit or "", "").strip()
            if bool(debit_raw) == bool(credit_raw):
                raise MoneyParseError("Exactly one debit or credit amount is required")
            amount = -abs(parse_zar_cents(debit_raw)) if debit_raw else abs(parse_zar_cents(credit_raw))
    except (KeyError, MoneyParseError):
        return {"posted_on": posted_on.isoformat(), "description": description}, "bad_amount"
    balance: int | None = None
    if mapping.balance and row.get(mapping.balance):
        try:
            balance = parse_zar_cents(row[mapping.balance])
        except MoneyParseError:
            return {"posted_on": posted_on.isoformat(), "description": description, "amount_cents": amount}, "bad_balance"
    return {"posted_on": posted_on.isoformat(), "description": description, "amount_cents": amount, "balance_cents": balance}, None

async def stage_import(db: AsyncSession, *, user_id: UUID, account_id: UUID, file_name: str, content: bytes, mapping: ColumnMapping, source_sha256: str | None = None, adapter_id: str = "generic") -> PreviewResult:
    account = await db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user_id))
    if account is None:
        raise ImportError("Account not found")
    text = decode_csv(content); headers, rows = read_csv(text)
    if not mapping.amount and not (mapping.debit and mapping.credit):
        detected = detect_mapping(headers)
        if detected is None:
            raise ImportError("Could not detect columns. Map date, description and amount manually")
        mapping = ColumnMapping(detected.date, detected.description, detected.amount, detected.balance, detected.debit, detected.credit, detected.date_format)
    required = {mapping.date, mapping.description}
    required.update([mapping.amount] if mapping.amount else [name for name in (mapping.debit, mapping.credit) if name])
    if not required.issubset(headers):
        raise ImportError(f"Missing mapped columns: {', '.join(sorted(required - set(headers)))}")
    file_hash = source_sha256 or hashlib.sha256(content).hexdigest()
    existing = await db.scalar(select(StatementImport).where(StatementImport.user_id == user_id, StatementImport.file_sha256 == file_hash, StatementImport.status != "rolled_back"))
    if existing:
        raise ImportError("This file has already been imported or previewed")
    item = StatementImport(user_id=user_id, account_id=account_id, file_name=file_name, file_sha256=file_hash, adapter_id=adapter_id, status="uploaded", row_count=len(rows), new_count=0, duplicate_count=0, error_count=0, idempotency_key=None)
    db.add(item); await db.flush()
    fingerprints = set((await db.scalars(select(Transaction.fingerprint).where(Transaction.user_id == user_id, Transaction.account_id == account_id))).all())
    staged: list[ImportRow] = []; seen = set(fingerprints); new_count = duplicate_count = error_count = 0
    for number, raw in enumerate(rows, start=2):
        parsed, error = parse_row(raw, mapping); state = "error"
        if error: error_count += 1
        else:
            fingerprint = transaction_fingerprint(str(account_id), date.fromisoformat(str(parsed["posted_on"])), int(str(parsed["amount_cents"])), str(parsed["description"]))
            parsed["fingerprint"] = fingerprint
            if fingerprint in seen: state = "duplicate"; duplicate_count += 1
            else: state = "new"; new_count += 1; seen.add(fingerprint)
        staged.append(ImportRow(import_id=item.id, user_id=user_id, row_number=number, raw=raw, parsed=parsed, state=state, error_code=error, error_message=None))
    db.add_all(staged); item.status="previewed"; item.new_count=new_count; item.duplicate_count=duplicate_count; item.error_count=error_count
    await db.commit()
    return PreviewResult(item, staged[:20], sum(1 for row in staged if row.raw.get("Extraction Confidence") == "check"))

async def confirm_import(db: AsyncSession, *, user_id: UUID, import_id: UUID, idempotency_key: str) -> StatementImport:
    item = await db.scalar(select(StatementImport).where(StatementImport.id == import_id, StatementImport.user_id == user_id).with_for_update())
    if item is None: raise ImportError("Import not found")
    if item.status == "confirmed":
        if item.idempotency_key == idempotency_key: return item
        raise ImportError("Import is already confirmed")
    if item.status != "previewed": raise ImportError("Only a previewed import can be confirmed")
    rows = (await db.scalars(select(ImportRow).where(ImportRow.import_id == item.id, ImportRow.user_id == user_id, ImportRow.state == "new").order_by(ImportRow.row_number))).all()
    for row in rows:
        parsed = row.parsed
        db.add(Transaction(user_id=user_id, account_id=item.account_id, import_id=item.id, posted_on=date.fromisoformat(str(parsed["posted_on"])), amount_cents=int(str(parsed["amount_cents"])), balance_cents=int(str(parsed["balance_cents"])) if parsed.get("balance_cents") is not None else None, raw_description=str(parsed["description"]), clean_description="", fingerprint=str(parsed["fingerprint"]), category_source="none", needs_review=True))
    item.status="confirmed"; item.idempotency_key=idempotency_key; item.confirmed_at=datetime.now().astimezone()
    await db.commit(); await db.refresh(item); return item

async def rollback_import(db: AsyncSession, *, user_id: UUID, import_id: UUID) -> StatementImport:
    item = await db.scalar(select(StatementImport).where(StatementImport.id == import_id, StatementImport.user_id == user_id).with_for_update())
    if item is None: raise ImportError("Import not found")
    if item.status != "confirmed": raise ImportError("Only a confirmed import can be rolled back")
    await db.execute(delete(Transaction).where(Transaction.import_id == item.id, Transaction.user_id == user_id))
    item.status="rolled_back"; await db.commit(); await db.refresh(item); return item
