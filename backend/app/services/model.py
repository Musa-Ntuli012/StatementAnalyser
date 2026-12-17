from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ModelVersion, Transaction
from app.ml.training import Evaluation, train_model


async def retrain(db:AsyncSession,*,user_id:UUID,model_dir:Path)->ModelVersion:
    rows=(await db.execute(select(Transaction.clean_description,Transaction.category_id).where(Transaction.user_id==user_id,Transaction.category_id.is_not(None),Transaction.category_source.in_(["user","user_rule","system_rule"])))).all()
    texts=[text for text,label in rows if text and label];labels=[str(label) for text,label in rows if text and label]
    next_version=int(await db.scalar(select(func.coalesce(func.max(ModelVersion.version),0)).where(ModelVersion.user_id==user_id)) or 0)+1
    file_name=f"{user_id}/model-v{next_version}.joblib";evaluation:Evaluation=train_model(texts,labels,model_dir/file_name)
    await db.execute(update(ModelVersion).where(ModelVersion.user_id==user_id).values(is_active=False))
    item=ModelVersion(user_id=user_id,version=next_version,file_name=file_name,training_rows=evaluation.training_rows,accuracy_percent=evaluation.accuracy_percent,macro_f1_percent=evaluation.macro_f1_percent,labels=evaluation.labels,is_active=True);db.add(item);await db.commit();await db.refresh(item);return item
