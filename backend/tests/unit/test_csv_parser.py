from app.domain.csv_parser import parse_generic_csv


def test_parser_reports_row_errors() -> None:
    rows = parse_generic_csv(b"Date,Description,Amount\n2026-12-01,Shop,-12.50\nbad,Taxi,20\n", date_column="Date", description_column="Description", amount_column="Amount")
    assert rows[0].amount_cents == -1250 and rows[0].error_code is None
    assert rows[1].error_code == "bad_date"
