
from pathlib import Path
from functools import lru_cache
import json

import joblib
import numpy as np
import pandas as pd
import shap


BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"

MODEL_PATH = MODEL_DIR / "fertility_model.joblib"
METADATA_PATH = MODEL_DIR / "fertility_model_metadata.json"

FEATURES = ["N", "P", "K", "pH"]

FEATURE_NAMES = {
    "N": "Nitrogen",
    "P": "Phosphorus",
    "K": "Potassium",
    "pH": "Soil pH",
}


# Load model and SHAP explainer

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


# Generate fertility prediction and explanation

def explain_fertility(
    nitrogen,
    phosphorus,
    potassium,
    ph,
):

    model, metadata, explainer = load_resources()

    values = [
        float(nitrogen),
        float(phosphorus),
        float(potassium),
        float(ph),
    ]

    if not np.isfinite(values).all():
        raise ValueError("Invalid sensor readings.")

    if any(value < 0 for value in values[:3]):
        raise ValueError("NPK cannot be negative.")

    if not 0 <= values[3] <= 14:
        raise ValueError("Invalid soil pH.")

    X = pd.DataFrame(
        [values],
        columns=FEATURES,
    )

    prediction = model.predict(X)[0]

    probabilities = model.predict_proba(X)[0]

    classes = list(model.classes_)

    class_index = classes.index(prediction)

    # Explain the predicted class

    explanation = explainer(X)

    shap_values = np.asarray(
        explanation.values
    )

    if shap_values.ndim != 3:
        raise ValueError(
            "Unexpected multiclass SHAP shape."
        )

    contributions = shap_values[
        0, :, class_index
    ]

    base_value = float(
        explanation.base_values[0, class_index]
    )

    feature_results = []

    for feature, value, contribution in zip(
        FEATURES,
        values,
        contributions,
    ):

        contribution = float(contribution)

        if contribution > 0:
            direction = "Supports prediction"

        elif contribution < 0:
            direction = "Opposes prediction"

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

    reconstructed = (
        base_value + float(contributions.sum())
    )

    predicted_probability = float(
        probabilities[class_index]
    )
    class_mapping = metadata.get("class_mapping", {})
    predicted_class_name = class_mapping.get(str(int(prediction)))
    class_mapping_verified = (
        metadata.get("class_mapping_verified") is True
        and predicted_class_name is not None
    )

    return {
        "status": "success",
        "model": metadata["model_name"],
        "predicted_class": int(prediction),
        "predicted_class_name": predicted_class_name,

        "model_probability": predicted_probability,

        "class_probabilities": {
            str(label): float(probability)
            for label, probability in zip(
                classes,
                probabilities,
            )
        },

        "explanation_scale": "probability",
        "base_value": base_value,

        "shap_reconstructed_output": reconstructed,

        "additivity_verified": bool(
            np.isclose(
                reconstructed,
                predicted_probability,
                atol=1e-5,
            )
        ),

        "feature_contributions": feature_results,

        "most_influential_feature":
            feature_results[0]["name"],

        "class_mapping_verified": class_mapping_verified,

        "validation_status": "Research prototype",
    }


# Local testing

if __name__ == "__main__":

    result = explain_fertility(
        nitrogen=40,
        phosphorus=15,
        potassium=100,
        ph=6.2,
    )

    print("\nFERTILITY SHAP EXPLANATION")

    print(
        json.dumps(
            result,
            indent=4,
        )
    )

    print("\nFERTILITY EXPLANATION COMPLETED")
