import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.features.soil_health.router import router


class InMemoryCollection:
    def __init__(self):
        self.documents = []

    def find(self, query, projection):
        return Cursor(list(self.documents))

    def find_one(self, query, projection, sort=None):
        documents = self.documents
        if "sampleId" in query:
            documents = [
                document for document in documents
                if document["sampleId"] == query["sampleId"]
            ]
        if sort:
            field, direction = sort[0]
            documents = sorted(
                documents,
                key=lambda document: document.get(field) or "",
                reverse=direction < 0,
            )
        return documents[0] if documents else None

    def update_one(self, query, update, upsert=False):
        document = update["$set"]
        for index, existing in enumerate(self.documents):
            if existing["sampleId"] == query["sampleId"]:
                self.documents[index] = document
                return
        if upsert:
            self.documents.append(document)

    def delete_one(self, query):
        before = len(self.documents)
        self.documents = [
            document for document in self.documents
            if document["sampleId"] != query["sampleId"]
        ]
        return type("DeleteResult", (), {"deleted_count": before - len(self.documents)})()


class Cursor(list):
    def sort(self, field, direction=-1):
        super().sort(
            key=lambda document: document.get(field) or "",
            reverse=direction < 0,
        )
        return self


class SoilHealthIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.collection = InMemoryCollection()
        self.database_patch = patch(
            "app.features.soil_health.service.get_soil_collection",
            return_value=self.collection,
        )
        self.database_patch.start()
        self.addCleanup(self.database_patch.stop)

        app = FastAPI()
        app.include_router(router, prefix="/api")
        self.client = TestClient(app)

    def test_partial_measurements_are_persisted_without_invented_values(self):
        response = self.client.post(
            "/api/soil-health/samples",
            json={
                "sampleId": "SL-100",
                "location": "Kegalle",
                "sensorData": {"nitrogen": 28, "ph": 6.2},
            },
        )

        self.assertEqual(response.status_code, 200)
        sample = response.json()
        self.assertEqual(sample["sensorData"]["nitrogen"], 28)
        self.assertIsNone(sample["sensorData"]["moisture"])
        self.assertEqual(sample["nutrientStatus"], {"nitrogen": "Deficient", "ph": "Suitable"})
        self.assertIsNone(sample["fertilityScore"])

        listed = self.client.get("/api/soil-health/samples")
        retrieved = self.client.get("/api/soil-health/samples/SL-100")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["sampleId"] for item in listed.json()], ["SL-100"])
        self.assertEqual(retrieved.json()["sampleId"], "SL-100")

    def test_analysis_omits_unvalidated_crop_and_fertilizer_advice(self):
        created = self.client.post(
            "/api/soil-health/samples",
            json={
                "sampleId": "SL-101",
                "sensorData": {
                    "nitrogen": 40,
                    "phosphorus": 42,
                    "potassium": 50,
                    "ph": 6.2,
                },
            },
        )
        self.assertEqual(created.status_code, 200)

        response = self.client.get("/api/soil-health/analysis/SL-101")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["recommendations"]["fertilizers"], [])
        self.assertEqual(response.json()["cropRecommendations"], [])
        self.assertIn("not a field-validated", response.json()["recommendations"]["summary"])

    def test_delete_and_empty_latest_sensor_response_are_explicit(self):
        missing_sensor = self.client.get("/api/soil-health/sensors/latest")
        self.assertEqual(missing_sensor.status_code, 404)

        self.client.post(
            "/api/soil-health/samples",
            json={"sampleId": "SL-102", "sensorData": {"ph": 6.5}},
        )
        deleted = self.client.delete("/api/soil-health/samples/SL-102")
        missing_sample = self.client.get("/api/soil-health/samples/SL-102")

        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(missing_sample.status_code, 404)

    def test_device_status_does_not_report_unconfigured_hardware_online(self):
        response = self.client.get("/api/soil-health/device/status")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "unconfigured")
        self.assertEqual(response.json()["sensors"], [])


if __name__ == "__main__":
    unittest.main()
