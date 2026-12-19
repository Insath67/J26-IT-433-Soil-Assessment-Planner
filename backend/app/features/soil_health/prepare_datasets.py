
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split


BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42

FERTILITY_FEATURES = ["N", "P", "K", "pH"]

IRRIGATION_FEATURES = [
    "soil_resistance",
    "temperature_C",
    "humidity_pct",
    "rain_flag",
]


def validate_columns(df, required_columns):
    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )


def prepare_fertility_dataset():

    print("\n" + "=" * 50)
    print("SOIL FERTILITY DATASET")
    print("=" * 50)

    df = pd.read_csv(
        RAW_DIR / "soil_fertility_raw.csv"
    )

    print("Original shape:", df.shape)

    df.columns = df.columns.str.strip()

    columns = FERTILITY_FEATURES + ["Output"]

    validate_columns(df, columns)

    df = df[columns].copy()

    for column in columns:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    df = df.replace(
        [np.inf, -np.inf], np.nan
    )

    df = df.dropna()

    # Remove physically invalid readings
    df = df[
        (df["N"] >= 0)
        & (df["P"] >= 0)
        & (df["K"] >= 0)
        & (df["pH"].between(0, 14))
        & (df["Output"].isin([0, 1, 2]))
    ].copy()

    df = df.drop_duplicates()

    # Identify identical inputs with conflicting labels
    conflicts = (
        df.groupby(FERTILITY_FEATURES)["Output"]
        .transform("nunique") > 1
    )

    print(
        "Conflicting label rows:",
        int(conflicts.sum())
    )

    df = df.loc[~conflicts].copy()

    df["Output"] = df["Output"].astype(int)

    print("Cleaned shape:", df.shape)

    print("\nFeature statistics:")
    print(df[FERTILITY_FEATURES].describe())

    print("\nClass distribution:")
    print(df["Output"].value_counts().sort_index())

    train_df, test_df = train_test_split(
        df,
        test_size=0.20,
        random_state=RANDOM_STATE,
        stratify=df["Output"],
    )

    df.to_csv(
        PROCESSED_DIR / "fertility_cleaned.csv",
        index=False,
    )

    train_df.to_csv(
        PROCESSED_DIR / "fertility_train.csv",
        index=False,
    )

    test_df.to_csv(
        PROCESSED_DIR / "fertility_test.csv",
        index=False,
    )

    print("\nTraining records:", len(train_df))
    print("Testing records:", len(test_df))

    print("\nTraining class distribution:")
    print(train_df["Output"].value_counts())

    print("\nTesting class distribution:")
    print(test_df["Output"].value_counts())

    print("\nFertility preprocessing completed.")


def prepare_irrigation_dataset():

    print("\n" + "=" * 50)
    print("SMART IRRIGATION DATASET")
    print("=" * 50)

    df = pd.read_excel(
        RAW_DIR / "irrigation_raw.xlsx"
    )

    print("Original shape:", df.shape)

    df.columns = df.columns.str.strip()

    columns = (
        ["timestamp"]
        + IRRIGATION_FEATURES
        + ["pump_actual"]
    )

    validate_columns(df, columns)

    df = df[columns].copy()

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        errors="coerce",
    )

    for column in IRRIGATION_FEATURES + ["pump_actual"]:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    df = df.replace(
        [np.inf, -np.inf], np.nan
    )

    df = df.dropna()

    df = df[
        (df["soil_resistance"] >= 0)
        & (df["humidity_pct"].between(0, 100))
        & (df["rain_flag"].isin([0, 1]))
        & (df["pump_actual"].isin([0, 1]))
    ].copy()

    df = df.drop_duplicates()

    df = df.sort_values(
        "timestamp"
    ).reset_index(drop=True)

    df["rain_flag"] = df["rain_flag"].astype(int)
    df["pump_actual"] = df["pump_actual"].astype(int)

    print("Cleaned shape:", df.shape)

    print("\nFeature statistics:")
    print(df[IRRIGATION_FEATURES].describe())

    print("\nPump class distribution:")
    print(df["pump_actual"].value_counts())

    # Chronological 80:20 split
    split_index = int(len(df) * 0.80)
    cutoff = df.iloc[split_index]["timestamp"]

    train_df = df[df["timestamp"] < cutoff].copy()
    test_df = df[df["timestamp"] >= cutoff].copy()

    df.to_csv(
        PROCESSED_DIR / "irrigation_cleaned.csv",
        index=False,
    )

    train_df.to_csv(
        PROCESSED_DIR / "irrigation_train.csv",
        index=False,
    )

    test_df.to_csv(
        PROCESSED_DIR / "irrigation_test.csv",
        index=False,
    )

    print("\nTraining records:", len(train_df))
    print("Testing records:", len(test_df))

    print("\nTraining class distribution:")
    print(train_df["pump_actual"].value_counts())

    print("\nTesting class distribution:")
    print(test_df["pump_actual"].value_counts())

    print("\nTraining period:")
    print(
        train_df["timestamp"].min(),
        "to",
        train_df["timestamp"].max(),
    )

    print("\nTesting period:")
    print(
        test_df["timestamp"].min(),
        "to",
        test_df["timestamp"].max(),
    )

    print("\nIrrigation preprocessing completed.")


if __name__ == "__main__":

    prepare_fertility_dataset()

    prepare_irrigation_dataset()

    print("\n" + "=" * 50)
    print("ALL DATASETS PREPARED SUCCESSFULLY")
    print("Saved to:", PROCESSED_DIR)
    print("=" * 50)
