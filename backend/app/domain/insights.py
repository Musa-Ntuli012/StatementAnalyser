"""Pure financial insight calculations. All money remains integer cents."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median


@dataclass(frozen=True)
class InsightTransaction:
    id: str
    posted_on: date
    amount_cents: int
    merchant: str
    category: str | None = None

@dataclass(frozen=True)
class RecurringInsight:
    merchant: str
    typical_amount_cents: int
    frequency_days: int
    next_expected_on: date
    occurrence_count: int
    price_change_percent: int | None
    explanation: str

@dataclass(frozen=True)
class AnomalyInsight:
    transaction_id: str
    amount_cents: int
    merchant: str
    severity: str
    explanation: str


def monthly_totals(items: list[InsightTransaction]) -> dict[str, int]:
    money_in = sum(item.amount_cents for item in items if item.amount_cents > 0 and item.category != "transfers")
    money_out = -sum(item.amount_cents for item in items if item.amount_cents < 0 and item.category != "transfers")
    fees = -sum(item.amount_cents for item in items if item.amount_cents < 0 and item.category == "bank-fees")
    return {"money_in_cents": money_in, "money_out_cents": money_out, "net_cents": money_in - money_out, "fees_cents": fees}


def category_breakdown(items: list[InsightTransaction]) -> list[dict[str, int | str]]:
    totals: dict[str, int] = defaultdict(int)
    for item in items:
        if item.amount_cents < 0 and item.category != "transfers": totals[item.category or "uncategorised"] += -item.amount_cents
    return [{"category": name, "amount_cents": amount} for name, amount in sorted(totals.items(), key=lambda pair: pair[1], reverse=True)]


def detect_recurring(items: list[InsightTransaction]) -> list[RecurringInsight]:
    groups: dict[str, list[InsightTransaction]] = defaultdict(list)
    for item in items:
        if item.amount_cents < 0 and item.merchant: groups[item.merchant].append(item)
    results: list[RecurringInsight] = []
    for merchant, occurrences in groups.items():
        occurrences.sort(key=lambda item: item.posted_on)
        if len(occurrences) < 3: continue
        gaps = [(right.posted_on-left.posted_on).days for left,right in zip(occurrences,occurrences[1:], strict=False)]
        typical_gap = round(median(gaps))
        if not 20 <= typical_gap <= 40 or any(abs(gap-typical_gap)>7 for gap in gaps): continue
        amounts = [-item.amount_cents for item in occurrences]
        typical_amount = round(median(amounts))
        if typical_amount == 0 or max(abs(amount-typical_amount) for amount in amounts) / typical_amount > 0.20: continue
        change = round((amounts[-1]-amounts[-2])*100/amounts[-2]) if amounts[-2] else None
        results.append(RecurringInsight(merchant,typical_amount,typical_gap,occurrences[-1].posted_on+timedelta(days=typical_gap),len(occurrences),change if change and abs(change)>=5 else None,f"{len(occurrences)} similar payments, usually every {typical_gap} days"))
    return sorted(results,key=lambda item:item.next_expected_on)


def detect_anomalies(items: list[InsightTransaction]) -> list[AnomalyInsight]:
    groups: dict[str,list[InsightTransaction]]=defaultdict(list)
    for item in items:
        if item.amount_cents<0 and item.merchant: groups[item.merchant].append(item)
    results=[]
    for merchant, occurrences in groups.items():
        if len(occurrences)<3: continue
        occurrences.sort(key=lambda item: item.posted_on)
        historical=occurrences[:-1]; latest=occurrences[-1]
        baseline=round(median([-item.amount_cents for item in historical])); amount=-latest.amount_cents
        if baseline>0 and amount>=baseline*2 and amount-baseline>=5000:
            ratio=round(amount*100/baseline)
            results.append(AnomalyInsight(latest.id,latest.amount_cents,merchant,"high",f"This charge is {ratio}% of the usual {merchant} amount"))
    return sorted(results,key=lambda item:abs(item.amount_cents),reverse=True)
