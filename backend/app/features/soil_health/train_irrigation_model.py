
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
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay,
    roc_auc_score,
    RocCurveDisplay,
)

from xgboost import XGBClassifier


# ==========================================
# 1. Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data" / "processed"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports" / "irrigation"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "soil_resistance",
    "temperature_C",
    "humidity_pct",
    "rain_flag",
]

TARGET = "pump_actual"
CLASSES = [0, 1]
RANDOM_STATE = 42


# ==========================================
# 2. Load processed datasets
# ==========================================

train_df = pd.read_csv(
    DATA_DIR / "irrigation_train.csv",
    parse_dates=["timestamp"],
)

test_df = pd.read_csv(
    DATA_DIR / "irrigation_test.csv",
    parse_dates=["timestamp"],
)

train_df = train_df.sort_values(
    "timestamp"
).reset_index(drop=True)

test_df = test_df.sort_values(
    "timestamp"
).reset_index(drop=True)

if train_df["timestamp"].max() >= test_df["timestamp"].min():
    raise ValueError(
        "Training and testing periods overlap."
    )

X_train = train_df[FEATURES]
y_train = train_df[TARGET].astype(int)

X_test = test_df[FEATURES]
y_test = test_df[TARGET].astype(int)

if set(y_train.unique()) != {0, 1}:
    raise ValueError("Missing training classes.")

if set(y_test.unique()) != {0, 1}:
    raise ValueError("Missing testing classes.")

print("\n" + "=" * 55)
print("SMART IRRIGATION MODEL TRAINING")
print("=" * 55)

print("Training records:", len(X_train))
print("Testing records:", len(X_test))
print("Features:", FEATURES)

print("\nTraining class distribution:")
print(y_train.value_counts())


# ==========================================
# 3. Define machine learning models
# ==========================================

