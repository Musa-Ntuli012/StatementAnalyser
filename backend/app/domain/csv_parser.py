import csv
import io
from dataclasses import dataclass
from datetime import datetime

from app.domain.money import MoneyParseError, parse_zar_cents


@dataclass(frozen=True)
class ParsedRow:
    row_number: int
    posted_on: str | None
    amount_cents: int | None
    description: str | None
    error_code: str | None = None

def parse_generic_csv(content: bytes, *, date_column: str, description_column: str, amount_column: str) -> list[ParsedRow]:
    if b"\x00" in content:
        raise ValueError("Binary files are not accepted")
    text = content.decode("utf-8-sig")
    dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    required = {date_column, description_column, amount_column}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise ValueError("Required columns are missing")
    result: list[ParsedRow] = []
    for line, row in enumerate(reader, start=2):
        try:
            posted = datetime.strptime(row[date_column].strip(), "%Y-%m-%d").date().isoformat()
        except (ValueError, AttributeError):
            result.append(ParsedRow(line, None, None, row.get(description_column), "bad_date")); continue
        try:
            cents = parse_zar_cents(row[amount_column])
        except (MoneyParseError, TypeError):
            result.append(ParsedRow(line, posted, None, row.get(description_column), "bad_amount")); continue
        description = (row.get(description_column) or "").strip()
        if not description:
            result.append(ParsedRow(line, posted, cents, None, "missing_description")); continue
        result.append(ParsedRow(line, posted, cents, description))
    return result
