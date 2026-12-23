
from pathlib import Path
import json

import numpy as np
import pandas as pd
import joblib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.ensemble import (
    RandomForestClassifier,
    GradientBoostingClassifier,
    VotingClassifier,
)

from sklearn.model_selection import TimeSeriesSplit

from sklearn.utils.class_weight import (
    compute_sample_weight,
)

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    classification_report,
    ConfusionMatrixDisplay,
    RocCurveDisplay,
    PrecisionRecallDisplay,
)

from xgboost import XGBClassifier


# ==========================================
# 1. Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports" / "irrigation_v2"
AUGMENTED_PATH = PROCESSED_DIR / "irrigation_v2_augmented.xlsx"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "soil_moisture",
    "soil_temperature",
]

TARGET = "target_class"

RANDOM_STATE = 42


# ==========================================
# 2. Load and validate augmented dataset
# ==========================================

if not AUGMENTED_PATH.exists():
    raise FileNotFoundError(
        "Augmented irrigation data not found. Run "
        "augment_irrigation_v2_dataset.py first."
    )

df = pd.read_excel(AUGMENTED_PATH, sheet_name="data")
df.columns = df.columns.astype(str).str.strip()

required = [
    "timestamp",
    "crop_type",
    *FEATURES,
    TARGET,
    "record_origin",
    "synthetic_split",
    "data_partition",
    "irrigation",
]

missing_columns = sorted(set(required) - set(df.columns))
if missing_columns:
    raise ValueError(
        f"Augmented dataset is missing columns: {missing_columns}"
    )

df = df[required].copy()

df["timestamp"] = pd.to_datetime(
    df["timestamp"],
    errors="coerce",
)

for column in FEATURES + [TARGET]:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce",
    )

df = df.replace(
    [np.inf, -np.inf],
    np.nan,
)

df = df.dropna(subset=required)

df = df[
    df[TARGET].isin([0, 1])
].copy()

df[TARGET] = df[TARGET].astype(int)
expected_status = df[TARGET].map({0: "OFF", 1: "ON"})
actual_status = df["irrigation"].astype(str).str.strip().str.upper()
if not actual_status.eq(expected_status).all():
    raise ValueError(
        "Irrigation must map target class 0 to OFF and class 1 to ON."
    )

if len(df) != 5_000:
    raise ValueError(
        f"Expected 5,000 valid records, found {len(df)}."
    )

if set(df["record_origin"].unique()) != {"original", "synthetic"}:
    raise ValueError(
        "Dataset must distinguish original and synthetic records."
    )

expected_partitions = {
    "original_train",
    "original_test",
    "synthetic_train",
    "synthetic_test",
}
if set(df["data_partition"].unique()) != expected_partitions:
    raise ValueError(
        "Dataset must contain original/synthetic train and test partitions."
    )

original_df = df.loc[df["record_origin"] == "original"].copy()
synthetic_df = df.loc[df["record_origin"] == "synthetic"].copy()

original_df = original_df.sort_values(
    "timestamp"
).reset_index(drop=True)

print("\nAugmented dataset:", df.shape)
print("Original records:", len(original_df))
print("Synthetic records:", len(synthetic_df))

if original_df["timestamp"].duplicated().any():
    raise ValueError(
        "Repeated original timestamps require grouped splitting."
    )


# ==========================================
# 3. Chronological train-test split
# ==========================================

unique_times = (
    original_df["timestamp"]
    .drop_duplicates()
    .sort_values()
    .reset_index(drop=True)
)

cutoff = unique_times.iloc[
    int(len(unique_times) * 0.8)
]

expected_original_partition = np.where(
    original_df["timestamp"] < cutoff,
    "original_train",
    "original_test",
)
if not original_df["data_partition"].eq(
    expected_original_partition
).all():
    raise ValueError(
        "Original data partition does not match the chronological split."
    )

train_df = original_df.loc[
    original_df["data_partition"] == "original_train"
].copy()
test_df = original_df.loc[
    original_df["data_partition"] == "original_test"
].copy()

X_train = train_df[FEATURES]
y_train = train_df[TARGET]

X_test = test_df[FEATURES]
y_test = test_df[TARGET]

synthetic_train_df = synthetic_df.loc[
    synthetic_df["data_partition"] == "synthetic_train"
].copy()
synthetic_test_df = synthetic_df.loc[
    synthetic_df["data_partition"] == "synthetic_test"
].copy()

if synthetic_train_df.empty or synthetic_test_df.empty:
    raise ValueError(
        "Synthetic training and synthetic test records are both required."
    )

if not synthetic_train_df["synthetic_split"].eq("train").all() or not (
    synthetic_test_df["synthetic_split"].eq("test").all()
):
    raise ValueError("Synthetic split markers are inconsistent.")

