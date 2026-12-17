from app.domain.system_rules import choose_system_rule


def test_bank_fee_is_explainable()->None:
    result=choose_system_rule("MONTHLY SERVICE FEE")
    assert result and result.category_slug=="bank-fees" and "fee" in result.explanation.lower()

def test_grocery_merchant_is_recognised()->None:
    result=choose_system_rule("CHECKERS HYPER SANDTON")
    assert result and result.category_slug=="groceries"

def test_unknown_description_is_not_forced()->None:
    assert choose_system_rule("SOME NEW MERCHANT") is None
