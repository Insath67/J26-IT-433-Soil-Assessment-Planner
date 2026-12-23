from pathlib import Path
import json

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
RAW_PATH = BASE_DIR / "data" / "raw" / "irrigation_v2_raw.xlsx"
OUTPUT_PATH = (
    BASE_DIR / "data" / "processed" / "irrigation_v2_augmented.xlsx"
)
REPORT_DIR = BASE_DIR / "reports" / "irrigation_v2"
SUMMARY_PATH = REPORT_DIR / "augmentation_summary.json"
DISTRIBUTION_PATH = REPORT_DIR / "augmentation_distribution.csv"

TARGET_ROWS = 5_000
RANDOM_STATE = 42
SYNTHETIC_TEST_FRACTION = 0.20
JITTER_STD_FRACTION = 0.05
FINAL_TRAINING_GAP = 20

FEATURES = ["soil_moisture", "soil_temperature"]
TARGET = "target_class"
REQUIRED_COLUMNS = [
    "timestamp",
    "crop_type",
    *FEATURES,
    TARGET,
]


def load_original_dataset(source_path=RAW_PATH):
    data = pd.read_excel(source_path)
    data.columns = data.columns.astype(str).str.strip()
    data = data.rename(
        columns={
            "Time": "timestamp",
            "crop type": "crop_type",
            "Soil Moisture": "soil_moisture",
            "Soil Tempertuer": "soil_temperature",
            "irrigation": TARGET,
        }
    )

    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(data.columns))
    if missing_columns:
        raise ValueError(
            f"Irrigation source is missing required columns: {missing_columns}"
        )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
    )
    for column in FEATURES + [TARGET]:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data = data.replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=REQUIRED_COLUMNS)
    data = data[data[TARGET].isin([0, 1])].copy()
    data[TARGET] = data[TARGET].astype(int)
    data = data.sort_values("timestamp").reset_index(drop=True)

    if data["timestamp"].duplicated().any():
        raise ValueError("Repeated original timestamps require grouped splitting.")
    if data[TARGET].nunique() != 2:
        raise ValueError("The original irrigation data must contain classes 0 and 1.")

    data["record_origin"] = "original"
    data["synthetic_split"] = "not_applicable"
    data["data_partition"] = "not_assigned"
    data["irrigation"] = data[TARGET].map(
        {0: "OFF", 1: "ON"}
    )
    return data


def _allocate_class_counts(donors, count):
    labels = sorted(donors[TARGET].unique())
    proportions = donors[TARGET].value_counts(normalize=True)
    exact_counts = {
        label: count * proportions[label]
        for label in labels
    }
    allocations = {
        label: int(np.floor(exact_counts[label]))
        for label in labels
    }

    remainder = count - sum(allocations.values())
    order = sorted(
        labels,
        key=lambda label: exact_counts[label] - allocations[label],
        reverse=True,
    )
    for label in order[:remainder]:
        allocations[label] += 1

    return allocations


def _make_synthetic_rows(donors, count, split, feature_ranges, rng):
    if count == 0:
        empty = donors.iloc[0:0].copy()
        empty["record_origin"] = pd.Series(dtype="object")
        empty["synthetic_split"] = pd.Series(dtype="object")
        empty["data_partition"] = pd.Series(dtype="object")
        empty["irrigation"] = pd.Series(dtype="object")
        return empty

    allocations = _allocate_class_counts(donors, count)
    selected_parts = []
    for label, amount in allocations.items():
        class_donors = donors.loc[donors[TARGET] == label]
        selected_indices = rng.choice(
            class_donors.index.to_numpy(),
            size=amount,
            replace=True,
        )
        selected_parts.append(class_donors.loc[selected_indices])

    synthetic = pd.concat(selected_parts, ignore_index=True)
    synthetic = synthetic.iloc[rng.permutation(len(synthetic))].reset_index(
        drop=True
    )

    for feature in FEATURES:
        label_standard_deviation = synthetic[TARGET].map(
            donors.groupby(TARGET)[feature].std(ddof=0)
        )
        noise_scale = label_standard_deviation.fillna(0) * JITTER_STD_FRACTION
        noise = rng.normal(0, noise_scale.to_numpy(), size=count)
        minimum, maximum = feature_ranges[feature]
        synthetic[feature] = np.clip(
            synthetic[feature].to_numpy() + noise,
            minimum,
            maximum,
        )

    synthetic["timestamp"] = (
        synthetic["timestamp"].reset_index(drop=True)
        + pd.to_timedelta(np.arange(1, count + 1), unit="us")
    )
    synthetic["record_origin"] = "synthetic"
    synthetic["synthetic_split"] = split
    synthetic["data_partition"] = f"synthetic_{split}"
    synthetic["irrigation"] = synthetic[TARGET].map(
        {0: "OFF", 1: "ON"}
    )
    return synthetic


