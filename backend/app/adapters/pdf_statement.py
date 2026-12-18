"""Local PDF and OCR extraction for South African statement transactions."""

import re
from dataclasses import dataclass, replace
from datetime import datetime
from io import BytesIO

import pdfplumber
import pytesseract  # type: ignore[import-untyped]
from pdf2image import convert_from_bytes
from pdfminer.pdfdocument import PDFPasswordIncorrect

from app.domain.money import MoneyParseError, parse_zar_cents

DATE_PATTERN = re.compile(
    r"^(\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{1,2}\s+[A-Za-z]{3}(?:\s+\d{4})?)\b"
)
MONEY_PATTERN = re.compile(
    r"(?<!\w)(?:R\s*)?\(?-?(?:\d{1,3}(?:[ ,]\d{3})+\.\d{2}|\d{1,3}(?:[ .]\d{3})+,\d{2}|\d+[,.]\d{2})\)?-?(?!\w)"
)
DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%d %b %Y")
OCR_MIN_CONFIDENCE = 40.0
FULL_DATE_SEARCH = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+[A-Za-z]{3}\s+\d{4})\b"
)


class PdfStatementError(ValueError):
    pass


@dataclass(frozen=True)
class PdfTransaction:
    posted_on: str
    description: str
    amount_cents: int
    balance_cents: int | None
    page_number: int
    confidence: str


@dataclass(frozen=True)
class PdfExtraction:
    transactions: list[PdfTransaction]
    adapter_id: str
    used_ocr: bool


def _date(raw: str, statement_end: datetime | None = None) -> str:
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(raw, date_format).date().isoformat()
        except ValueError:
            continue
    if statement_end:
        try:
            if "/" in raw or "-" in raw:
                day_text, month_text = re.split(r"[/-]", raw)
                day, month = int(day_text), int(month_text)
            else:
                day_text, month_text = raw.split()
                day = int(day_text)
                month = datetime.strptime(f"{month_text} 2000", "%b %Y").month
            year = statement_end.year - 1 if month > statement_end.month + 1 else statement_end.year
            return datetime(year, month, day).date().isoformat()
        except (ValueError, TypeError):
            pass
    raise PdfStatementError(f"Unsupported transaction date: {raw}")


def _parse_transaction_line(
    line: str, page_number: int, statement_end: datetime | None = None
) -> PdfTransaction | None:
    date_match = DATE_PATTERN.match(line.strip())
    if not date_match:
        return None
    amounts = list(MONEY_PATTERN.finditer(line))
    if len(amounts) < 2:
        return None
    date_raw = date_match.group(1)
    description = line[date_match.end() : amounts[0].start()].strip(" |")
    if not description:
        return None
    try:
        values = [parse_zar_cents(match.group(0)) for match in amounts]
    except MoneyParseError:
        return None
    balance = values[-1]
    transaction_values = values[:-1]
    confidence = "high"
    if len(transaction_values) == 1:
        amount = transaction_values[0]
        if amount > 0 and not re.search(
            r"\b(CR|CREDIT|DEPOSIT|SALARY|REFUND)\b", description, re.I
        ):
            amount = -amount
            confidence = "check"
    else:
        debit, credit = abs(transaction_values[0]), abs(transaction_values[1])
        if debit and not credit:
            amount = -debit
        elif credit and not debit:
            amount = credit
        else:
            return None
    return PdfTransaction(
        _date(date_raw, statement_end), description, amount, balance, page_number, confidence
    )


def _lines_to_transactions(
    text: str, page_number: int, *, force_review: bool = False
) -> list[PdfTransaction]:
    full_dates = []
    for match in FULL_DATE_SEARCH.findall(text):
        try:
            full_dates.append(datetime.fromisoformat(_date(match)))
        except PdfStatementError:
            continue
    statement_end = max(full_dates) if full_dates else None
    physical_lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    logical_lines: list[str] = []
    current = ""
    for line in physical_lines:
        if DATE_PATTERN.match(line):
            if current:
                logical_lines.append(current)
            current = line
        elif current:
            current = f"{current} {line}"
    if current:
        logical_lines.append(current)
    transactions = [
        transaction
        for line in logical_lines
        if (transaction := _parse_transaction_line(line, page_number, statement_end))
    ]
    return (
        [replace(transaction, confidence="check") for transaction in transactions]
        if force_review
        else transactions
    )


def _reconcile_balances(transactions: list[PdfTransaction]) -> list[PdfTransaction]:
    if len(transactions) < 2:
        return transactions
    dates = [datetime.fromisoformat(transaction.posted_on).date() for transaction in transactions]
    if any(current < previous for previous, current in zip(dates, dates[1:], strict=False)):
        return [replace(transaction, confidence="check") for transaction in transactions]
    reconciled = [transactions[0]]
    for transaction in transactions[1:]:
        previous = reconciled[-1]
        if transaction.balance_cents is None or previous.balance_cents is None:
            reconciled.append(replace(transaction, confidence="check"))
            continue
        balance_change = transaction.balance_cents - previous.balance_cents
        if abs(balance_change - transaction.amount_cents) <= 1:
            reconciled.append(transaction)
        elif abs(balance_change + transaction.amount_cents) <= 1:
            reconciled.append(
                replace(transaction, amount_cents=-transaction.amount_cents, confidence="check")
            )
        else:
            reconciled.append(replace(transaction, confidence="check"))
    return reconciled


