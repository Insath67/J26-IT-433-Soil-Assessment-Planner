from pathlib import Path
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent

df = pd.read_excel(
    BASE_DIR / "data" / "raw" / "irrigation_v2_raw.xlsx"
)

df.columns = df.columns.str.strip()

df = df.rename(columns={
    "Time": "timestamp",
    "crop type": "crop_type",
    "Soil Moisture": "soil_moisture",
    "Soil Tempertuer": "soil_temperature"
})

FEATURES = [
    "soil_moisture",
    "soil_temperature"
]

TARGET = "irrigation"

required = [
    "timestamp",
    "crop_type"
] + FEATURES + [TARGET]

df = df[required].copy()

df["timestamp"] = pd.to_datetime(
    df["timestamp"],
    errors="coerce"
)

for column in FEATURES + [TARGET]:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

df = df.replace([np.inf, -np.inf], np.nan)
df = df.dropna(subset=required)
df = df[df[TARGET].isin([0, 1])].copy()

df = df.sort_values(
    "timestamp"
).reset_index(drop=True)

unique_times = df["timestamp"].drop_duplicates()

cutoff = unique_times.iloc[
    int(len(unique_times) * 0.8)
]

train_df = df[df["timestamp"] < cutoff].copy()
test_df = df[df["timestamp"] >= cutoff].copy()

# Match final model training gap
train_df = train_df.iloc[:-20].copy()

train_pairs = set(
    train_df[FEATURES].itertuples(
        index=False,
        name=None
    )
)

test_pairs = set(
    test_df[FEATURES].itertuples(
        index=False,
        name=None
    )
)

overlap = train_pairs.intersection(test_pairs)

seen_mask = test_df[FEATURES].apply(
    tuple, axis=1
).isin(train_pairs)

print("=" * 55)
print("IRRIGATION V2 OVERLAP AUDIT")
print("=" * 55)

print("Cleaned records:", len(df))
print("Final training records:", len(train_df))
print("Testing records:", len(test_df))

print("Training end:", train_df["timestamp"].max())
print("Testing start:", test_df["timestamp"].min())

print("\nUnique training combinations:", len(train_pairs))
print("Unique testing combinations:", len(test_pairs))
print("Overlapping combinations:", len(overlap))

print("\nPreviously seen test records:", seen_mask.sum())
print("Unseen test records:", (~seen_mask).sum())

print(
    "Test record overlap percentage:",
    round(seen_mask.mean() * 100, 2)
)

print("\nTesting class distribution:")
print(test_df[TARGET].value_counts())

print("\nUnseen testing class distribution:")
print(test_df.loc[~seen_mask, TARGET].value_counts())

print("=" * 55)
# ==========================================
# UNSEEN DATA MODEL PERFORMANCE EVALUATION
# ==========================================

import joblib

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report
)

MODEL_PATH = (
    BASE_DIR / "models" / "irrigation_v2_model.joblib"
)

model = joblib.load(MODEL_PATH)

unseen_df = test_df.loc[~seen_mask].copy()

X_unseen = unseen_df[FEATURES]
y_unseen = unseen_df[TARGET].astype(int)

y_pred = model.predict(X_unseen)

print("\n" + "=" * 55)
print("UNSEEN DATA MODEL EVALUATION")
print("=" * 55)

print("Model:", type(model).__name__)
print("Unseen records:", len(unseen_df))

print(
    "Accuracy:",
    round(accuracy_score(y_unseen, y_pred) * 100, 2)
)

print(
    "Balanced Accuracy:",
    round(
        balanced_accuracy_score(y_unseen, y_pred) * 100,
        2
    )
)

print(
    "Macro Precision:",
    round(
        precision_score(
            y_unseen, y_pred,
            average="macro",
            zero_division=0
        ) * 100, 2
    )
)

print(
    "Macro Recall:",
    round(
        recall_score(
            y_unseen, y_pred,
            average="macro",
            zero_division=0
        ) * 100, 2
    )
)

print(
    "Macro F1 Score:",
    round(
        f1_score(
            y_unseen, y_pred,
            average="macro",
            zero_division=0
        ) * 100, 2
    )
)

print("\nConfusion Matrix:")

print(
    confusion_matrix(
        y_unseen,
        y_pred,
        labels=[0, 1]
    )
)

print("\nClassification Report:")

print(
    classification_report(
        y_unseen,
        y_pred,
        labels=[0, 1],
        target_names=["Class 0", "Class 1"],
        zero_division=0
    )
)

print("=" * 55)
# ==========================================
# SIMPLE DECISION TREE BASELINE VALIDATION
# ==========================================

from sklearn.tree import DecisionTreeClassifier, export_text

X_train_baseline = train_df[FEATURES]
y_train_baseline = train_df[TARGET].astype(int)

print("\n" + "=" * 55)
print("DECISION TREE BASELINE VALIDATION")
print("=" * 55)

