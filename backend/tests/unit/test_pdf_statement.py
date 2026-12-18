from app.adapters.pdf_statement import _coordinate_transactions, _lines_to_transactions


def test_standard_bank_debit_line() -> None:
    rows = _lines_to_transactions("01/12/2026 CHECKERS SANDTON 1 234,56 10 000,00", 1)
    assert len(rows) == 1 and rows[0].amount_cents == -123456 and rows[0].balance_cents == 1000000


def test_standard_bank_credit_marker() -> None:
    rows = _lines_to_transactions("25/12/2026 SALARY CREDIT 25 000,00 30 000,00", 1)
    assert rows[0].amount_cents == 2500000 and rows[0].confidence == "high"


def test_multiline_description_is_joined() -> None:
    text = "02/12/2026 CARD PURCHASE\nWOOLWORTHS ROSEBANK 200,00 9 800,00"
    rows = _lines_to_transactions(text, 2)
    assert rows[0].description == "CARD PURCHASE WOOLWORTHS ROSEBANK" and rows[0].page_number == 2


def test_ocr_rows_always_require_review() -> None:
    rows = _lines_to_transactions(
        "25/12/2026 SALARY CREDIT 25 000,00 30 000,00", 1, force_review=True
    )
    assert rows[0].confidence == "check"


def test_short_date_uses_statement_period_year() -> None:
    text = "Statement period 01/12/2025 to 31/12/2025\n02 Dec CARD PURCHASE 100,00 9 900,00"
    rows = _lines_to_transactions(text, 1)
    assert rows[0].posted_on == "2025-12-02"


def test_short_december_date_rolls_to_previous_year_for_january_statement() -> None:
    text = "Statement period 01/01/2026 to 31/01/2026\n30 Dec CARD PURCHASE 100,00 9 900,00"
    rows = _lines_to_transactions(text, 1)
    assert rows[0].posted_on == "2025-12-30"


def test_coordinate_columns_determine_debit_and_credit_direction() -> None:
    words = [
        {"text": "Date", "x0": 10, "x1": 40, "top": 10, "bottom": 20},
        {"text": "Description", "x0": 80, "x1": 150, "top": 10, "bottom": 20},
        {"text": "Payments", "x0": 300, "x1": 360, "top": 10, "bottom": 20},
        {"text": "Deposits", "x0": 400, "x1": 460, "top": 10, "bottom": 20},
        {"text": "Balance", "x0": 500, "x1": 560, "top": 10, "bottom": 20},
        {"text": "01/12/2026", "x0": 10, "x1": 70, "top": 30, "bottom": 40},
        {"text": "CHECKERS", "x0": 80, "x1": 150, "top": 30, "bottom": 40},
        {"text": "123.45", "x0": 305, "x1": 355, "top": 30, "bottom": 40},
        {"text": "1000.00", "x0": 505, "x1": 555, "top": 30, "bottom": 40},
        {"text": "02/12/2026", "x0": 10, "x1": 70, "top": 50, "bottom": 60},
        {"text": "REFUND", "x0": 80, "x1": 140, "top": 50, "bottom": 60},
        {"text": "50.00", "x0": 405, "x1": 455, "top": 50, "bottom": 60},
        {"text": "1050.00", "x0": 505, "x1": 555, "top": 50, "bottom": 60},
    ]
    rows = _coordinate_transactions(words, "Statement 01/12/2026 to 31/12/2026", 1)
    assert [row.amount_cents for row in rows] == [-12345, 5000]


def test_ocr_data_filters_noise_and_builds_word_positions() -> None:
    from app.adapters.pdf_statement import _words_from_ocr_data

    data = {
        "text": ["Payments", "", "noise"],
        "conf": ["95", "90", "10"],
        "left": [300, 0, 50],
        "top": [10, 0, 20],
        "width": [60, 0, 20],
        "height": [10, 0, 10],
    }
    words = _words_from_ocr_data(data)
    assert words == [{"text": "Payments", "x0": 300.0, "x1": 360.0, "top": 10.0, "bottom": 20.0}]


def test_balance_reconciliation_flips_an_incorrect_direction() -> None:
    from app.adapters.pdf_statement import PdfTransaction, _reconcile_balances

    rows = [
        PdfTransaction("2026-12-01", "OPENING", 0, 100000, 1, "high"),
        PdfTransaction("2026-12-02", "PAYMENT", 5000, 95000, 1, "check"),
    ]
    reconciled = _reconcile_balances(rows)
    assert reconciled[1].amount_cents == -5000 and reconciled[1].confidence == "check"


def test_balance_reconciliation_marks_unexplained_change_for_review() -> None:
    from app.adapters.pdf_statement import PdfTransaction, _reconcile_balances

    rows = [
        PdfTransaction("2026-12-01", "FIRST", -1000, 100000, 1, "high"),
        PdfTransaction("2026-12-02", "SECOND", -1000, 80000, 1, "high"),
    ]
    assert _reconcile_balances(rows)[1].confidence == "check"


def test_pdf_extraction_metadata_type() -> None:
    from app.adapters.pdf_statement import PdfExtraction, PdfTransaction

    extraction = PdfExtraction(
        [PdfTransaction("2026-12-01", "TEST", -100, 1000, 1, "check")], "generic-pdf", True
    )
    assert extraction.adapter_id == "generic-pdf" and extraction.used_ocr


