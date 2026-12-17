from app.domain.categorisation import RuleCandidate, choose_rule


def test_rules_use_priority_and_explain_decision() -> None:
    rules=[RuleCandidate("1","Shopping","shop",priority=200),RuleCandidate("2","Groceries","woolworths",priority=10)]
    result=choose_rule("WOOLWORTHS SHOP SANDTON",rules)
    assert result and result.category_id=="2" and "woolworths" in result.explanation.lower()
def test_no_match_is_explicit() -> None: assert choose_rule("UNKNOWN",[]) is None
