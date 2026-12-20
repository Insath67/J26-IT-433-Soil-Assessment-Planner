
from pathlib import Path
from functools import lru_cache
import json

import joblib
import numpy as np
import pandas as pd
import shap


BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"

MODEL_PATH = MODEL_DIR / "irrigation_v2_model.joblib"
METADATA_PATH = MODEL_DIR / "irrigation_v2_metadata.json"

FEATURES = [
    "soil_moisture",
    "soil_temperature",
]

FEATURE_NAMES = {
    "soil_moisture": "Soil Moisture",
    "soil_temperature": "Soil Temperature",
}


# Load trained model

@lru_cache(maxsize=1)
def load_resources():

    model = joblib.load(MODEL_PATH)

    with open(
        METADATA_PATH,
        "r",
        encoding="utf-8",
    ) as file:
        metadata = json.load(file)

    if metadata["features"] != FEATURES:
        raise ValueError("Model feature mismatch.")

    explainer = shap.TreeExplainer(
        model,
        feature_perturbation="tree_path_dependent",
    )

    return model, metadata, explainer


# Generate irrigation prediction

def explain_irrigation(
    soil_moisture,
    soil_temperature,
):

    model, metadata, explainer = load_resources()

    values = [
        float(soil_moisture),
        float(soil_temperature),
    ]

    if not np.isfinite(values).all():
        raise ValueError("Invalid sensor readings.")

    if not 0 <= values[0] <= 100:
        raise ValueError("Invalid moisture percentage.")

    X = pd.DataFrame(
        [values],
        columns=FEATURES,
    )

    # Training range validation

    warnings = []

    ranges = metadata[
        "training_feature_ranges"
    ]

    for feature, value in zip(
        FEATURES,
        values,
    ):

        minimum = ranges[feature]["min"]
        maximum = ranges[feature]["max"]

        if value < minimum or value > maximum:

            warnings.append(
                f"{FEATURE_NAMES[feature]} "
                f"reading {value} is outside "
                f"training range "
                f"({minimum} - {maximum})."
            )

    # Do not provide out-of-range predictions

    if warnings:

        return {
            "status": "out_of_distribution",
            "predicted_class": None,
            "model_probability": None,
            "warnings": warnings,
            "validation_status": "Research prototype",
        }

    prediction = int(model.predict(X)[0])

    probabilities = model.predict_proba(X)[0]

    classes = list(model.classes_)

    class_index = classes.index(prediction)
    class_mapping = metadata.get("class_mapping", {})
    predicted_class_name = class_mapping.get(str(prediction))
    class_mapping_verified = (
        metadata.get("class_mapping_verified") is True
        and predicted_class_name is not None
    )

    explanation = explainer(X)

    shap_values = np.asarray(
        explanation.values
    )

    if shap_values.shape != (1, len(FEATURES)):
        raise ValueError(
            "Unexpected binary SHAP shape."
        )

    contributions = shap_values[0]

    base_value = float(
        np.asarray(
            explanation.base_values
        ).reshape(-1)[0]
    )

    # Gradient Boosting SHAP explains
    # the raw class-1 decision score.

    raw_output = float(
        model.decision_function(X)[0]
    )

    reconstructed = (
        base_value + float(contributions.sum())
    )

    feature_results = []

    for feature, value, contribution in zip(
        FEATURES,
        values,
        contributions,
    ):

        contribution = float(contribution)

        if contribution > 0:
            direction = "Supports class 1"

        elif contribution < 0:
            direction = "Supports class 0"

        else:
            direction = "Neutral"

        feature_results.append({
            "feature": feature,
            "name": FEATURE_NAMES[feature],
            "reading": value,
            "shap_value": contribution,
            "importance": abs(contribution),
            "direction": direction,
        })

    feature_results.sort(
        key=lambda item: item["importance"],
        reverse=True,
    )

    return {
        "status": "success",
        "model": metadata["model_name"],
        "predicted_class": prediction,
        "predicted_class_name": predicted_class_name,

        "model_probability": float(
            probabilities[class_index]
        ),

        "class_probabilities": {
            str(label): float(probability)
            for label, probability in zip(
                classes,
                probabilities,
            )
        },

        "explanation_scale": "log_odds",
        "explained_class": 1,
        "base_value": base_value,
        "raw_model_output": raw_output,

        "shap_reconstructed_output": reconstructed,

        "additivity_verified": bool(
            np.isclose(
                reconstructed,
                raw_output,
                atol=1e-5,
            )
        ),

        "feature_contributions": feature_results,

        "most_influential_feature":
            feature_results[0]["name"],

        "class_mapping_verified": class_mapping_verified,

        "feature_units_verified": metadata.get(
            "feature_units_verified",
            False,
        ),

        "deployment_validated": metadata.get(
            "deployment_validated",
            False,
        ),

        "warnings": warnings,

        "validation_status": "Research prototype",
    }


# Local testing

if __name__ == "__main__":

    print("\nTEST 1: NORMAL SENSOR READINGS")

    result = explain_irrigation(
        soil_moisture=45,
        soil_temperature=20,
    )

    print(json.dumps(result, indent=4))

    print("\nTEST 2: OUT-OF-RANGE READINGS")

    result = explain_irrigation(
        soil_moisture=45,
        soil_temperature=28,
    )

    print(json.dumps(result, indent=4))

    print("\nIRRIGATION EXPLANATION COMPLETED")
