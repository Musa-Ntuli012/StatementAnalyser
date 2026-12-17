"""Reproducible local text categoriser. No user data leaves the machine."""
from dataclasses import dataclass
from pathlib import Path

import joblib  # type: ignore[import-untyped]
from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore[import-untyped]
from sklearn.linear_model import LogisticRegression  # type: ignore[import-untyped]
from sklearn.metrics import accuracy_score, f1_score  # type: ignore[import-untyped]
from sklearn.model_selection import train_test_split  # type: ignore[import-untyped]
from sklearn.pipeline import Pipeline  # type: ignore[import-untyped]


@dataclass(frozen=True)
class Evaluation:
    training_rows: int
    accuracy_percent: int
    macro_f1_percent: int
    labels: list[str]

def train_model(texts:list[str],labels:list[str],output:Path,*,seed:int=42)->Evaluation:
    if len(texts)!=len(labels) or len(texts)<20: raise ValueError("At least 20 labelled transactions are required")
    unique=sorted(set(labels))
    if len(unique)<2: raise ValueError("At least two categories are required")
    counts={label:labels.count(label) for label in unique}
    can_stratify=all(count>=2 for count in counts.values())
    x_train,x_test,y_train,y_test=train_test_split(texts,labels,test_size=.25,random_state=seed,stratify=labels if can_stratify else None)
    model=Pipeline([("tfidf",TfidfVectorizer(ngram_range=(1,2),min_df=1,sublinear_tf=True)),("classifier",LogisticRegression(max_iter=500,class_weight="balanced",random_state=seed))])
    model.fit(x_train,y_train);predictions=model.predict(x_test);output.parent.mkdir(parents=True,exist_ok=True);joblib.dump(model,output)
    return Evaluation(len(texts),round(float(accuracy_score(y_test,predictions))*100),round(float(f1_score(y_test,predictions,average="macro",zero_division=0))*100),unique)
def predict(model_path:Path,text:str)->tuple[str,int]:
    model=joblib.load(model_path);probabilities=model.predict_proba([text])[0];index=int(probabilities.argmax());return str(model.classes_[index]),round(float(probabilities[index])*100)