rf = RandomForestClassifier(
    n_estimators=200,
    max_depth=12,
    min_samples_leaf=3,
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
    objective="binary:logistic",
    eval_metric="logloss",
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

def evaluate(y_true, y_pred, probabilities):

    return {
        "accuracy": float(
            accuracy_score(y_true, y_pred)
        ),
        "precision": float(
            precision_score(
                y_true,
                y_pred,
                average="macro",
                zero_division=0,
            )
        ),
        "recall": float(
            recall_score(
                y_true,
                y_pred,
                average="macro",
                zero_division=0,
            )
        ),
        "f1_score": float(
            f1_score(
                y_true,
                y_pred,
                average="macro",
                zero_division=0,
            )
        ),
        "roc_auc": float(
            roc_auc_score(
                y_true,
                probabilities,
            )
        ),
    }


# ==========================================
# 5. Time-series cross-validation
# ==========================================

cv = TimeSeriesSplit(n_splits=5)

# Split unique timestamps so that records
# from the same time cannot cross folds.

unique_times = train_df[
    "timestamp"
].drop_duplicates().to_numpy()

results = []

for name, model in models.items():

    print("\nTraining:", name)

    fold_results = []

    for fold, (train_idx, val_idx) in enumerate(
        cv.split(unique_times),
        start=1,
    ):

        train_times = unique_times[train_idx]
        val_times = unique_times[val_idx]

        train_mask = train_df[
            "timestamp"
        ].isin(train_times)

        val_mask = train_df[
            "timestamp"
        ].isin(val_times)

        X_fold_train = X_train.loc[train_mask]
        y_fold_train = y_train.loc[train_mask]

        X_fold_val = X_train.loc[val_mask]
        y_fold_val = y_train.loc[val_mask]

        if (
            y_fold_train.nunique() < 2
            or y_fold_val.nunique() < 2
        ):
            raise ValueError(
                f"Fold {fold} is missing a class."
            )

        fold_model = clone(model)

        fold_model.fit(
            X_fold_train,
            y_fold_train,
        )

        predictions = fold_model.predict(
            X_fold_val
        )

        probabilities = fold_model.predict_proba(
            X_fold_val
        )[:, 1]

        metrics = evaluate(
            y_fold_val,
            predictions,
            probabilities,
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
        "roc_auc",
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
print("IRRIGATION MODEL COMPARISON")
print("=" * 55)

print(
    results_df[
        [
            "model",
            "accuracy",
            "precision",
            "recall",
            "f1_score",
            "roc_auc",
        ]
    ].round(4).to_string(index=False)
)

results_df.to_csv(
    REPORT_DIR / "model_comparison.csv",
    index=False,
)


# ==========================================
# 7. Select and train best model
# ==========================================

best_model_name = results_df.iloc[0]["model"]

best_model = clone(
    models[best_model_name]
)

best_model.fit(X_train, y_train)

print("\nBest model:", best_model_name)


# ==========================================
# 8. Final independent testing
# ==========================================

test_predictions = best_model.predict(
    X_test
)

test_probabilities = best_model.predict_proba(
    X_test
)[:, 1]

test_metrics = evaluate(
    y_test,
    test_predictions,
    test_probabilities,
)

print("\n" + "=" * 55)
print("FINAL IRRIGATION TEST RESULTS")
print("=" * 55)

for metric, value in test_metrics.items():
    print(f"{metric}: {value:.4f}")

report = classification_report(
    y_test,
    test_predictions,
    labels=CLASSES,
    target_names=["Pump OFF", "Pump ON"],
    output_dict=True,
    zero_division=0,
)

print(
    classification_report(
        y_test,
        test_predictions,
        labels=CLASSES,
        target_names=["Pump OFF", "Pump ON"],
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
    display_labels=["Pump OFF", "Pump ON"],
)

display.plot(
    ax=ax,
    cmap="Blues",
    colorbar=False,
)

ax.set_title(
    f"Irrigation Confusion Matrix - {best_model_name}"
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
        "roc_auc",
    ]
].plot(
    kind="bar",
    ax=ax,
)

ax.set_title(
    "Smart Irrigation ML Model Comparison"
)

ax.set_ylabel("Cross-validation score")
ax.set_ylim(0, 1.05)

plt.xticks(rotation=15, ha="right")

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "model_comparison.png",
    dpi=300,
)

plt.close(fig)


# ==========================================
# 11. Save ROC curve
# ==========================================

fig, ax = plt.subplots(figsize=(7, 6))

RocCurveDisplay.from_predictions(
    y_test,
    test_probabilities,
    name=best_model_name,
    ax=ax,
)

ax.plot(
    [0, 1],
    [0, 1],
    linestyle="--",
    color="gray",
)

ax.set_title("Smart Irrigation ROC Curve")

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "roc_curve.png",
    dpi=300,
)

plt.close(fig)


# ==========================================
# 12. Save trained model and metadata
# ==========================================

joblib.dump(
    best_model,
    MODEL_DIR / "irrigation_model.joblib",
)

metadata = {
    "model_name": best_model_name,
    "features": FEATURES,
    "classes": CLASSES,
    "class_mapping": {
        "0": "Pump OFF",
        "1": "Pump ON",
    },
    "prediction_target": "Historical pump operation",
    "training_records": len(X_train),
    "testing_records": len(X_test),
    "training_start": str(
        train_df["timestamp"].min()
    ),
    "training_end": str(
        train_df["timestamp"].max()
    ),
    "testing_start": str(
        test_df["timestamp"].min()
    ),
    "testing_end": str(
        test_df["timestamp"].max()
    ),
    "selection_metric": "macro_f1",
    "validation_method": "TimeSeriesSplit",
    "cross_validation_folds": 5,
    "cross_validation_results": results,
    "test_metrics": test_metrics,
    "classification_report": report,
    "confusion_matrix": cm.tolist(),
    "field_validation_completed": False,
}

with open(
    MODEL_DIR / "irrigation_model_metadata.json",
    "w",
    encoding="utf-8",
) as file:

    json.dump(
        metadata,
        file,
        indent=4,
    )

print("\n" + "=" * 55)
print("IRRIGATION MODEL TRAINING COMPLETED")
print("Best model:", best_model_name)
print("Model saved to:", MODEL_DIR)
print("Reports saved to:", REPORT_DIR)
print("=" * 55)
