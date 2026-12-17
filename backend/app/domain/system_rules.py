"""Conservative built-in rules for common South African statement descriptions."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SystemDecision:
    category_slug: str
    matched_pattern: str
    explanation: str


_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("bank-fees", re.compile(r"\b(SERVICE FEE|BANK FEE|MONTHLY FEE|TRANSACTION FEE|CASH DEPOSIT FEE)\b", re.I), "Recognised a bank fee description"),
    ("income", re.compile(r"\b(SALARY|PAYROLL|WAGES)\b", re.I), "Recognised a salary or payroll deposit"),
    ("transfers", re.compile(r"\b(TRANSFER|TRF|INTERNAL TRANSFER)\b", re.I), "Recognised a transfer description"),
    ("transport", re.compile(r"\b(GAUTRAIN|UBER|BOLT|ENGEN|SHELL|SASOL|BP)\b", re.I), "Recognised a transport merchant"),
    ("groceries", re.compile(r"\b(WOOLWORTHS|CHECKERS|SHOPRITE|PICK N PAY|PNP|SPAR)\b", re.I), "Recognised a grocery merchant"),
)


def choose_system_rule(description: str) -> SystemDecision | None:
    for category_slug, pattern, explanation in _PATTERNS:
        match = pattern.search(description)
        if match:
            return SystemDecision(category_slug, match.group(0), explanation)
    return None
