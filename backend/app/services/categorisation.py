from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import Category, ModelVersion, Rule, Transaction
from app.domain.categorisation import RuleCandidate, choose_rule
from app.domain.cleaning import clean_description
from app.domain.system_rules import choose_system_rule
from app.ml.training import predict


async def categorise_transactions(db: AsyncSession, *, user_id: UUID, import_id: UUID | None = None) -> int:
    query = select(Transaction).where(Transaction.user_id == user_id)
    if import_id: query = query.where(Transaction.import_id == import_id)
    transactions = (await db.scalars(query)).all()
    rules = (await db.execute(select(Rule, Category).join(Category).where(Rule.user_id == user_id, Rule.is_active.is_(True)))).all()
    category_by_slug = {category.slug: category for category in (await db.scalars(select(Category).where(Category.user_id == user_id))).all()}
    candidates = [RuleCandidate(str(rule.category_id), category.name, rule.pattern, rule.match_type, rule.priority) for rule, category in rules]
    active_model = await db.scalar(
        select(ModelVersion).where(
            ModelVersion.user_id == user_id, ModelVersion.is_active.is_(True)
        )
    )
    changed = 0
    for transaction in transactions:
        cleaned = clean_description(transaction.raw_description)
        transaction.clean_description = cleaned.description
        decision = choose_rule(cleaned.description, candidates)
        if decision:
            transaction.category_id = UUID(decision.category_id); transaction.category_source=decision.source; transaction.confidence=decision.confidence_percent; transaction.category_explanation=decision.explanation; transaction.needs_review=False
        elif system_decision := choose_system_rule(cleaned.description):
            category = category_by_slug.get(system_decision.category_slug)
            if category:
                transaction.category_id = category.id
                transaction.category_source = "system_rule"
                transaction.confidence = 100
                transaction.category_explanation = system_decision.explanation
                transaction.needs_review = False
            else:
                transaction.category_source = "none"
                transaction.category_explanation = "A system rule matched, but its category is unavailable"
                transaction.needs_review = True
        elif active_model:
            model_path = get_settings().model_dir / active_model.file_name
            category_id, confidence = predict(model_path, cleaned.description)
            transaction.category_id = UUID(category_id)
            transaction.category_source = "model"
            transaction.confidence = confidence
            transaction.category_explanation = f"Learning model suggestion ({confidence}% confidence)"
            transaction.needs_review = confidence < 75
        else:
            transaction.category_source="none"; transaction.confidence=None; transaction.category_explanation="No matching user rule or trained model"; transaction.needs_review=True
        changed += 1
    await db.commit(); return changed
