import pytest

from app.services.imports import ColumnMapping, ImportError, decode_csv, parse_row, read_csv


def test_reads_semicolon_csv_and_parses_zar() -> None:
    headers, rows = read_csv("Date;Details;Amount\n2026-12-01;WOOLWORTHS;-R 123,45\n")
    assert headers == ["Date", "Details", "Amount"]
    parsed, error = parse_row(rows[0], ColumnMapping("Date", "Details", "Amount"))
    assert error is None and parsed["amount_cents"] == -12345
def test_bad_rows_have_stable_error_codes() -> None:
    parsed, error = parse_row({"Date":"bad", "Details":"Shop", "Amount":"12"}, ColumnMapping("Date","Details","Amount"))
    assert parsed == {} and error == "bad_date"
def test_binary_is_rejected() -> None:
    with pytest.raises(ImportError): decode_csv(b"abc\x00def")