def _distribution_table(data):
    rows = []
    groups = [
        ("original_all", data["record_origin"] == "original"),
        *[
            (
                partition,
                data["data_partition"] == partition,
            )
            for partition in (
                "original_train",
                "original_test",
                "synthetic_train",
                "synthetic_test",
            )
        ],
    ]

    for group_name, mask in groups:
        group = data.loc[mask]
        for label in sorted(data[TARGET].unique()):
            class_rows = group.loc[group[TARGET] == label]
            row = {
                "dataset": group_name,
                "target_class": int(label),
                "irrigation": "OFF" if label == 0 else "ON",
                "rows": len(class_rows),
            }
            for feature in FEATURES:
                row[f"{feature}_min"] = (
                    float(class_rows[feature].min())
                    if not class_rows.empty
                    else None
                )
                row[f"{feature}_max"] = (
                    float(class_rows[feature].max())
                    if not class_rows.empty
                    else None
                )
                row[f"{feature}_mean"] = (
                    float(class_rows[feature].mean())
                    if not class_rows.empty
                    else None
                )
            rows.append(row)

    return pd.DataFrame(rows)


def build_augmented_dataset(
    source_path=RAW_PATH,
    output_path=OUTPUT_PATH,
    target_rows=TARGET_ROWS,
    summary_path=SUMMARY_PATH,
    distribution_path=DISTRIBUTION_PATH,
):
    original = load_original_dataset(source_path)
    synthetic_count = target_rows - len(original)
    if synthetic_count <= 0:
        raise ValueError(
            f"Target rows must exceed the {len(original)} cleaned original rows."
        )

    unique_times = original["timestamp"].drop_duplicates().sort_values()
    cutoff = unique_times.iloc[int(len(unique_times) * 0.8)]
    original["data_partition"] = np.where(
        original["timestamp"] < cutoff,
        "original_train",
        "original_test",
    )
    original_train = original.loc[original["timestamp"] < cutoff].copy()
    original_test = original.loc[original["timestamp"] >= cutoff].copy()
    fit_donors = original_train.iloc[:-FINAL_TRAINING_GAP].copy()

    if fit_donors[TARGET].nunique() != 2 or original_test[TARGET].nunique() != 2:
        raise ValueError(
            "Original training and test periods must each contain both classes."
        )

    feature_ranges = {
        feature: (
            float(fit_donors[feature].min()),
            float(fit_donors[feature].max()),
        )
        for feature in FEATURES
    }

    synthetic_test_count = round(
        synthetic_count * SYNTHETIC_TEST_FRACTION
    )
    synthetic_train_count = synthetic_count - synthetic_test_count
    rng = np.random.default_rng(RANDOM_STATE)

    synthetic_train = _make_synthetic_rows(
        fit_donors,
        synthetic_train_count,
        "train",
        feature_ranges,
        rng,
    )
    synthetic_test = _make_synthetic_rows(
        original_test,
        synthetic_test_count,
        "test",
        feature_ranges,
        rng,
    )

    augmented = pd.concat(
        [original, synthetic_train, synthetic_test],
        ignore_index=True,
    )
    if len(augmented) != target_rows:
        raise AssertionError(
            f"Expected {target_rows} rows, generated {len(augmented)}."
        )
    if not augmented["irrigation"].eq(
        augmented[TARGET].map({0: "OFF", 1: "ON"})
    ).all():
        raise AssertionError("Irrigation status mapping is inconsistent.")

    distribution = _distribution_table(augmented)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    distribution_path.parent.mkdir(parents=True, exist_ok=True)
    distribution.to_csv(distribution_path, index=False)

    summary = {
        "source": source_path.name,
        "output": output_path.name,
        "target_rows": target_rows,
        "original_rows": len(original),
        "synthetic_rows": synthetic_count,
        "synthetic_training_rows": synthetic_train_count,
        "synthetic_test_rows": synthetic_test_count,
        "random_state": RANDOM_STATE,
        "jitter_std_fraction": JITTER_STD_FRACTION,
        "target_mapping": {"0": "OFF", "1": "ON"},
        "training_feature_ranges": feature_ranges,
        "original_class_counts": {
            str(key): int(value)
            for key, value in original[TARGET].value_counts().sort_index().items()
        },
        "synthetic_class_counts": {
            str(key): int(value)
            for key, value in augmented.loc[
                augmented["record_origin"] == "synthetic", TARGET
            ].value_counts().sort_index().items()
        },
        "partition_counts": {
            str(key): int(value)
            for key, value in augmented["data_partition"]
            .value_counts()
            .sort_index()
            .items()
        },
        "data_quality_note": (
            "Synthetic rows are jittered copies of original records with their "
            "source class preserved; they are not independent field observations."
        ),
    }
    summary_path.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        augmented.to_excel(writer, sheet_name="data", index=False)
        distribution.to_excel(writer, sheet_name="distribution", index=False)

    print(f"Saved {len(augmented)} rows to {output_path}")
    print(f"Original rows: {len(original)}")
    print(f"Synthetic training rows: {len(synthetic_train)}")
    print(f"Synthetic test rows: {len(synthetic_test)}")
    print("\nClass and feature distribution:")
    print(distribution.to_string(index=False))
    return augmented


if __name__ == "__main__":
    build_augmented_dataset()
