from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.domain.money import MAX_ABS_CENTS


class SetupStatus(BaseModel):
    setup_required: bool


class SetupRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)
    demo_mode: bool = False

    @field_validator("password")
    @classmethod
    def password_quality(cls, value: str) -> str:
        if value.lower() == value or value.upper() == value or not any(c.isdigit() for c in value):
            raise ValueError("Use upper and lower case letters and at least one number")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: EmailStr
    display_name: str


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["cheque", "savings", "credit_card"]
    bank_label: str = Field(min_length=1, max_length=100)
    opening_balance_cents: int | None = None


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    bank_label: str | None = Field(default=None, min_length=1, max_length=100)


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    kind: str
    bank_label: str
    opening_balance_cents: int | None
    created_at: datetime


class ImportRowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    row_number: int
    state: str
    raw: dict[str, object]
    parsed: dict[str, object]
    error_code: str | None


class ImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    account_id: UUID
    file_name: str
    adapter_id: str
    status: str
    row_count: int
    new_count: int
    duplicate_count: int
    error_count: int
    confirmed_at: datetime | None


class ImportPreviewResponse(BaseModel):
    import_: ImportResponse = Field(alias="import", serialization_alias="import")
    sample_rows: list[ImportRowResponse]
    warning_count: int = 0
    ocr_used: bool = False
    model_config = ConfigDict(populate_by_name=True)


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    colour: str = Field(default="#C8A24A", pattern=r"^#[0-9A-Fa-f]{6}$")


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    colour: str
    is_system: bool


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category_id: UUID
    match_type: Literal["contains", "regex"] = "contains"
    pattern: str = Field(min_length=2, max_length=200)
    priority: int = Field(default=100, ge=1, le=1000)


class RuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    category_id: UUID
    match_type: str
    pattern: str
    priority: int
    is_active: bool


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    account_id: UUID
    posted_on: date
    amount_cents: int
    raw_description: str
    clean_description: str
    category_id: UUID | None
    category_source: str
    confidence: int | None
    category_explanation: str | None
    needs_review: bool


class TransactionPage(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int


class CategoryCorrectionRequest(BaseModel):
    category_id: UUID
    create_rule: bool = False
    rule_pattern: str | None = Field(default=None, min_length=2, max_length=200)


class SummaryResponse(BaseModel):
    month: str
    money_in_cents: int
    money_out_cents: int
    net_cents: int
    fees_cents: int


class CategoryBreakdownItem(BaseModel):
    category: str
    amount_cents: int


class TrendItem(BaseModel):
    month: str
    money_in_cents: int
    money_out_cents: int
    net_cents: int
    fees_cents: int


class RecurringResponse(BaseModel):
    merchant: str
    typical_amount_cents: int
    frequency_days: int
    next_expected_on: date
    occurrence_count: int
    price_change_percent: int | None
    explanation: str


class AnomalyResponse(BaseModel):
    transaction_id: str
    amount_cents: int
    merchant: str
    severity: str
    explanation: str


class EraseRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    confirmation: Literal["ERASE ALL DATA"]


class DemoRequest(BaseModel):
    seed: int = Field(default=42, ge=0, le=1_000_000)


class DemoResponse(BaseModel):
    transactions_created: int


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    kind: str
    status: str
    progress: int
    result: dict[str, object] | None
    error_code: str | None
    created_at: datetime


class BulkCategoryRequest(BaseModel):
    transaction_ids: list[UUID] = Field(min_length=1, max_length=500)
    category_id: UUID


class BulkCategoryResponse(BaseModel):
    updated: int


class ModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    version: int
    training_rows: int
    accuracy_percent: int
    macro_f1_percent: int
    labels: list[str]
    is_active: bool
    created_at: datetime


class ConfirmImportResponse(BaseModel):
    import_: ImportResponse = Field(alias="import", serialization_alias="import")
    job: JobResponse
    model_config = ConfigDict(populate_by_name=True)


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    colour: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class RuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category_id: UUID | None = None
    pattern: str | None = Field(default=None, min_length=2, max_length=200)
    priority: int | None = Field(default=None, ge=1, le=1000)
    is_active: bool | None = None


class ImportRowsPage(BaseModel):
    items: list[ImportRowResponse]
    total: int
    page: int
    page_size: int


class ImportRowCorrection(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    posted_on: date
    description: str = Field(min_length=1, max_length=500)
    amount_cents: int = Field(ge=-MAX_ABS_CENTS, le=MAX_ABS_CENTS)
    balance_cents: int | None = Field(default=None, ge=-MAX_ABS_CENTS, le=MAX_ABS_CENTS)
