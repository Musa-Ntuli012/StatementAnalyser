import hashlib
from datetime import date


def transaction_fingerprint(account_id: str, posted_on: date, amount_cents: int, raw_description: str) -> str:
    canonical = "|".join((account_id, posted_on.isoformat(), str(amount_cents), " ".join(raw_description.upper().split())))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