X_synthetic_train = synthetic_train_df[FEATURES]
y_synthetic_train = synthetic_train_df[TARGET]
X_synthetic_test = synthetic_test_df[FEATURES]
y_synthetic_test = synthetic_test_df[TARGET]

print("\nTraining records:", len(X_train))
print("Original held-out records:", len(X_test))
print("Synthetic training records:", len(X_synthetic_train))
print("Synthetic test records:", len(X_synthetic_test))

print("\nTraining class distribution:")
print(y_train.value_counts())

print("\nOriginal held-out class distribution:")
print(y_test.value_counts())

print("\nSynthetic training class distribution:")
print(y_synthetic_train.value_counts())

print("\nSynthetic test class distribution:")
print(y_synthetic_test.value_counts())

print("\nTraining feature ranges:")
print(X_train.agg(["min", "max"]))

print("\nTraining period:")
print(train_df["timestamp"].min())
print(train_df["timestamp"].max())

print("\nTesting period:")
print(test_df["timestamp"].min())
print(test_df["timestamp"].max())

if y_train.nunique() != 2:
    raise ValueError(
        "Training data must contain both classes."
    )


# ==========================================
# 4. Model configuration
# ==========================================

MODEL_NAMES = [
    "Random Forest",
    "Gradient Boosting",
    "XGBoost",
    "Voting Ensemble",
]


