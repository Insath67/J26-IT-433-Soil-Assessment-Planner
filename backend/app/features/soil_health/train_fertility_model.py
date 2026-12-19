
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.base import clone
from sklearn.ensemble import (
    RandomForestClassifier,
    GradientBoostingClassifier,
    VotingClassifier,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.utils.class_weight import compute_sample_weight
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay,
)

from xgboost import XGBClassifier


# ==========================================
# 1. Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data" / "processed"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports" / "fertility"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = ["N", "P", "K", "pH"]
TARGET = "Output"
CLASSES = [0, 1, 2]
RANDOM_STATE = 42


# ==========================================
# 2. Load processed datasets
# ==========================================

train_df = pd.read_csv(
    DATA_DIR / "fertility_train.csv"
)

test_df = pd.read_csv(
    DATA_DIR / "fertility_test.csv"
)

X_train = train_df[FEATURES]
y_train = train_df[TARGET].astype(int)

X_test = test_df[FEATURES]
y_test = test_df[TARGET].astype(int)

if set(y_train.unique()) != set(CLASSES):
    raise ValueError(
        "Training dataset must contain classes 0, 1 and 2."
    )

if y_train.value_counts().min() < 5:
    raise ValueError(
        "Insufficient minority-class records for 5-fold CV."
    )

print("\n" + "=" * 55)
print("SOIL FERTILITY MODEL TRAINING")
print("=" * 55)

print("Training records:", len(X_train))
print("Testing records:", len(X_test))
print("Features:", FEATURES)

print("\nTraining class distribution:")
print(y_train.value_counts().sort_index())


# ==========================================
# 3. Define machine learning models
# ==========================================

rf = RandomForestClassifier(
    n_estimators=300,
    max_depth=12,
    min_samples_leaf=2,
    random_state=RANDOM_STATE,
    n_jobs=-1,
)

gb = GradientBoostingClassifier(
    n_estimators=150,
    learning_rate=0.05,
    max_depth=3,
    random_state=RANDOM_STATE,
)

xgb = XGBClassifier(
    n_estimators=200,
    max_depth=4,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    objective="multi:softprob",
    num_class=3,
    eval_metric="mlogloss",
    random_state=RANDOM_STATE,
    n_jobs=2,
)

ensemble = VotingClassifier(
    estimators=[
        ("rf", rf),
        ("gb", gb),
        ("xgb", xgb),
    ],
    voting="soft",
)

models = {
    "Random Forest": rf,
    "Gradient Boosting": gb,
    "XGBoost": xgb,
    "Voting Ensemble": ensemble,
}


# ==========================================
# 4. Evaluation function
# ==========================================

def evaluate(y_true, y_pred):

    return {
        "accuracy": float(
            accuracy_score(y_true, y_pred)
        ),
        "precision": float(
            precision_score(
                y_true,
                y_pred,
                labels=CLASSES,
                average="macro",
                zero_division=0,
            )
        ),
        "recall": float(
            recall_score(
                y_true,
                y_pred,
                labels=CLASSES,
                average="macro",
                zero_division=0,
            )
        ),
        "f1_score": float(
            f1_score(
                y_true,
                y_pred,
                labels=CLASSES,
                average="macro",
                zero_division=0,
            )
        ),
    }


# ==========================================
# 5. Stratified cross-validation
# ==========================================

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=RANDOM_STATE,
)

results = []

for name, model in models.items():

    print("\nTraining:", name)

    fold_results = []

    for fold, (train_idx, val_idx) in enumerate(
        cv.split(X_train, y_train),
        start=1,
    ):

        X_fold_train = X_train.iloc[train_idx]
        y_fold_train = y_train.iloc[train_idx]

        X_fold_val = X_train.iloc[val_idx]
        y_fold_val = y_train.iloc[val_idx]

        # Handle class imbalance using training
        # fold labels only.
        weights = compute_sample_weight(
            class_weight="balanced",
            y=y_fold_train,
        )

        fold_model = clone(model)

        fold_model.fit(
            X_fold_train,
            y_fold_train,
            sample_weight=weights,
        )

        predictions = fold_model.predict(
            X_fold_val
        )

        metrics = evaluate(
            y_fold_val,
            predictions,
        )

        fold_results.append(metrics)

        print(
            f"Fold {fold}: "
            f"Macro F1 = {metrics['f1_score']:.4f}"
        )

    result = {"model": name}

    for metric in [
        "accuracy",
        "precision",
        "recall",
        "f1_score",
    ]:

        values = [
            fold[metric]
            for fold in fold_results
        ]

        result[metric] = float(
            np.mean(values)
        )

        result[f"{metric}_std"] = float(
            np.std(values)
        )

    results.append(result)


