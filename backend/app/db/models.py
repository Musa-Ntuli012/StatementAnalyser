from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamped


class User(Timestamped, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(100))
    settings: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
class Account(Timestamped, Base):
    __tablename__ = "accounts"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100)); kind: Mapped[str] = mapped_column(String(20)); bank_label: Mapped[str] = mapped_column(String(100)); adapter_id: Mapped[str | None] = mapped_column(String(50)); opening_balance_cents: Mapped[int | None] = mapped_column(BigInteger)
class StatementImport(Timestamped, Base):
    __tablename__ = "imports"; __table_args__ = (UniqueConstraint("user_id", "idempotency_key"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True); account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE")); file_name: Mapped[str] = mapped_column(String(255)); file_sha256: Mapped[str] = mapped_column(String(64)); adapter_id: Mapped[str] = mapped_column(String(50)); status: Mapped[str] = mapped_column(String(20)); row_count: Mapped[int] = mapped_column(Integer, default=0); new_count: Mapped[int] = mapped_column(Integer, default=0); duplicate_count: Mapped[int] = mapped_column(Integer, default=0); error_count: Mapped[int] = mapped_column(Integer, default=0); idempotency_key: Mapped[str | None] = mapped_column(String(100)); confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
class ImportRow(Timestamped, Base):
    __tablename__ = "import_rows"
    import_id: Mapped[UUID] = mapped_column(ForeignKey("imports.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    row_number: Mapped[int] = mapped_column(Integer)
    raw: Mapped[dict[str, object]] = mapped_column(JSONB)
    parsed: Mapped[dict[str, object]] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(String(20))
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)

class Category(Timestamped, Base):
    __tablename__ = "categories"
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    slug: Mapped[str] = mapped_column(String(80))
    colour: Mapped[str] = mapped_column(String(7), default="#C8A24A")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("user_id", "slug"),)

class Rule(Timestamped, Base):
    __tablename__ = "rules"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    match_type: Mapped[str] = mapped_column(String(20), default="contains")
    pattern: Mapped[str] = mapped_column(String(200))
    priority: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

class CategoryCorrection(Timestamped, Base):
    __tablename__ = "category_corrections"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), index=True)
    previous_category_id: Mapped[UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    new_category_id: Mapped[UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    created_rule_id: Mapped[UUID | None] = mapped_column(ForeignKey("rules.id", ondelete="SET NULL"))

class Transaction(Timestamped, Base):
    __tablename__ = "transactions"; __table_args__ = (UniqueConstraint("user_id", "fingerprint"), Index("ix_transactions_user_posted", "user_id", "posted_on"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE")); account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE")); import_id: Mapped[UUID] = mapped_column(ForeignKey("imports.id", ondelete="CASCADE")); posted_on: Mapped[date] = mapped_column(Date); amount_cents: Mapped[int] = mapped_column(BigInteger); balance_cents: Mapped[int | None] = mapped_column(BigInteger); raw_description: Mapped[str] = mapped_column(Text); clean_description: Mapped[str] = mapped_column(Text, default=""); fingerprint: Mapped[str] = mapped_column(String(64)); category_id: Mapped[UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True); category_source: Mapped[str] = mapped_column(String(20), default="none"); confidence: Mapped[int | None] = mapped_column(Integer); category_explanation: Mapped[str | None] = mapped_column(Text); needs_review: Mapped[bool] = mapped_column(Boolean, default=True)

class Session(Timestamped, Base):
    __tablename__ = "sessions"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class AuditEvent(Timestamped, Base):
    __tablename__ = "audit_events"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    target_type: Mapped[str | None] = mapped_column(String(50))
    target_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)
    previous_hash: Mapped[str | None] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64), unique=True)

class Job(Timestamped, Base):
    __tablename__ = "jobs"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)
    result: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(50))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

class ModelVersion(Timestamped, Base):
    __tablename__ = "model_versions"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    file_name: Mapped[str] = mapped_column(String(255))
    training_rows: Mapped[int] = mapped_column(Integer)
    accuracy_percent: Mapped[int] = mapped_column(Integer)
    macro_f1_percent: Mapped[int] = mapped_column(Integer)
    labels: Mapped[list[str]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    __table_args__ = (UniqueConstraint("user_id", "version"),)

class LoginAttempt(Timestamped, Base):
    __tablename__ = "login_attempts"
    identifier_hash: Mapped[str] = mapped_column(String(64), index=True)
    succeeded: Mapped[bool] = mapped_column(Boolean, default=False)