def _ocr_page(
    content: bytes, page_number: int, password: str | None
) -> tuple[list[PdfTransaction], str]:
    images = convert_from_bytes(
        content,
        first_page=page_number,
        last_page=page_number,
        dpi=250,
        fmt="png",
        thread_count=1,
        userpw=password or "",
    )
    if not images:
        return [], ""
    try:
        ocr_data = pytesseract.image_to_data(
            images[0], lang="eng", output_type=pytesseract.Output.DICT, timeout=30, config="--psm 6"
        )
        text = _text_from_ocr_data(ocr_data)
        transactions = _coordinate_transactions(_words_from_ocr_data(ocr_data), text, page_number)
        if not transactions:
            transactions = _lines_to_transactions(text, page_number, force_review=True)
        return [replace(transaction, confidence="check") for transaction in transactions], text
    finally:
        for image in images:
            image.close()


def extract_pdf_statement(
    content: bytes, *, password: str | None = None, max_pages: int = 30
) -> PdfExtraction:
    if not content.startswith(b"%PDF-"):
        raise PdfStatementError("The selected file is not a valid PDF")
    try:
        with pdfplumber.open(BytesIO(content), password=password) as document:
            if len(document.pages) > max_pages:
                raise PdfStatementError(f"PDF statements are limited to {max_pages} pages")
            results: list[PdfTransaction] = []
            extracted_text: list[str] = []
            ocr_pages = 0
            for index, page in enumerate(document.pages, start=1):
                if float(page.width) * float(page.height) > 2_000_000:
                    raise PdfStatementError("A PDF page is too large to process safely")
                text = page.extract_text(layout=True) or ""
                used_ocr = len(text.strip()) < 20
                if used_ocr:
                    ocr_pages += 1
                    if ocr_pages > 10:
                        raise PdfStatementError(
                            "Scanned PDF statements are limited to 10 OCR pages"
                        )
                if used_ocr:
                    page_results, text = _ocr_page(content, index, password)
                else:
                    page_results = _coordinate_transactions(page.extract_words(), text, index)
                    if not page_results:
                        page_results = _lines_to_transactions(text, index)
                    if not page_results:
                        ocr_pages += 1
                        if ocr_pages > 10:
                            raise PdfStatementError(
                                "Scanned PDF statements are limited to 10 OCR pages"
                            )
                        page_results, ocr_text = _ocr_page(content, index, password)
                        text = f"{text}\n{ocr_text}"
                results.extend(page_results)
                extracted_text.append(text)
    except PdfStatementError:
        raise
    except PDFPasswordIncorrect as exc:
        raise PdfStatementError("The PDF password is missing or incorrect") from exc
    except Exception as exc:
        raise PdfStatementError("The PDF could not be read safely") from exc
    if not results:
        raise PdfStatementError(
            "No transactions were recognised. Check that this is a supported bank statement"
        )
    document_text = " ".join(extracted_text).casefold()
    is_standard_bank = any(
        marker in document_text for marker in ("standard bank", "standardbank", "sbsa", "mymobiz")
    )
    reconciled = _reconcile_balances(results)
    if not is_standard_bank:
        reconciled = [replace(transaction, confidence="check") for transaction in reconciled]
    return PdfExtraction(
        reconciled, "standard-bank-pdf" if is_standard_bank else "generic-pdf", ocr_pages > 0
    )


def extract_pdf_transactions(
    content: bytes, *, password: str | None = None, max_pages: int = 30
) -> list[PdfTransaction]:
    return extract_pdf_statement(content, password=password, max_pages=max_pages).transactions


DEBIT_HEADERS = {"payments", "payment", "debits", "debit", "withdrawals", "withdrawal"}
CREDIT_HEADERS = {"deposits", "deposit", "credits", "credit"}
BALANCE_HEADERS = {"balance", "balances"}


def _number(value: object) -> float:
    return float(str(value))


def _group_words(
    words: list[dict[str, object]], tolerance: float = 3.0
) -> list[list[dict[str, object]]]:
    rows: list[list[dict[str, object]]] = []
    for word in sorted(words, key=lambda item: (_number(item["top"]), _number(item["x0"]))):
        top = _number(word["top"])
        if not rows or abs(_number(rows[-1][0]["top"]) - top) > tolerance:
            rows.append([word])
        else:
            rows[-1].append(word)
    return [sorted(row, key=lambda item: _number(item["x0"])) for row in rows]


