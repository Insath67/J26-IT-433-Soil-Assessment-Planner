import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app.features.soil_health.augment_irrigation_v2_dataset import (
    FEATURES,
    TARGET,
    build_augmented_dataset,
)


class IrrigationAugmentationTests(unittest.TestCase):
    def test_builds_requested_rows_and_preserves_binary_status_mapping(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / "source.xlsx"
            output_path = temp_path / "augmented.xlsx"
            summary_path = temp_path / "summary.json"
            distribution_path = temp_path / "distribution.csv"

            source = pd.DataFrame(
                {
                    "Time": pd.date_range(
                        "2023-01-01",
                        periods=30,
                        freq="5min",
                    ),
                    "crop type": ["Rice"] * 30,
                    "Soil Moisture": [
                        20 + index % 8 for index in range(30)
                    ],
                    "Soil Tempertuer": [
                        15 + index % 5 for index in range(30)
                    ],
                    "irrigation ": [index % 2 for index in range(30)],
                }
            )
            source.to_excel(source_path, index=False)

            augmented = build_augmented_dataset(
                source_path=source_path,
                output_path=output_path,
                target_rows=40,
                summary_path=summary_path,
                distribution_path=distribution_path,
            )
            self.assertTrue(output_path.exists())
            self.assertTrue(summary_path.exists())
            self.assertTrue(distribution_path.exists())

        self.assertEqual(len(augmented), 40)
        self.assertEqual(
            augmented["record_origin"].value_counts().to_dict(),
            {"original": 30, "synthetic": 10},
        )
        self.assertTrue(
            augmented["irrigation"].eq(
                augmented[TARGET].map({0: "OFF", 1: "ON"})
            ).all()
        )

        synthetic = augmented.loc[
            augmented["record_origin"] == "synthetic"
        ]
        self.assertTrue(
            synthetic["data_partition"].isin(
                ["synthetic_train", "synthetic_test"]
            ).all()
        )
        self.assertTrue(
            synthetic["synthetic_split"].isin(["train", "test"]).all()
        )

        original_training = augmented.loc[
            augmented["data_partition"] == "original_train"
        ]
        for feature in FEATURES:
            self.assertGreaterEqual(
                synthetic[feature].min(),
                original_training[feature].min(),
            )
            self.assertLessEqual(
                synthetic[feature].max(),
                original_training[feature].max(),
            )

if __name__ == "__main__":
    unittest.main()
