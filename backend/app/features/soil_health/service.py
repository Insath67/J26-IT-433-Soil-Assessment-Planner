from datetime import datetime
from typing import Dict, List, Optional
from fastapi import HTTPException
from app.features.soil_health.schemas import (
    SensorData,
    SoilSample,
    SoilAnalysisResult,
    DeviceStatus,
)
from app.database import get_soil_collection

def evaluate_nutrient_status(data: SensorData) -> Dict[str, str]:
    """Apply prototype reference bands only to measurements that were provided."""
    status = {}

    if data.nitrogen is not None:
        status["nitrogen"] = (
            "Deficient" if data.nitrogen < 30
            else "Sufficient" if data.nitrogen <= 50
            else "High"
        )
    if data.phosphorus is not None:
        status["phosphorus"] = (
            "Deficient" if data.phosphorus < 35
            else "Sufficient" if data.phosphorus <= 55
            else "High"
        )
    if data.potassium is not None:
        status["potassium"] = (
            "Deficient" if data.potassium < 40
            else "Sufficient" if data.potassium <= 70
            else "High"
        )
    if data.ph is not None:
        status["ph"] = (
            "Strongly Acidic" if data.ph < 5.5
            else "Moderately Acidic" if data.ph < 5.8
            else "Suitable" if data.ph <= 6.8
            else "Alkaline"
        )
    if data.moisture is not None:
        status["moisture"] = (
            "Low" if data.moisture < 50
            else "Optimal" if data.moisture <= 75
            else "Saturated"
        )
    if data.temperature is not None:
        status["temperature"] = (
            "Optimal" if 22 <= data.temperature <= 30
            else "Suboptimal"
        )
    if data.ec is not None:
        status["ec"] = "Normal" if data.ec <= 2.0 else "Saline Hazard"

    return status


def compute_fertility_index(data: SensorData) -> tuple[Optional[int], Optional[str]]:
    """Calculate the prototype score only when all four scored inputs exist."""
    if any(value is None for value in (data.ph, data.nitrogen, data.phosphorus, data.potassium)):
        return None, None

    score = 100

    # pH penalty
    if data.ph < 5.0 or data.ph > 7.5:
        score -= 20
    elif data.ph < 5.8 or data.ph > 6.8:
        score -= 10

    # N penalty
    if data.nitrogen < 30:
        score -= 15
    elif data.nitrogen > 70:
        score -= 8

    # P penalty
    if data.phosphorus < 35:
        score -= 18
    elif data.phosphorus > 75:
        score -= 8

    # K penalty
    if data.potassium < 40:
        score -= 14
    elif data.potassium > 90:
        score -= 8

    final_score = max(min(score, 100), 0)

    if final_score >= 80:
        rating = "High"
    elif final_score >= 60:
        rating = "Medium"
    else:
        rating = "Low"

    return final_score, rating


def get_all_samples() -> List[SoilSample]:
    collection = get_soil_collection()

    documents = collection.find(
        {},
        {"_id": 0}
    ).sort("timestamp", -1)

    return [
        SoilSample(**document)
        for document in documents
    ]


def get_sample_by_id(
    sample_id: str
) -> Optional[SoilSample]:

    collection = get_soil_collection()

    document = collection.find_one(
        {"sampleId": sample_id},
        {"_id": 0}
    )

    if document is None:
        return None

    return SoilSample(**document)


def delete_sample(sample_id: str) -> bool:
    result = get_soil_collection().delete_one({"sampleId": sample_id})
    return result.deleted_count > 0


def get_latest_sample() -> Optional[SoilSample]:
    collection = get_soil_collection()

    document = collection.find_one(
        {},
        {"_id": 0},
        sort=[("timestamp", -1)]
    )

    if document is None:
        return None

    return SoilSample(**document)


def save_sample(sample: SoilSample) -> SoilSample:
    collection = get_soil_collection()

    sample.nutrientStatus = evaluate_nutrient_status(sample.sensorData)
    score, rating = compute_fertility_index(sample.sensorData)
    sample.fertilityScore = score
    sample.fertilityStatus = rating

    now = datetime.now()

    if not sample.timestamp:
        sample.timestamp = now

    if not sample.date:
        sample.date = now.strftime("%d/%m/%Y")

    if not sample.time:
        sample.time = now.strftime("%I:%M %p")

    # Convert Pydantic object into MongoDB document
    document = sample.model_dump(mode="python")

    # Save new sample or update existing sample
    collection.update_one(
        {"sampleId": sample.sampleId},
        {"$set": document},
        upsert=True
    )

    return sample


def analyze_sample(sample_id: str) -> SoilAnalysisResult:
    sample = get_sample_by_id(sample_id)
    if not sample:
        raise HTTPException(
            status_code=404,
            detail=f"Soil sample '{sample_id}' not found"
        )

    nutrients = evaluate_nutrient_status(sample.sensorData)
    score, rating = compute_fertility_index(sample.sensorData)

    summary = (
        "This is a research-only assessment using prototype reference ranges. "
        "It is not a field-validated fertilizer or crop recommendation."
    )
    if score is None:
        summary += " A composite fertility score is unavailable because required measurements are missing."
    else:
        summary += f" Prototype class: {rating}; prototype score: {score}/100."

    return SoilAnalysisResult(
        sampleId=sample.sampleId,
        fertilityStatus=rating,
        fertilityScore=score,
        nutrientStatus=nutrients,
        recommendations={"summary": summary, "fertilizers": []},
        cropRecommendations=[],
    )


def get_device_telemetry() -> DeviceStatus:
    return DeviceStatus(status="unconfigured")
