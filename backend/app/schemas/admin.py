from typing import Dict

from pydantic import BaseModel, Field


class PresetPolicy(BaseModel):
    budget_seconds: int = Field(..., ge=30, le=3600)
    max_concurrency: int = Field(..., ge=1, le=10)


class PolicyUpdateRequest(BaseModel):
    presets: Dict[str, PresetPolicy]
