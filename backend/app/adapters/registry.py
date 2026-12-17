"""Header-only bank format detection; statement values are never inspected for telemetry."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DetectedMapping:
    adapter_id:str;date:str;description:str;amount:str|None=None;debit:str|None=None;credit:str|None=None;balance:str|None=None;date_format:str="%Y-%m-%d"
_FORMATS=(DetectedMapping("generic-standard","Date","Description",amount="Amount",balance="Balance"),DetectedMapping("capitec-csv","Date","Description",debit="Money Out",credit="Money In",balance="Balance"))
def detect_mapping(headers:list[str])->DetectedMapping|None:
    available={header.casefold():header for header in headers}
    for candidate in _FORMATS:
        needed=[candidate.date,candidate.description]+([candidate.amount] if candidate.amount else [name for name in (candidate.debit,candidate.credit) if name])
        if all(name and name.casefold() in available for name in needed):
            return DetectedMapping(candidate.adapter_id,available[candidate.date.casefold()],available[candidate.description.casefold()],available[candidate.amount.casefold()] if candidate.amount else None,available[candidate.debit.casefold()] if candidate.debit else None,available[candidate.credit.casefold()] if candidate.credit else None,available[candidate.balance.casefold()] if candidate.balance and candidate.balance.casefold() in available else None,candidate.date_format)
    return None