def build_model(name, y):

    negatives = int((y == 0).sum())
    positives = int((y == 1).sum())

    if negatives == 0 or positives == 0:
        raise ValueError(
            "Both classes are required."
        )

    ratio = negatives / positives

    rf = RandomForestClassifier(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=5,
        class_weight="balanced",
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
        colsample_bytree=1.0,
        scale_pos_weight=ratio,
        eval_metric="logloss",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    if name == "Random Forest":
        return rf

    if name == "Gradient Boosting":
        return gb

    if name == "XGBoost":
        return xgb

    # All ensemble estimators receive balanced
    # sample weights. Disable additional weights
    # to avoid double weighting.

    rf.set_params(class_weight=None)
    xgb.set_params(scale_pos_weight=1.0)

    return VotingClassifier(
        estimators=[
            ("rf", rf),
            ("gb", gb),
            ("xgb", xgb),
        ],
        voting="soft",
    )


def fit_model(name, X, y):

    model = build_model(name, y)

    if name in [
        "Gradient Boosting",
        "Voting Ensemble",
    ]:
        weights = compute_sample_weight(
            class_weight="balanced",
            y=y,
        )

        model.fit(
            X,
            y,
            sample_weight=weights,
        )

    else:
        model.fit(X, y)

    return model


# ==========================================
# 5. Evaluation metrics
# ==========================================

def evaluate(y_true, predictions, probabilities):

    both_classes = (
        pd.Series(y_true).nunique() == 2
    )

    return {
        "accuracy": float(
            accuracy_score(y_true, predictions)
        ),
        "balanced_accuracy": float(
            balanced_accuracy_score(
                y_true, predictions
            )
        ) if both_classes else np.nan,
        "precision": float(
            precision_score(
                y_true,
                predictions,
                average="macro",
                labels=[0, 1],
                zero_division=0,
            )
        ),
        "recall": float(
            recall_score(
                y_true,
                predictions,
                average="macro",
                labels=[0, 1],
                zero_division=0,
            )
        ),
        "f1_score": float(
            f1_score(
                y_true,
                predictions,
                average="macro",
                labels=[0, 1],
                zero_division=0,
            )
        ),
        "irrigation_on_recall": float(
            recall_score(
                y_true,
                predictions,
                pos_label=1,
                zero_division=0,
            )
        ) if both_classes else np.nan,
        "roc_auc": float(
            roc_auc_score(
                y_true,
                probabilities,
            )
        ) if both_classes else np.nan,
        "average_precision": float(
            average_precision_score(
                y_true,
                probabilities,
            )
        ) if both_classes else np.nan,
    }


# ==========================================
# 6. Time-series cross-validation
# ==========================================

# 20 records = approximately 1 hour.
# This gap reduces adjacent-record leakage.

cv = TimeSeriesSplit(
    n_splits=4,
    gap=20,
)

splits = []

for fold, (tr, val) in enumerate(
    cv.split(X_train), start=1
):

    yt = y_train.iloc[tr]
    yv = y_train.iloc[val]

    print(f"\nFold {fold}")
    print("Train:", yt.value_counts().to_dict())
    print("Validation:", yv.value_counts().to_dict())

    if yt.nunique() < 2 or yv.nunique() < 2:

        print(
            "Skipped: both classes are required."
        )

        continue

    splits.append((fold, tr, val))

if len(splits) < 2:
    raise ValueError(
        "Insufficient valid chronological folds."
    )

comparison = []
fold_results = []

for name in MODEL_NAMES:

    print("\n" + "=" * 50)
    print("Training:", name)
    print("=" * 50)

    scores = []

    for fold, tr, val in splits:

        model = fit_model(
            name,
            X_train.iloc[tr],
            y_train.iloc[tr],
        )

        predictions = model.predict(
            X_train.iloc[val]
        )

        probabilities = model.predict_proba(
            X_train.iloc[val]
        )[:, 1]

        metrics = evaluate(
            y_train.iloc[val],
            predictions,
            probabilities,
        )

        scores.append(metrics)

        fold_results.append({
            "model": name,
            "fold": fold,
            **metrics,
        })

        print(
            f"Fold {fold} macro F1:",
            round(metrics["f1_score"], 4),
        )

    average = pd.DataFrame(
        scores
    ).mean().to_dict()

    comparison.append({
        "model": name,
        "valid_folds": len(scores),
        **average,
    })


# ==========================================
# 7. Select best model
# ==========================================

results = pd.DataFrame(comparison)

results = results.sort_values(
    by=["f1_score", "balanced_accuracy"],
    ascending=False,
).reset_index(drop=True)

results.to_csv(
    REPORT_DIR / "model_comparison.csv",
    index=False,
)

pd.DataFrame(fold_results).to_csv(
    REPORT_DIR / "cross_validation_folds.csv",
    index=False,
)

print("\nMODEL COMPARISON")

print(
    results.round(4).to_string(index=False)
)

best_name = results.iloc[0]["model"]

print("\nBest model:", best_name)


# ==========================================
# 8. Final model training
# ==========================================

# Keep the final hour of training data out
# of the fit to separate training and testing.

X_original_final = X_train.iloc[:-20]
y_original_final = y_train.iloc[:-20]

X_final = pd.concat(
    [X_original_final, X_synthetic_train],
    ignore_index=True,
)
y_final = pd.concat(
    [y_original_final, y_synthetic_train],
    ignore_index=True,
)

best_model = fit_model(
    best_name,
    X_final,
    y_final,
)

predictions = best_model.predict(X_test)

probabilities = best_model.predict_proba(
    X_test
)[:, 1]

test_metrics = evaluate(
    y_test,
    predictions,
    probabilities,
)

synthetic_predictions = best_model.predict(X_synthetic_test)
synthetic_probabilities = best_model.predict_proba(
    X_synthetic_test
)[:, 1]
synthetic_test_metrics = evaluate(
    y_synthetic_test,
    synthetic_predictions,
    synthetic_probabilities,
)

print("\n" + "=" * 50)
print("ORIGINAL HELD-OUT TEST RESULTS")
print("=" * 50)

print("\nTesting class distribution:")
print(y_test.value_counts())

print(
    "\nTest majority baseline:",
    round(
        y_test.value_counts(
            normalize=True
        ).max(),
        4,
    ),
)

for key, value in test_metrics.items():
    print(f"{key}: {value:.4f}")

print("\nCLASSIFICATION REPORT")

print(
    classification_report(
        y_test,
        predictions,
        labels=[0, 1],
        target_names=[
            "Irrigation OFF",
            "Irrigation ON",
        ],
        zero_division=0,
    )
)

if y_test.nunique() < 2:
    print(
        "WARNING: Test set contains only one class."
        " Full binary evaluation is not possible."
    )

print("\n" + "=" * 50)
print("SYNTHETIC TEST RESULTS (NOT INDEPENDENT FIELD VALIDATION)")
print("=" * 50)
print("\nSynthetic testing class distribution:")
print(y_synthetic_test.value_counts())
for key, value in synthetic_test_metrics.items():
    print(f"{key}: {value:.4f}")

original_test_output = test_df[
    ["timestamp", *FEATURES, TARGET, "irrigation"]
].copy()
original_test_output["predicted_class"] = predictions
original_test_output["predicted_probability_class_1"] = probabilities
original_test_output.to_csv(
    REPORT_DIR / "original_test_predictions.csv",
    index=False,
)

synthetic_test_output = synthetic_test_df[
    ["timestamp", *FEATURES, TARGET, "irrigation"]
].copy()
synthetic_test_output["predicted_class"] = synthetic_predictions
synthetic_test_output["predicted_probability_class_1"] = (
    synthetic_probabilities
)
synthetic_test_output.to_csv(
    REPORT_DIR / "synthetic_test_predictions.csv",
    index=False,
)

pd.concat(
    [
        X_original_final.assign(
            target_class=y_original_final,
            irrigation=y_original_final.map({0: "OFF", 1: "ON"}),
            record_origin="original",
        ),
        X_synthetic_train.assign(
            target_class=y_synthetic_train,
            irrigation=y_synthetic_train.map({0: "OFF", 1: "ON"}),
            record_origin="synthetic",
        ),
    ],
    ignore_index=True,
).to_csv(
    PROCESSED_DIR / "irrigation_v2_final_training.csv",
    index=False,
)

test_df[
    ["timestamp", *FEATURES, TARGET, "irrigation"]
].to_csv(
    PROCESSED_DIR / "irrigation_v2_original_test.csv",
    index=False,
)
synthetic_test_df[
    ["timestamp", *FEATURES, TARGET, "irrigation"]
].to_csv(
    PROCESSED_DIR / "irrigation_v2_synthetic_test.csv",
    index=False,
)


# ==========================================
# 9. Save model and metadata
# ==========================================

model_path = (
    MODEL_DIR / "irrigation_v2_model.joblib"
)

joblib.dump(best_model, model_path)

feature_ranges = {
    feature: {
        "min": float(X_final[feature].min()),
        "max": float(X_final[feature].max()),
    }
    for feature in FEATURES
}

metadata = {
    "model_name": best_name,
    "version": "2.0",
    "features": FEATURES,
    "target": TARGET,
    "class_mapping": {
        "0": "Irrigation OFF",
        "1": "Irrigation ON",
    },
    "class_mapping_verified": False,
    "feature_units_verified": False,
    "training_records": len(X_final),
    "testing_records": len(X_test),
    "original_records": len(original_df),
    "synthetic_records": len(synthetic_df),
    "original_training_records": len(X_original_final),
    "synthetic_training_records": len(X_synthetic_train),
    "synthetic_testing_records": len(X_synthetic_test),
    "training_feature_ranges": feature_ranges,
    "selection_metric": "macro_f1",
    "validation_method": (
        "TimeSeriesSplit on original training records with 20-record gap; "
        "original and synthetic test sets reported separately"
    ),
    "test_metrics": {
        key: None if pd.isna(value) else value
        for key, value in test_metrics.items()
    },
    "synthetic_test_metrics": {
        key: None if pd.isna(value) else value
        for key, value in synthetic_test_metrics.items()
    },
    "synthetic_data_note": (
        "Jittered donor samples with preserved labels; synthetic test scores "
        "are not independent field validation."
    ),
    "deployment_validated": False,
}

with open(
    MODEL_DIR / "irrigation_v2_metadata.json",
    "w",
    encoding="utf-8",
) as file:

    json.dump(metadata, file, indent=4)

pd.DataFrame(
    [test_metrics]
).to_csv(
    REPORT_DIR / "final_test_metrics.csv",
    index=False,
)

pd.DataFrame(
    [synthetic_test_metrics]
).to_csv(
    REPORT_DIR / "synthetic_test_metrics.csv",
    index=False,
)


# ==========================================
# 10. Confusion matrix
# ==========================================

fig, ax = plt.subplots(figsize=(7, 6))

ConfusionMatrixDisplay.from_predictions(
    y_test,
    predictions,
    labels=[0, 1],
    display_labels=[
        "Irrigation OFF",
        "Irrigation ON",
    ],
    cmap="Blues",
    ax=ax,
)

ax.set_title("Irrigation V2 Confusion Matrix")

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "confusion_matrix.png",
    dpi=300,
)

