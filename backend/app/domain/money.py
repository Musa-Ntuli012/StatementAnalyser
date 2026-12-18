"""Exact parsing and formatting of South African Rand amounts."""
import re
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

MAX_ABS_CENTS = 9_000_000_000_000_000_000


class MoneyParseError(ValueError):
    pass

def parse_zar_cents(raw: str) -> int:
    value = raw.strip().replace("\u00a0", " ")
    if not value:
        raise MoneyParseError("Amount is empty")
    is_negative = value.startswith("(") and value.endswith(")") or value.endswith("-")
    value = value.strip("()").removesuffix("-").strip()
    value = re.sub(r"(?i)\bZAR\b|R", "", value).strip().replace(" ", "")
    if value.startswith("-"):
        is_negative = True
        value = value[1:]
    if not value or not re.fullmatch(r"[0-9.,]+", value):
        raise MoneyParseError("Unsupported amount format")
    if "," in value and "." in value:
        decimal_mark = "," if value.rfind(",") > value.rfind(".") else "."
    elif "," in value:
        decimal_mark = "," if len(value.rsplit(",", 1)[1]) <= 2 else "."
    else:
        decimal_mark = "."
    thousands_mark = "." if decimal_mark == "," else ","
    normalised = value.replace(thousands_mark, "").replace(decimal_mark, ".")
    try:
        cents = int((Decimal(normalised) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    except (InvalidOperation, ValueError) as exc:
        raise MoneyParseError("Invalid amount") from exc
    if abs(cents) > MAX_ABS_CENTS:
        raise MoneyParseError("Amount is outside the supported range")
    return -abs(cents) if is_negative else cents

def format_zar(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    amount = Decimal(abs(cents)) / 100
    whole, fraction = f"{amount:.2f}".split(".")
    groups: list[str] = []
    while whole:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    return f"{sign}R{' '.join(groups)},{fraction}"