for depth in [1, 2, 3, 4, 5]:

    baseline = DecisionTreeClassifier(
        max_depth=depth,
        random_state=42
    )

    baseline.fit(
        X_train_baseline,
        y_train_baseline
    )

    baseline_pred = baseline.predict(X_unseen)

    print(f"\nTree Depth: {depth}")

    print(
        "Accuracy:",
        round(
            accuracy_score(
                y_unseen, baseline_pred
            ) * 100, 2
        )
    )

    print(
        "Balanced Accuracy:",
        round(
            balanced_accuracy_score(
                y_unseen, baseline_pred
            ) * 100, 2
        )
    )

    print(
        "Macro F1 Score:",
        round(
            f1_score(
                y_unseen,
                baseline_pred,
                average="macro",
                zero_division=0
            ) * 100, 2
        )
    )

    if depth == 3:
        print("\nDecision Rules:")

        print(
            export_text(
                baseline,
                feature_names=list(FEATURES)
            )
        )

print("=" * 55)
# ==========================================
# FULL TEST SET BASELINE COMPARISON
# ==========================================

X_full_test = test_df[FEATURES]
y_full_test = test_df[TARGET].astype(int)

print("\n" + "=" * 55)
print("FULL TEST SET BASELINE COMPARISON")
print("=" * 55)

print("Testing records:", len(X_full_test))

for depth in [1, 2, 3, 4, 5]:

    tree = DecisionTreeClassifier(
        max_depth=depth,
        random_state=42
    )

    tree.fit(
        X_train_baseline,
        y_train_baseline
    )

    predictions = tree.predict(X_full_test)

    print(f"\nTree Depth: {depth}")

    print(
        "Accuracy:",
        round(
            accuracy_score(
                y_full_test, predictions
            ) * 100, 2
        )
    )

    print(
        "Balanced Accuracy:",
        round(
            balanced_accuracy_score(
                y_full_test, predictions
            ) * 100, 2
        )
    )

    print(
        "Macro F1 Score:",
        round(
            f1_score(
                y_full_test,
                predictions,
                average="macro",
                zero_division=0
            ) * 100, 2
        )
    )

    if depth == 1:

        print("\nSingle Threshold Rule:")

        print(
            export_text(
                tree,
                feature_names=list(FEATURES)
            )
        )

print("=" * 55)
# ==========================================
# TEMPORAL STABILITY VALIDATION
# ==========================================

import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score
)

raw = pd.read_excel(
    "app/features/soil_health/data/raw/irrigation_v2_raw.xlsx"
)

raw.columns = raw.columns.str.strip()

raw["Time"] = pd.to_datetime(
    raw["Time"], errors="coerce"
)

features = ["Soil Moisture", "Soil Tempertuer"]
target = "irrigation"

for col in features + [target]:
    raw[col] = pd.to_numeric(
        raw[col], errors="coerce"
    )

raw = raw.dropna(
    subset=["Time"] + features + [target]
)

raw = raw[raw[target].isin([0, 1])]

raw = raw.sort_values("Time").reset_index(drop=True)

X = raw[features]
y = raw[target].astype(int)

tscv = TimeSeriesSplit(
    n_splits=5,
    gap=20
)

print("\n" + "=" * 55)
print("TEMPORAL STABILITY VALIDATION")
print("=" * 55)

for fold, (train_idx, val_idx) in enumerate(
    tscv.split(X), start=1
):

    X_train = X.iloc[train_idx]
    y_train = y.iloc[train_idx]

    X_val = X.iloc[val_idx]
    y_val = y.iloc[val_idx]

    print(f"\nFOLD {fold}")
    print("Training records:", len(train_idx))
    print("Validation records:", len(val_idx))
    print("Training classes:", y_train.value_counts().to_dict())
    print("Validation classes:", y_val.value_counts().to_dict())

    if y_train.nunique() < 2 or y_val.nunique() < 2:
        print("Skipped: insufficient class diversity")
        continue

    models = {
        "Decision Tree Depth 1": DecisionTreeClassifier(
            max_depth=1,
            random_state=42
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            random_state=42
        )
    }

    for name, model in models.items():

        model.fit(X_train, y_train)
        pred = model.predict(X_val)

        print("\nModel:", name)

        print(
            "Accuracy:",
            round(accuracy_score(y_val, pred) * 100, 2)
        )

        print(
            "Balanced Accuracy:",
            round(
                balanced_accuracy_score(y_val, pred) * 100,
                2
            )
        )

        print(
            "Macro F1:",
            round(
                f1_score(
                    y_val, pred,
                    average="macro",
                    zero_division=0
                ) * 100,
                2
            )
        )

        if name == "Decision Tree Depth 1":
            feature_idx = model.tree_.feature[0]

            if feature_idx >= 0:
                print("Learned feature:", features[feature_idx])
                print("Learned threshold:", model.tree_.threshold[0])

print("=" * 55)