# ==========================================
# 6. Compare models
# ==========================================

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    "f1_score",
    ascending=False,
).reset_index(drop=True)

print("\n" + "=" * 55)
print("MODEL COMPARISON - CROSS VALIDATION")
print("=" * 55)

print(
    results_df[
        [
            "model",
            "accuracy",
            "precision",
            "recall",
            "f1_score",
        ]
    ].round(4).to_string(index=False)
)

results_df.to_csv(
    REPORT_DIR / "model_comparison.csv",
    index=False,
)


# ==========================================
# 7. Select best model
# ==========================================

best_model_name = results_df.iloc[0]["model"]

best_model = clone(
    models[best_model_name]
)

print("\nBest model:", best_model_name)

final_weights = compute_sample_weight(
    class_weight="balanced",
    y=y_train,
)

best_model.fit(
    X_train,
    y_train,
    sample_weight=final_weights,
)


# ==========================================
# 8. Final independent testing
# ==========================================

test_predictions = best_model.predict(X_test)

test_metrics = evaluate(
    y_test,
    test_predictions,
)

print("\n" + "=" * 55)
print("FINAL TEST RESULTS")
print("=" * 55)

for metric, value in test_metrics.items():
    print(f"{metric}: {value:.4f}")

report = classification_report(
    y_test,
    test_predictions,
    labels=CLASSES,
    output_dict=True,
    zero_division=0,
)

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        test_predictions,
        labels=CLASSES,
        zero_division=0,
    )
)


# ==========================================
# 9. Save confusion matrix
# ==========================================

cm = confusion_matrix(
    y_test,
    test_predictions,
    labels=CLASSES,
)

fig, ax = plt.subplots(figsize=(7, 6))

display = ConfusionMatrixDisplay(
    confusion_matrix=cm,
    display_labels=CLASSES,
)

display.plot(
    ax=ax,
    cmap="Greens",
    colorbar=False,
)

ax.set_title(
    f"Confusion Matrix - {best_model_name}"
)

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "confusion_matrix.png",
    dpi=300,
)

plt.close(fig)


# ==========================================
# 10. Save model comparison graph
# ==========================================

fig, ax = plt.subplots(figsize=(11, 6))

results_df.set_index("model")[
    [
        "accuracy",
        "precision",
        "recall",
        "f1_score",
    ]
].plot(
    kind="bar",
    ax=ax,
)

ax.set_title(
    "Soil Fertility ML Model Comparison"
)

ax.set_ylabel("Cross-validation score")
ax.set_ylim(0, 1.05)

plt.xticks(
    rotation=15,
    ha="right",
)

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "model_comparison.png",
    dpi=300,
)

plt.close(fig)


# ==========================================
# 11. Save trained model
# ==========================================

joblib.dump(
    best_model,
    MODEL_DIR / "fertility_model.joblib",
)

metadata = {
    "model_name": best_model_name,
    "features": FEATURES,
    "classes": CLASSES,
    "class_mapping_verified": False,
    "training_records": len(X_train),
    "testing_records": len(X_test),
    "selection_metric": "macro_f1",
    "cross_validation_folds": 5,
    "cross_validation_results": results,
    "test_metrics": test_metrics,
    "classification_report": report,
    "confusion_matrix": cm.tolist(),
}

with open(
    MODEL_DIR / "fertility_model_metadata.json",
    "w",
    encoding="utf-8",
) as file:

    json.dump(
        metadata,
        file,
        indent=4,
    )

print("\n" + "=" * 55)
print("FERTILITY MODEL TRAINING COMPLETED")
print("Best model:", best_model_name)
print("Model saved to:", MODEL_DIR)
print("Reports saved to:", REPORT_DIR)
print("=" * 55)
