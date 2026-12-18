import pytest

from app.domain.money import MoneyParseError, format_zar, parse_zar_cents


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1 234,56", 123456),
        ("1,234.56", 123456),
        ("R1234.56", 123456),
        ("-R50.00", -5000),
        ("50.00-", -5000),
        ("(50.00)", -5000),
    ],
)
def test_supported_formats(raw: str, expected: int) -> None:
    assert parse_zar_cents(raw) == expected


def test_format() -> None:
    assert format_zar(-123456) == "-R1 234,56"


def test_rejects_junk() -> None:
    with pytest.raises(MoneyParseError):
        parse_zar_cents("12xyz")


def test_rejects_amount_outside_database_range() -> None:
    import pytest

    from app.domain.money import MoneyParseError, parse_zar_cents

    with pytest.raises(MoneyParseError, match="supported range"):
        parse_zar_cents("999999999999999999.00")
