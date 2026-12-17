from app.adapters.registry import detect_mapping
from app.services.imports import ColumnMapping, parse_row


def test_capitec_headers_detect_separate_money_columns()->None:
    detected=detect_mapping(["Date","Description","Money In","Money Out","Balance"]);assert detected and detected.adapter_id=="capitec-csv" and detected.debit=="Money Out"
def test_separate_debit_is_negative()->None:
    parsed,error=parse_row({"Date":"2026-12-01","Description":"SHOP","Debit":"123.45","Credit":""},ColumnMapping("Date","Description",debit="Debit",credit="Credit"));assert error is None and parsed["amount_cents"]==-12345
def test_separate_credit_is_positive()->None:
    parsed,error=parse_row({"Date":"2026-12-01","Description":"REFUND","Debit":"","Credit":"50.00"},ColumnMapping("Date","Description",debit="Debit",credit="Credit"));assert error is None and parsed["amount_cents"]==5000
