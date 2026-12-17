"""Pure, explainable category rule matching."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RuleCandidate:
    category_id: str
    category_name: str
    pattern: str
    match_type: str = "contains"
    priority: int = 100

@dataclass(frozen=True)
class CategoryDecision:
    category_id: str
    source: str
    confidence_percent: int
    explanation: str

def choose_rule(description: str, rules: list[RuleCandidate]) -> CategoryDecision | None:
    text = description.casefold()
    for rule in sorted(rules, key=lambda item: item.priority):
        pattern = rule.pattern.casefold()
        matched = pattern in text if rule.match_type == "contains" else bool(re.search(rule.pattern, description, re.I))
        if matched:
            return CategoryDecision(rule.category_id, "user_rule", 100, f"Matched rule: {rule.pattern} → {rule.category_name}")
    return None
