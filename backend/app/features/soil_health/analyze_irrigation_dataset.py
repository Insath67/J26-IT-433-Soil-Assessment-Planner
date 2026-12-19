
from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.feature_selection import mutual_info_classif


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data" / "processed"

REPORT_DIR = BASE_DIR / "reports" / "irrigation"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "soil_resistance",
    "temperature_C",
    "humidity_pct",
    "rain_flag",
]

TARGET = "pump_actual"

# Use training data only for investigation.

df = pd.read_csv(
    DATA_DIR / "irrigation_train.csv",
    parse_dates=["timestamp"],
)

df = df.sort_values("timestamp").reset_index(drop=True)

print("\n" + "=" * 55)
print("IRRIGATION DATASET INVESTIGATION")
print("=" * 55)

print("\nDataset shape:", df.shape)

print("\n1. FEATURE STATISTICS")

print(df[FEATURES].describe().round(4))

print("\n2. CORRELATION WITH PUMP STATUS")

correlation = df[FEATURES + [TARGET]].corr()

print(
    correlation[TARGET]
    .sort_values(ascending=False)
    .round(4)
)

print("\n3. AVERAGE VALUES BY PUMP STATUS")

print(
    df.groupby(TARGET)[FEATURES]
    .mean()
    .round(4)
)

print("\n4. MUTUAL INFORMATION")

mi = mutual_info_classif(
    df[FEATURES],
    df[TARGET],
    discrete_features=[
        False,
        False,
        False,
        True,
    ],
    random_state=42,
)

mi_results = pd.Series(
    mi,
    index=FEATURES,
).sort_values(ascending=False)

print(mi_results.round(6))

print("\n5. PUMP STATUS BY RAIN FLAG")

print(
    pd.crosstab(
        df["rain_flag"],
        df[TARGET],
        normalize="index",
    ).round(4)
)

print("\n6. TEMPORAL RELATIONSHIPS")

for lag in [1, 2, 3, 6, 12, 24]:

    previous = df[TARGET].shift(lag)

    print(
        f"Lag {lag} records:",
        round(df[TARGET].corr(previous), 4)
    )

print("\n7. MAJORITY CLASS BASELINE")

baseline = (
    df[TARGET]
    .value_counts(normalize=True)
    .max()
)

print(
    f"Training majority baseline: {baseline:.2%}"
)

print("\n8. TIMESTAMP INTERVALS")

print(
    df["timestamp"]
    .diff()
    .value_counts()
    .head(10)
)

# Save correlation heatmap

fig, ax = plt.subplots(figsize=(8, 6))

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
            f"{correlation.iloc[i, j]:.2f}",
            ha="center",
            va="center",
        )

fig.colorbar(image)

ax.set_title("Irrigation Feature Correlation")

fig.tight_layout()

fig.savefig(
    REPORT_DIR / "feature_correlation.png",
    dpi=300,
)

plt.close(fig)

# Save mutual information graph

fig, ax = plt.subplots(figsize=(8, 5))

mi_results.plot(
    kind="barh",
    ax=ax,
)

ax.set_title("Feature Mutual Information")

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

print("\n" + "=" * 55)
print("DATASET INVESTIGATION COMPLETED")
print("Reports saved to:", REPORT_DIR)
print("=" * 55)