def _column_positions(
    rows: list[list[dict[str, object]]],
) -> tuple[float | None, float | None, float | None, float]:
    debit = credit = balance = None
    header_bottom = 0.0
    for row in rows:
        texts = {str(word["text"]).casefold().strip(":"): word for word in row}
        found = False
        for label, word in texts.items():
            centre = (_number(word["x0"]) + _number(word["x1"])) / 2
            if label in DEBIT_HEADERS:
                debit, found = centre, True
            elif label in CREDIT_HEADERS:
                credit, found = centre, True
            elif label in BALANCE_HEADERS:
                balance, found = centre, True
        if found:
            header_bottom = max(_number(word["bottom"]) for word in row)
            if balance is not None and (debit is not None or credit is not None):
                break
    return debit, credit, balance, header_bottom


def _word_amount(word: dict[str, object]) -> int | None:
    text = str(word["text"]).strip()
    if not MONEY_PATTERN.fullmatch(text):
        return None
    try:
        return parse_zar_cents(text)
    except MoneyParseError:
        return None


def _text_from_ocr_data(data: dict[str, list[object]]) -> str:
    lines: list[str] = []
    current_key: tuple[str, str, str] | None = None
    current_words: list[str] = []
    texts = data.get("text", [])
    count = len(texts)
    blocks = data.get("block_num", [0] * count)
    paragraphs = data.get("par_num", [0] * count)
    line_numbers = data.get("line_num", [0] * count)
    confidences = data.get("conf", ["-1"] * count)
    for index, value in enumerate(texts):
        text = str(value).strip()
        try:
            confidence = float(str(confidences[index]))
        except (ValueError, TypeError):
            confidence = -1
        if not text or confidence < OCR_MIN_CONFIDENCE:
            continue
        key = (str(blocks[index]), str(paragraphs[index]), str(line_numbers[index]))
        if current_key is not None and key != current_key:
            lines.append(" ".join(current_words))
            current_words = []
        current_key = key
        current_words.append(text)
    if current_words:
        lines.append(" ".join(current_words))
    return "\n".join(lines)


def _words_from_ocr_data(data: dict[str, list[object]]) -> list[dict[str, object]]:
    words: list[dict[str, object]] = []
    count = len(data.get("text", []))
    for index in range(count):
        text = str(data["text"][index]).strip()
        try:
            confidence = float(str(data.get("conf", ["-1"] * count)[index]))
        except ValueError:
            confidence = -1
        if not text or confidence < OCR_MIN_CONFIDENCE:
            continue
        left = _number(data["left"][index])
        top = _number(data["top"][index])
        width = _number(data["width"][index])
        height = _number(data["height"][index])
        words.append(
            {"text": text, "x0": left, "x1": left + width, "top": top, "bottom": top + height}
        )
    return words


def _coordinate_transactions(
    words: list[dict[str, object]], text: str, page_number: int
) -> list[PdfTransaction]:
    rows = _group_words(words)
    debit_x, credit_x, balance_x, header_bottom = _column_positions(rows)
    if balance_x is None or (debit_x is None and credit_x is None):
        return []
    full_dates: list[datetime] = []
    for match in FULL_DATE_SEARCH.findall(text):
        try:
            full_dates.append(datetime.fromisoformat(_date(match)))
        except PdfStatementError:
            continue
    statement_end = max(full_dates) if full_dates else None
    results: list[PdfTransaction] = []
    for row in rows:
        if _number(row[0]["top"]) <= header_bottom:
            continue
        line = " ".join(str(word["text"]) for word in row)
        date_match = DATE_PATTERN.match(line)
        if not date_match:
            continue
        amounts = [(word, amount) for word in row if (amount := _word_amount(word)) is not None]
        if len(amounts) < 2:
            continue
        assignments: dict[str, int] = {}
        columns = {"debit": debit_x, "credit": credit_x, "balance": balance_x}
        for word, amount in amounts:
            centre = (_number(word["x0"]) + _number(word["x1"])) / 2
            available = {
                name: position for name, position in columns.items() if position is not None
            }
            nearest = min(available, key=lambda name: abs(centre - _number(available[name])))
            assignments[nearest] = amount
        if "balance" not in assignments:
            continue
        debit = abs(assignments.get("debit", 0))
        credit = abs(assignments.get("credit", 0))
        if bool(debit) == bool(credit):
            continue
        first_amount_x = min(_number(word["x0"]) for word, _ in amounts)
        description_words = [
            str(word["text"]) for word in row if _number(word["x0"]) < first_amount_x
        ]
        description_line = " ".join(description_words)
        description = description_line[date_match.end() :].strip(" |")
        if not description:
            continue
        results.append(
            PdfTransaction(
                _date(date_match.group(1), statement_end),
                description,
                credit if credit else -debit,
                assignments["balance"],
                page_number,
                "high",
            )
        )
    return results
