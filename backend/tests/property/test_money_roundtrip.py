from hypothesis import given
from hypothesis import strategies as st

from app.domain.money import format_zar, parse_zar_cents


@given(st.integers(min_value=-10**12, max_value=10**12))
def test_roundtrip(cents: int) -> None: assert parse_zar_cents(format_zar(cents)) == cents
