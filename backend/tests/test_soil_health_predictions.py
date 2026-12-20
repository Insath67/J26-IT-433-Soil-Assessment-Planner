import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from app.features.soil_health import explain_fertility, explain_irrigation


class PredictionModel:
    def __init__(self, classes, prediction, probabilities):
        self.classes_ = np.asarray(classes)
        self.prediction = prediction
        self.probabilities = np.asarray([probabilities])

    def predict(self, _):
        return np.asarray([self.prediction])

    def predict_proba(self, _):
        return self.probabilities

    def decision_function(self, _):
        return np.asarray([0.25])


class PredictionLabelTests(unittest.TestCase):
    def test_unmapped_fertility_class_is_not_guessed(self):
        model = PredictionModel([0, 1, 2], 1, [0.1, 0.8, 0.1])
        explanation = SimpleNamespace(
            values=np.zeros((1, 4, 3)),
            base_values=np.asarray([[0.1, 0.8, 0.1]]),
        )
        resources = (model, {"model_name": "Test classifier"}, lambda _: explanation)

        with patch.object(explain_fertility, "load_resources", return_value=resources):
            result = explain_fertility.explain_fertility(40, 35, 50, 6.2)

        self.assertEqual(result["predicted_class"], 1)
        self.assertIsNone(result["predicted_class_name"])
        self.assertFalse(result["class_mapping_verified"])

    def test_irrigation_label_uses_metadata_and_preserves_verification_flag(self):
        model = PredictionModel([0, 1], 1, [0.2, 0.8])
        explanation = SimpleNamespace(
            values=np.zeros((1, 2)),
            base_values=np.asarray([0.25]),
        )
        metadata = {
            "model_name": "Test classifier",
            "training_feature_ranges": {
                "soil_moisture": {"min": 0, "max": 82},
                "soil_temperature": {"min": 12, "max": 25},
            },
            "class_mapping": {"0": "Irrigation OFF", "1": "Irrigation ON"},
            "class_mapping_verified": False,
        }
        resources = (model, metadata, lambda _: explanation)

        with patch.object(explain_irrigation, "load_resources", return_value=resources):
            result = explain_irrigation.explain_irrigation(60, 20)

        self.assertEqual(result["predicted_class_name"], "Irrigation ON")
        self.assertFalse(result["class_mapping_verified"])


if __name__ == "__main__":
    unittest.main()
