from typing import Literal, Optional
from pydantic import BaseModel, Field


class IcpInput(BaseModel):
    offer: str = Field(..., min_length=3)
    industries: Optional[str] = ""
    notes: Optional[str] = ""


class BreakdownCategory(BaseModel):
    score: int = Field(..., ge=0, le=35)
    max: int
    reason: str


class ScoreBreakdown(BaseModel):
    industry_fit: BreakdownCategory
    tech_gap_opportunity: BreakdownCategory
    growth_signals: BreakdownCategory


class PainPoint(BaseModel):
    title: str
    evidence: str
    impact: str


class IcpScore(BaseModel):
    fit_score: int = Field(..., ge=1, le=100)
    fit_label: Literal["hot", "warm", "cold"]
    breakdown: ScoreBreakdown
    top_pain_points: list[PainPoint] = Field(..., min_length=3, max_length=3)
    recommended_pitch_angle: str
