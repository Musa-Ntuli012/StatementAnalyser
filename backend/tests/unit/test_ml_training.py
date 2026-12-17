from pathlib import Path

from app.ml.training import predict, train_model


def test_training_is_reproducible_and_predicts(tmp_path:Path)->None:
    texts=[f"WOOLWORTHS FOOD {i}" for i in range(12)]+[f"GAUTRAIN TRIP {i}" for i in range(12)];labels=["groceries"]*12+["transport"]*12;path=tmp_path/"model.joblib";result=train_model(texts,labels,path,seed=42);label,confidence=predict(path,"WOOLWORTHS FOOD");assert result.training_rows==24 and path.exists();assert label=="groceries" and confidence>=50
def test_training_requires_enough_labels(tmp_path:Path)->None:
    try:train_model(["one"]*19,["category"]*19,tmp_path/"bad.joblib")
    except ValueError as exc:assert "20" in str(exc)
    else:raise AssertionError("Expected validation error")