plt.close(fig)


# ==========================================
# 11. ROC and precision-recall curves
# ==========================================

if y_test.nunique() == 2:

    fig, ax = plt.subplots(figsize=(7, 6))

    RocCurveDisplay.from_predictions(
        y_test,
        probabilities,
        ax=ax,
        name=best_name,
    )

    ax.plot(
        [0, 1],
        [0, 1],
        linestyle="--",
    )

    fig.tight_layout()

    fig.savefig(
        REPORT_DIR / "roc_curve.png",
        dpi=300,
    )

    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 6))

    PrecisionRecallDisplay.from_predictions(
        y_test,
        probabilities,
        ax=ax,
        name=best_name,
    )

    ax.axhline(
        y_test.mean(),
        linestyle="--",
        label="Positive-class baseline",
    )

    ax.legend()

    fig.tight_layout()

    fig.savefig(
        REPORT_DIR / "precision_recall_curve.png",
        dpi=300,
    )

    plt.close(fig)


# ==========================================
# 12. Model comparison graph
# ==========================================

fig, ax = plt.subplots(figsize=(10, 6))

results.set_index("model")[
    [
        "accuracy",
        "balanced_accuracy",
        "f1_score",
        "irrigation_on_recall",
    ]
].plot(
    kind="bar",
    ax=ax,
)

ax.set_ylim(0, 1)
ax.set_ylabel("Score")
ax.set_title("Irrigation V2 Model Comparison")

plt.xticks(rotation=15)

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "model_comparison.png",
    dpi=300,
)

plt.close(fig)

print("\n" + "=" * 50)
print("IRRIGATION V2 MODEL TRAINING COMPLETED")
print("Best model:", best_name)
print("Model saved to:", model_path)
print("Reports saved to:", REPORT_DIR)
print("=" * 50)
