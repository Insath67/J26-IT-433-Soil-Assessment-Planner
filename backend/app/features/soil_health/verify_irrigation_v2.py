
from pathlib import Path

import pandas as pd
import numpy as np
import joblib

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    f1_score,
)

BASE_DIR = Path(__file__).resolve().parent

FEATURES = [
    "soil_moisture",
    "soil_temperature",
]

TARGET = "irrigation"

# Load dataset

df = pd.read_excel(
    BASE_DIR / "data" / "raw"
    / "irrigation_v2_raw.xlsx"
)

df.columns = df.columns.str.strip()

df = df.rename(columns={
    "Time": "timestamp",
    "crop type": "crop_type",
    "Soil Moisture": "soil_moisture",
    "Soil Tempertuer": "soil_temperature",
})

required = [
    "timestamp",
    "crop_type",
] + FEATURES + [TARGET]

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

df = df[df[TARGET].isin([0, 1])].copy()

df[TARGET] = df[TARGET].astype(int)

df = df.sort_values(
    "timestamp"
).reset_index(drop=True)

if df["timestamp"].duplicated().any():
    raise ValueError("Repeated timestamps detected.")

# Reproduce original chronological split
# and the final training gap.

split = int(len(df) * 0.8)

train = df.iloc[:split - 20].copy()
test = df.iloc[split:].copy()

print("\n" + "=" * 55)
print("IRRIGATION V2 MODEL VERIFICATION")
print("=" * 55)

print("\nTraining records:", len(train))
print("Testing records:", len(test))

# 1. Check timestamp overlap

timestamp_overlap = set(
    train["timestamp"]
).intersection(
    set(test["timestamp"])
)

print("\n1. TIMESTAMP OVERLAP")

print(
    "Overlapping timestamps:",
    len(timestamp_overlap),
)

# 2. Check identical feature combinations

train_pairs = set(
    map(tuple, train[FEATURES].to_numpy())
)

test_pairs = set(
    map(tuple, test[FEATURES].to_numpy())
)

overlap = train_pairs.intersection(test_pairs)

print("\n2. FEATURE COMBINATION OVERLAP")

print("Unique training combinations:", len(train_pairs))
print("Unique testing combinations:", len(test_pairs))
print("Shared combinations:", len(overlap))

seen_mask = test[FEATURES].apply(
    tuple,
    axis=1,
).isin(train_pairs)

print("Previously seen test records:", seen_mask.sum())
print("Unseen test records:", (~seen_mask).sum())
print("Seen record percentage:", round(seen_mask.mean() * 100, 2))

# 3. Check contradictory training labels

conflicts = (
    train.groupby(FEATURES)[TARGET]
    .nunique()
)

conflicts = conflicts[conflicts > 1]

print("\n3. CONFLICTING TRAINING LABELS")

print(
    "Identical inputs with different labels:",
    len(conflicts),
)

# 4. Check class distributions

print("\n4. CLASS DISTRIBUTION")

print("Training:")
print(train[TARGET].value_counts())

print("Testing:")
print(test[TARGET].value_counts())

# 5. Load trained model

model = joblib.load(
    BASE_DIR / "models"
    / "irrigation_v2_model.joblib"
)

# 6. Evaluate previously unseen combinations

unseen = test.loc[~seen_mask].copy()

print("\n5. UNSEEN FEATURE EVALUATION")

if len(unseen) > 0:

    predictions = model.predict(
        unseen[FEATURES]
    )

    print("Records:", len(unseen))

    print("Class distribution:")
    print(unseen[TARGET].value_counts())

    print(
        "Accuracy:",
        accuracy_score(
            unseen[TARGET],
            predictions,
        ),
    )

    if unseen[TARGET].nunique() == 2:

        print(
            "Balanced accuracy:",
            balanced_accuracy_score(
                unseen[TARGET],
                predictions,
            ),
        )

        print(
            "Macro F1:",
            f1_score(
                unseen[TARGET],
                predictions,
                average="macro",
            ),
        )

    else:
        print("Only one class in unseen subset.")

    print(
        classification_report(
            unseen[TARGET],
            predictions,
            labels=[0, 1],
            zero_division=0,
        )
    )

else:

    print(
        "No unseen feature combinations available."
    )

# 7. Check training and testing ranges

print("\n6. TRAINING FEATURE RANGES")
print(train[FEATURES].agg(["min", "max"]))

print("\n7. TESTING FEATURE RANGES")
print(test[FEATURES].agg(["min", "max"]))

# 8. Crop distribution

print("\n8. TRAINING CROP DISTRIBUTION")
print(train["crop_type"].value_counts())

print("\n9. TESTING CROP DISTRIBUTION")
print(test["crop_type"].value_counts())

print("\n" + "=" * 55)
print("MODEL VERIFICATION COMPLETED")
print("=" * 55)
