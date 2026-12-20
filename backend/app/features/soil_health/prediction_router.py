import json
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .explain_fertility import explain_fertility
from .explain_irrigation import explain_irrigation


router = APIRouter(
    prefix="/soil-health",
    tags=["Soil Health Predictions"]
)

REPORT_DIR = (
    Path(__file__).resolve().parent
    / "reports"
    / "global_shap"
)

_prediction_lock = Lock()


# ==========================================
# INPUT SCHEMAS
# ==========================================

class FertilityInput(BaseModel):
    nitrogen: float = Field(..., ge=0, allow_inf_nan=False)
    phosphorus: float = Field(..., ge=0, allow_inf_nan=False)
    potassium: float = Field(..., ge=0, allow_inf_nan=False)
    ph: float = Field(..., ge=0, le=14, allow_inf_nan=False)


class IrrigationInput(BaseModel):
    soil_moisture: float = Field(
        ..., ge=0, le=100, allow_inf_nan=False
    )
    soil_temperature: float = Field(
        ..., allow_inf_nan=False
    )


class CombinedInput(FertilityInput, IrrigationInput):
    pass


# ==========================================
# PREDICTION FUNCTIONS
# ==========================================

def run_fertility(data: FertilityInput):
    try:
        with _prediction_lock:
            return explain_fertility(
                data.nitrogen,
                data.phosphorus,
                data.potassium,
                data.ph
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc


def run_irrigation(data: IrrigationInput):
    try:
        with _prediction_lock:
            return explain_irrigation(
                data.soil_moisture,
                data.soil_temperature
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc


# ==========================================
# FERTILITY PREDICTION API
# ==========================================

@router.post("/predict/fertility")
def predict_fertility(data: FertilityInput):
    return run_fertility(data)


# ==========================================
# IRRIGATION PREDICTION API
# ==========================================

@router.post("/predict/irrigation")
def predict_irrigation(data: IrrigationInput):
    return run_irrigation(data)


# ==========================================
# COMBINED PREDICTION API
# ==========================================

@router.post("/predict/combined")
def predict_combined(data: CombinedInput):
    return {
        "fertility": run_fertility(data),
        "irrigation": run_irrigation(data),
        "validation_status": "Research prototype"
    }


# ==========================================
# GLOBAL SHAP API
# ==========================================

@router.get("/explain/global")
def global_explanation():
    try:
        return {
            "fertility": json.loads(
                (REPORT_DIR / "fertility_global_shap.json")
                .read_text(encoding="utf-8")
            ),
            "irrigation": json.loads(
                (REPORT_DIR / "irrigation_v2_global_shap.json")
                .read_text(encoding="utf-8")
            )
        }

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Global SHAP reports unavailable."
        ) from exc