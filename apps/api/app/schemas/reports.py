"""Pydantic v2 schemas for reports, findings, NVD versions, evidence, and two-scan diff."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.db.models import SeverityLevel


class EvidencePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scan_id: uuid.UUID
    step_id: uuid.UUID
    tool_name: str
    summary: str
    structured_data: dict
    sha256_digest: str
    created_at: datetime


class FindingPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scan_id: uuid.UUID
    title: str
    severity: SeverityLevel
    confidence: float
    is_uncertain: bool
    what_we_saw: str
    why_it_matters: str
    how_to_fix: dict
    evidence_ids: list[str]
    cve_matches: list[dict]
    is_fixed: bool
    created_at: datetime


class ScanTraceStep(BaseModel):
    step_index: int
    tool_name: str
    status: str
    gate_denied: str | None
    rationale: str


class ReportBundlePublic(BaseModel):
    id: uuid.UUID
    scan_id: uuid.UUID
    target_url: str
    completeness: str
    completeness_reason: str | None
    executive_summary: list[dict]
    detected_versions: list[dict]
    findings: list[FindingPublic]
    evidences: list[EvidencePublic]
    scan_trace: list[ScanTraceStep]
    created_at: datetime


class ScanDiffResponse(BaseModel):
    scan_a_id: uuid.UUID
    scan_b_id: uuid.UUID
    new_findings: list[FindingPublic]
    resolved_findings: list[FindingPublic]
    unchanged_findings: list[FindingPublic]
