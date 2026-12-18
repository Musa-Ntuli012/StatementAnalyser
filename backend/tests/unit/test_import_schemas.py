from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api.schemas import ImportPreviewResponse, ImportResponse, ImportRowCorrection
from app.domain.money import MAX_ABS_CENTS


def test_import_row_correction_rejects_database_overflow() -> None:
    with pytest.raises(ValidationError):
        ImportRowCorrection(
            posted_on=date(2026, 12, 17),
            description="Invalid oversized transaction",
            amount_cents=MAX_ABS_CENTS + 1,
        )


def test_import_preview_defaults_to_no_ocr() -> None:
    response = ImportPreviewResponse(
        import_=ImportResponse(
            id=uuid4(),
            account_id=uuid4(),
            file_name="statement.csv",
            adapter_id="generic",
            status="previewed",
            row_count=0,
            new_count=0,
            duplicate_count=0,
            error_count=0,
            confirmed_at=None,
        ),
        sample_rows=[],
    )
    assert response.ocr_used is False
    assert response.warning_count == 0


def test_import_row_correction_rejects_blank_description() -> None:
    with pytest.raises(ValidationError):
        ImportRowCorrection(
            posted_on=date(2026, 12, 17),
            description="   ",
            amount_cents=100,
        )


def test_import_row_correction_normalises_description_whitespace() -> None:
    correction = ImportRowCorrection(
        posted_on=date(2026, 12, 17),
        description="  Coffee Shop  ",
        amount_cents=-4500,
    )
    assert correction.description == "Coffee Shop"
