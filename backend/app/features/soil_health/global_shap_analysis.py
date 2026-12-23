
from pathlib import Path
import argparse
import json
import joblib
import shap
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
REPORT_DIR = BASE_DIR / "reports" / "global_shap"

REPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_model(filename):
    artifact = joblib.load(MODEL_DIR / filename)

    if hasattr(artifact, "predict_proba"):
        return artifact

    if isinstance(artifact, dict):
        for key in ["model", "pipeline", "estimator", "best_model"]:
            model = artifact.get(key)

            if hasattr(model, "predict_proba"):
                return model

    raise ValueError(f"Unsupported model format: {filename}")


def generate_global_shap(
    model,
    data,
    features,
    name,
    background_data=None
):
    print("\n" + "=" * 60)
    print(f"GLOBAL SHAP ANALYSIS: {name.upper()}")
    print("=" * 60)

    X = data[features].apply(
        pd.to_numeric, errors="coerce"
    ).dropna()

    if X.empty:
        raise ValueError("No valid feature records found.")

    if background_data is None:
        background_data = X

    background_data = background_data[features].apply(
        pd.to_numeric, errors="coerce"
    ).dropna()

    background = background_data.sample(
        n=min(100, len(background_data)),
        random_state=42
    )

    samples = X.sample(
        n=min(200, len(X)),
        random_state=42
    )

    def predict(values):
        frame = pd.DataFrame(values, columns=features)
        return model.predict_proba(frame)

    explainer = shap.Explainer(
        predict,
        background,
        algorithm="exact"
    )

    explanation = explainer(samples)

    values = np.asarray(explanation.values)

    if values.ndim == 3:
        importance = np.abs(values).mean(axis=(0, 2))
    else:
        importance = np.abs(values).mean(axis=0)

    results = pd.DataFrame({
        "feature": features,
        "mean_absolute_shap": importance
    }).sort_values(
        "mean_absolute_shap",
        ascending=False
    )

    total = results["mean_absolute_shap"].sum()

    results["relative_importance_pct"] = (
        results["mean_absolute_shap"] / total * 100
        if total > 0 else 0
    )

    results.to_csv(
        REPORT_DIR / f"{name}_feature_importance.csv",
        index=False
    )

    print(results.round(4).to_string(index=False))

    # Global feature importance chart
    chart_data = results.sort_values(
        "mean_absolute_shap"
    )

    plt.figure(figsize=(9, 5))

    plt.barh(
        chart_data["feature"],
        chart_data["mean_absolute_shap"],
        color="#388E3C"
    )

    plt.xlabel("Mean absolute SHAP value")
    plt.title(f"{name.title()} - Global SHAP Importance")
    plt.tight_layout()

    plt.savefig(
        REPORT_DIR / f"{name}_global_importance.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    # Class-specific SHAP beeswarm plots
    if values.ndim == 3:
        for i, label in enumerate(model.classes_):
            shap.plots.beeswarm(
                explanation[:, :, i],
                show=False
            )

            plt.title(f"{name.title()} - Class {label}")
            plt.tight_layout()

            plt.savefig(
                REPORT_DIR / f"{name}_class_{label}_beeswarm.png",
                dpi=300,
                bbox_inches="tight"
            )

            plt.close("all")

    else:
        shap.plots.beeswarm(explanation, show=False)

        plt.savefig(
            REPORT_DIR / f"{name}_beeswarm.png",
            dpi=300,
            bbox_inches="tight"
        )

        plt.close("all")

    summary = {
        "analysis": name,
        "explained_samples": len(samples),
        "background_samples": len(background),
        "features": features,
        "most_influential_feature": str(
            results.iloc[0]["feature"]
        ),
        "feature_importance": results.to_dict(
            orient="records"
        ),
        "validation_status": "Research prototype"
    }

    with open(
        REPORT_DIR / f"{name}_global_shap.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(summary, file, indent=4)

    print("\nMost influential feature:")
    print(summary["most_influential_feature"])

    print("\nReports saved successfully.")


def analyze_fertility():
    model = load_model("fertility_model.joblib")

    train = pd.read_csv(
        DATA_DIR / "processed" / "fertility_train.csv"
    )

    test = pd.read_csv(
        DATA_DIR / "processed" / "fertility_test.csv"
    )

    features = ["N", "P", "K", "pH"]

    generate_global_shap(
        model=model,
        data=test,
        features=features,
        name="fertility",
        background_data=train
    )


def analyze_irrigation():
    model = load_model("irrigation_v2_model.joblib")

    features = [
        "soil_moisture",
        "soil_temperature"
    ]

    processed_dir = DATA_DIR / "processed"
    original_test = pd.read_csv(
        processed_dir / "irrigation_v2_original_test.csv"
    )
    synthetic_test = pd.read_csv(
        processed_dir / "irrigation_v2_synthetic_test.csv"
    )
    training_data = pd.read_csv(
        processed_dir / "irrigation_v2_final_training.csv"
    )

    generate_global_shap(
        model=model,
        data=original_test,
        features=features,
        name="irrigation_v2",
        background_data=training_data,
    )

    generate_global_shap(
        model=model,
        data=synthetic_test,
        features=features,
        name="irrigation_v2_synthetic_test",
        background_data=training_data,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--irrigation-only",
        action="store_true",
        help="Regenerate only irrigation global SHAP reports.",
    )
    arguments = parser.parse_args()

    if arguments.irrigation_only:
        analyze_irrigation()
    else:
        analyze_fertility()
        analyze_irrigation()

    print("\n" + "=" * 60)
    print("GLOBAL SHAP ANALYSIS COMPLETED")
    print(f"Reports saved to: {REPORT_DIR}")
    print("=" * 60)
