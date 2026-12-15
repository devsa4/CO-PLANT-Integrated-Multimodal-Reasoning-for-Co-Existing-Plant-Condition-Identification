"""Validated JSON contracts for model input and farmer healthcard output."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


SoilStatus = Literal[
    "low", "marginal", "adequate", "high", "medium", "alkaline", "acidic",
    "neutral", "normal", "critical", "injurious", "deficient", "sufficient",
    "unassessed",
]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Prediction(ContractModel):
    disease: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class Visual(ContractModel):
    predictions: List[Prediction] = Field(min_length=1)


class SoilParameter(ContractModel):
    name: str = Field(min_length=1)
    value: float
    unit: str = ""
    status: SoilStatus


class Soil(ContractModel):
    fertility_class: str = Field(min_length=1)
    parameters: List[SoilParameter] = Field(default_factory=list)


class HealthcardInput(ContractModel):
    """One model report; soil results may be omitted."""

    report_id: str = Field(min_length=1)
    crop: str = Field(min_length=1)
    visual: Visual
    soil: Optional[Soil] = None


class Diagnosis(ContractModel):
    disease: str
    confidence: float = Field(ge=0, le=1)
    interpretation: Literal["suspected", "possible", "photo_needed", "healthy"]


class Assessment(ContractModel):
    disease: str
    soil_limitations: List[str] = Field(default_factory=list)
    coexistence: str


class Concern(ContractModel):
    title: str
    note: str


class Actions(ContractModel):
    disease_management: List[str] = Field(default_factory=list)
    soil_nutrient_management: List[str] = Field(default_factory=list)


class Source(ContractModel):
    document: str
    organisation: Optional[str] = None
    year: Optional[int] = None
    page: Optional[int] = None
    url: Optional[str] = None
    passage: str


class HealthcardOutput(ContractModel):
    """Stable JSON shape for Express and the CO-PLANT client."""

    report_id: str
    date: str
    crop: str
    status: Literal["looks_healthy", "needs_attention", "retake_photo"]
    diagnosis: Diagnosis
    assessment: Assessment
    concerns: List[Concern] = Field(default_factory=list)
    actions: Actions
    soil_fertility_class: Optional[str] = None
    soil_results: List[SoilParameter] = Field(default_factory=list)
    follow_up: str
    sources: List[Source] = Field(default_factory=list)
    missing_guidance: List[str] = Field(default_factory=list)
    guidance_note: Optional[str] = None