def test_non_standard_pdf_rows_are_forced_to_review(monkeypatch) -> None:
    from contextlib import contextmanager

    from app.adapters import pdf_statement

    class Page:
        width = 600
        height = 800

        def extract_text(self, layout=True):
            return "01/12/2026 CARD PURCHASE 10.00 990.00"

        def extract_words(self):
            return []

    class Document:
        pages = [Page()]

    @contextmanager
    def fake_open(*args, **kwargs):
        yield Document()

    monkeypatch.setattr(pdf_statement.pdfplumber, "open", fake_open)
    result = pdf_statement.extract_pdf_statement(b"%PDF-fake")
    assert result.adapter_id == "generic-pdf"
    assert all(row.confidence == "check" for row in result.transactions)


def test_ocr_image_is_closed_when_tesseract_fails(monkeypatch) -> None:
    from contextlib import contextmanager

    import pytest

    from app.adapters import pdf_statement

    class Page:
        width = 600
        height = 800

        def extract_text(self, layout=True):
            return ""

    class Document:
        pages = [Page()]

    class Image:
        closed = False

        def close(self):
            self.closed = True

    image = Image()

    @contextmanager
    def fake_open(*args, **kwargs):
        yield Document()

    monkeypatch.setattr(pdf_statement.pdfplumber, "open", fake_open)
    monkeypatch.setattr(pdf_statement, "convert_from_bytes", lambda *args, **kwargs: [image])
    monkeypatch.setattr(
        pdf_statement.pytesseract,
        "image_to_string",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("ocr failed")),
    )
    with pytest.raises(pdf_statement.PdfStatementError, match="could not be read safely"):
        pdf_statement.extract_pdf_statement(b"%PDF-fake")
    assert image.closed


def test_ocr_data_reconstructs_lines() -> None:
    from app.adapters.pdf_statement import _text_from_ocr_data

    data = {
        "text": ["01", "Dec", "", "Coffee", "10.00"],
        "conf": [95, 95, -1, 95, 95],
        "block_num": [1] * 5,
        "par_num": [1] * 5,
        "line_num": [1, 1, 1, 2, 2],
    }
    assert _text_from_ocr_data(data) == "01 Dec\nCoffee 10.00"


def test_text_page_without_rows_falls_back_to_ocr(monkeypatch) -> None:
    from contextlib import contextmanager

    from app.adapters import pdf_statement

    class Page:
        width = 600
        height = 800

        def extract_text(self, layout=True):
            return "Standard Bank statement header with selectable text"

        def extract_words(self):
            return []

    class Document:
        pages = [Page()]

    class Image:
        closed = False

        def close(self):
            self.closed = True

    image = Image()

    @contextmanager
    def fake_open(*args, **kwargs):
        yield Document()

    data = {
        "text": ["01/12/2026", "CARD", "10.00", "990.00"],
        "conf": [95] * 4,
        "left": [10, 100, 300, 400],
        "top": [20] * 4,
        "width": [70, 40, 40, 50],
        "height": [10] * 4,
        "block_num": [1] * 4,
        "par_num": [1] * 4,
        "line_num": [1] * 4,
    }
    monkeypatch.setattr(pdf_statement.pdfplumber, "open", fake_open)
    monkeypatch.setattr(pdf_statement, "convert_from_bytes", lambda *args, **kwargs: [image])
    monkeypatch.setattr(pdf_statement.pytesseract, "image_to_data", lambda *args, **kwargs: data)
    result = pdf_statement.extract_pdf_statement(b"%PDF-fake")
    assert result.used_ocr and result.transactions[0].confidence == "check"
    assert image.closed


def test_ocr_text_reconstruction_excludes_low_confidence_noise() -> None:
    from app.adapters.pdf_statement import _text_from_ocr_data

    data = {
        "text": ["01/12/2026", "garbage", "CARD"],
        "conf": [95, 12, 90],
        "block_num": [1] * 3,
        "par_num": [1] * 3,
        "line_num": [1] * 3,
    }
    assert _text_from_ocr_data(data) == "01/12/2026 CARD"


def test_balance_reconciliation_does_not_flip_reverse_chronological_rows() -> None:
    from app.adapters.pdf_statement import PdfTransaction, _reconcile_balances

    rows = [
        PdfTransaction("2026-12-02", "NEWER", 5000, 95000, 1, "high"),
        PdfTransaction("2026-12-01", "OLDER", 5000, 100000, 1, "high"),
    ]
    reconciled = _reconcile_balances(rows)
    assert reconciled[1].amount_cents == 5000
    assert all(row.confidence == "check" for row in reconciled)


def test_incorrect_pdf_password_has_safe_specific_error(monkeypatch) -> None:
    import pytest
    from pdfminer.pdfdocument import PDFPasswordIncorrect

    from app.adapters import pdf_statement

    def reject_password(*args, **kwargs):
        raise PDFPasswordIncorrect

    monkeypatch.setattr(pdf_statement.pdfplumber, "open", reject_password)
    with pytest.raises(pdf_statement.PdfStatementError, match="password is missing or incorrect"):
        pdf_statement.extract_pdf_statement(b"%PDF-fake", password="wrong")  # noqa: S106
