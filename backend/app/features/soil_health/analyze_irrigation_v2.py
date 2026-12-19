
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.feature_selection import mutual_info_classif


BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "data" / "raw"

REPORT_DIR = BASE_DIR / "reports" / "irrigation_v2"

REPORT_DIR.mkdir(parents=True, exist_ok=True)


# 1. Load dataset

df = pd.read_excel(
    RAW_DIR / "irrigation_v2_raw.xlsx"
)

print("\n" + "=" * 55)
print("NEW IRRIGATION DATASET INVESTIGATION")
print("=" * 55)

print("\nOriginal shape:", df.shape)

df.columns = df.columns.str.strip()


# 2. Rename columns

df = df.rename(
    columns={
        "Time": "timestamp",
        "crop type": "crop_type",
        "Temperature": "air_temperature",
        "Humidity": "humidity",
        "Soil Moisture": "soil_moisture",
        "Soil Tempertuer": "soil_temperature",
        "irrigation": "irrigation",
        "best time": "best_time",
    }
)

FEATURES = [
    "soil_moisture",
    "soil_temperature",
]

TARGET = "irrigation"

required_columns = [
    "timestamp",
    "crop_type",
] + FEATURES + [TARGET]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )


# 3. Select required columns

df = df[required_columns].copy()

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

print("\nMissing values:")
print(df.isnull().sum())

print("\nOriginal target values:")
print(df[TARGET].value_counts(dropna=False))


# 4. Clean required records

df = df.dropna(
    subset=required_columns
)

df = df[
    df[TARGET].isin([0, 1])
].copy()

df[TARGET] = df[TARGET].astype(int)

df = df.sort_values(
    "timestamp"
).reset_index(drop=True)

print("\nCleaned shape:", df.shape)

print("\nFeature statistics:")
print(df[FEATURES].describe().round(4))

print("\nCrop types:")
print(df["crop_type"].value_counts())

print("\nTimestamp range:")
print(df["timestamp"].min())
print(df["timestamp"].max())

print("\nRepeated timestamps:")
print(df["timestamp"].duplicated().sum())

print("\nTimestamp intervals:")
print(df["timestamp"].diff().value_counts().head(10))


# 5. Preliminary chronological split

unique_times = (
    df["timestamp"]
    .drop_duplicates()
    .sort_values()
    .reset_index(drop=True)
)

cutoff = unique_times.iloc[
    int(len(unique_times) * 0.8)
]

train_df = df[
    df["timestamp"] < cutoff
].copy()

test_df = df[
    df["timestamp"] >= cutoff
].copy()

print("\nTraining records:", len(train_df))
print("Reserved testing records:", len(test_df))

print("\nTraining class distribution:")
print(train_df[TARGET].value_counts())

print("\nTraining crop distribution:")
print(train_df["crop_type"].value_counts())

if train_df[TARGET].nunique() < 2:
    raise ValueError(
        "Training period does not contain both classes."
    )


# 6. Correlation analysis
# Use training records only.

correlation = train_df[
    FEATURES + [TARGET]
].corr()

print("\nCORRELATION WITH IRRIGATION:")

print(
    correlation[TARGET].round(6)
)


# 7. Mutual information

mi = mutual_info_classif(
    train_df[FEATURES],
    train_df[TARGET],
    discrete_features=False,
    random_state=42,
)

mi_results = pd.Series(
    mi,
    index=FEATURES,
).sort_values(ascending=False)

print("\nMUTUAL INFORMATION:")
print(mi_results.round(6))


# 8. Compare irrigation classes

print("\nAVERAGE VALUES BY IRRIGATION STATUS:")

print(
    train_df.groupby(TARGET)[FEATURES]
    .mean()
    .round(4)
)

print("\nFEATURE RANGES BY IRRIGATION STATUS:")

print(
    train_df.groupby(TARGET)[FEATURES]
    .agg(["min", "max", "median"])
)

print("\nIRRIGATION STATUS BY CROP TYPE:")

print(
    pd.crosstab(
        train_df["crop_type"],
        train_df[TARGET],
    )
)

print("\nMajority class baseline:")

print(
    train_df[TARGET]
    .value_counts(normalize=True)
    .max()
)


# 9. Save correlation graph

fig, ax = plt.subplots(figsize=(7, 6))

image = ax.imshow(
    correlation,
    cmap="coolwarm",
    vmin=-1,
    vmax=1,
)

ax.set_xticks(range(len(correlation.columns)))
ax.set_yticks(range(len(correlation.index)))

ax.set_xticklabels(
    correlation.columns,
    rotation=45,
    ha="right",
)

ax.set_yticklabels(correlation.index)

for i in range(len(correlation.index)):
    for j in range(len(correlation.columns)):
        ax.text(
            j,
            i,
            f"{correlation.iloc[i, j]:.3f}",
            ha="center",
            va="center",
        )

fig.colorbar(image)

ax.set_title("Irrigation V2 Feature Correlation")

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "feature_correlation.png",
    dpi=300,
)

plt.close(fig)


# 10. Save mutual information graph

fig, ax = plt.subplots(figsize=(8, 5))

mi_results.plot(
    kind="barh",
    ax=ax,
)

ax.set_title("Irrigation V2 Mutual Information")
ax.set_xlabel("Mutual Information Score")

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "mutual_information.png",
    dpi=300,
)

plt.close(fig)

mi_results.to_csv(
    REPORT_DIR / "mutual_information.csv",
    header=["score"],
)


# 11. Visualize feature relationships

fig, ax = plt.subplots(figsize=(9, 6))

for label in [0, 1]:

    subset = train_df[
        train_df[TARGET] == label
    ]

    ax.scatter(
        subset["soil_moisture"],
        subset["soil_temperature"],
        alpha=0.4,
        label=f"Irrigation {label}",
    )

ax.set_xlabel("Soil Moisture")
ax.set_ylabel("Soil Temperature")
ax.set_title("Soil Conditions vs Irrigation Status")

ax.legend()

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "irrigation_distribution.png",
    dpi=300,
)

plt.close(fig)

print("\n" + "=" * 55)
print("IRRIGATION V2 INVESTIGATION COMPLETED")
print("Reports saved to:", REPORT_DIR)
print("=" * 55)
