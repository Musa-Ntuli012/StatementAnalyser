from app.domain.cleaning import clean_description


def test_cleaning_is_deterministic_and_removes_reference() -> None:
    result = clean_description("POS Woolworths 1234 REF:ABCDEF99")
    assert result.description == "WOOLWORTHS 1234"
    assert result.merchant_key == "WOOLWORTHS"
