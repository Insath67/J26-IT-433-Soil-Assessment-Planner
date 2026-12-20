from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime


class SensorData(BaseModel):
    ph: Optional[float] = Field(default=None, ge=0, le=14, description="Soil pH value (0-14)")
    nitrogen: Optional[float] = Field(default=None, ge=0, description="Available Nitrogen (N) in mg/kg")
    phosphorus: Optional[float] = Field(default=None, ge=0, description="Available Phosphorus (P) in mg/kg")
    potassium: Optional[float] = Field(default=None, ge=0, description="Available Potassium (K) in mg/kg")
    moisture: Optional[float] = Field(default=None, ge=0, le=100, description="Volumetric moisture content (%)")
    temperature: Optional[float] = Field(default=None, description="Soil temperature in degrees Celsius")
    ec: Optional[float] = Field(default=None, ge=0, description="Electrical Conductivity in mS/cm")
    humidity: Optional[float] = Field(default=None, ge=0, le=100, description="Air humidity (%)")
    rainfall: Optional[float] = Field(default=None, ge=0, description="Rainfall for the training period (mm)")


class SoilSample(BaseModel):
    sampleId: str = Field(description="Unique identifier for the sample, e.g. KG-001")
    location: Optional[str] = Field(default=None, description="Sampling location / Agro-Ecological Zone")
    district: Optional[str] = None
    regionDetails: Optional[str] = None
    soilType: Optional[str] = None
    soilColor: Optional[str] = None
    samplingDepth: Optional[str] = None
    timestamp: Optional[datetime] = None
    date: Optional[str] = None
    time: Optional[str] = None
    sensorData: SensorData
    imageAnalysis: Optional[Dict[str, Any]] = None
    nutrientStatus: Optional[Dict[str, str]] = None
    fertilityStatus: Optional[str] = None
    fertilityScore: Optional[int] = None
    confidence: Optional[str] = None


class SoilAnalysisResult(BaseModel):
    sampleId: str
    fertilityStatus: Optional[str]
    fertilityScore: Optional[int]
    nutrientStatus: Dict[str, str]
    recommendations: Dict[str, Any]
    cropRecommendations: List[Dict[str, Any]]


class DeviceStatus(BaseModel):
    nodeId: Optional[str] = None
    station: Optional[str] = None
    microcontroller: Optional[str] = None
    status: str
    batteryLevel: Optional[int] = None
    wifiSignal: Optional[str] = None
    activeSensors: Optional[int] = None
    lastPing: Optional[str] = None
    sensors: List[Dict[str, str]] = Field(default_factory=list)
