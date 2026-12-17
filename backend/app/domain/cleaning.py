import re
from dataclasses import dataclass

REFERENCE_PATTERNS = (
    re.compile(r"\b\d{8,}\b"),
    re.compile(r"\bREF[: ]?[A-Z0-9-]{6,}\b", re.I),
)
CHANNEL_WORDS = re.compile(r"\b(POS|ECOM|DEBIT ORDER|CARD PURCHASE|ONLINE PAYMENT)\b", re.I)
WHITESPACE = re.compile(r"\s+")

@dataclass(frozen=True)
class CleanedDescription:
    description: str
    merchant_key: str


def clean_description(raw: str) -> CleanedDescription:
    text = raw.upper().strip()
    for pattern in REFERENCE_PATTERNS:
        text = pattern.sub(" ", text)
    text = CHANNEL_WORDS.sub(" ", text)
    text = re.sub(r"[^A-Z0-9&' .-]", " ", text)
    text = WHITESPACE.sub(" ", text).strip(" .-")
    merchant = re.sub(r"\b\d{1,4}\b", " ", text)
    merchant = WHITESPACE.sub(" ", merchant).strip()
    return CleanedDescription(description=text, merchant_key=merchant or text)
