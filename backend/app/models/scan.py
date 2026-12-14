import uuid

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import utc_now


class Scan(Base):
    __tablename__ = "scans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True)
    requested_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    approved_asset_id = Column(UUID(as_uuid=True), ForeignKey("approved_assets.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    target_url = Column(String(500), nullable=False)
    resolved_ip = Column(String(45), nullable=True)
    preset = Column(String(50), nullable=False)  # normal, moderate, ultimate
    
    # status: draft, validating, queued, provisioning, running, stopping, completed, partial, cancelled, failed, rejected
    status = Column(String(50), default="queued", nullable=False, index=True)
    budget_seconds_snapshot = Column(Integer, nullable=False)
    
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    
    summary_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    organization = relationship("Organization", back_populates="scans")
    requester = relationship("User", back_populates="scans")
    approved_asset = relationship("ApprovedAsset", back_populates="scans")
    
    events = relationship("ScanEvent", back_populates="scan", cascade="all, delete-orphan", order_by="ScanEvent.sequence_number")
    check_runs = relationship("CheckRun", back_populates="scan", cascade="all, delete-orphan")
    evidence_items = relationship("Evidence", back_populates="scan", cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="scan", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="scan", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_scans_org_created", "organization_id", "created_at"),
    )

    @property
    def finding_count(self) -> int:
        return len(self.findings) if self.findings is not None else 0

    @property
    def has_report(self) -> bool:
        return bool(self.reports)

    @property
    def executive_summary(self):
        """Structured summary stored as JSON in summary_notes (see app.ai.summary)."""
        if not self.summary_notes:
            return None
        import json
        try:
            value = json.loads(self.summary_notes)
            return value if isinstance(value, dict) else None
        except ValueError:
            return None

class ScanEvent(Base):
    __tablename__ = "scan_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(UUID(as_uuid=True), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence_number = Column(Integer, nullable=False)
    event_type = Column(String(50), nullable=False)  # lifecycle, check_start, check_complete, evidence_collected, ai_decision, warning, error
    severity = Column(String(50), default="info", nullable=False)  # info, low, medium, high, critical
    message = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    scan = relationship("Scan", back_populates="events")

    __table_args__ = (
        UniqueConstraint("scan_id", "sequence_number", name="uq_scan_event_seq"),
        Index("ix_scan_events_scan_created", "scan_id", "created_at"),
    )

class CheckRun(Base):
    __tablename__ = "check_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(UUID(as_uuid=True), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True)
    capability_id = Column(String(100), nullable=False, index=True)
    status = Column(String(50), default="pending", nullable=False)  # pending, running, success, failed, timed_out, skipped
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    worker_id = Column(String(100), nullable=True)
    exit_code = Column(Integer, nullable=True)
    output_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    scan = relationship("Scan", back_populates="check_runs")
    evidence_items = relationship("Evidence", back_populates="check_run")


class ScanDeletionRequest(Base):
    """Pending or resolved request from an analyst to delete a scan."""

    __tablename__ = "scan_deletion_requests"

    id = Column(String, primary_key=True, default=lambda: f"delreq-{uuid.uuid4().hex[:8]}")
    scan_id = Column(String, nullable=False, index=True)
    scan_target = Column(String, nullable=False)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    requested_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String, default="pending", nullable=False, index=True)  # pending | approved | rejected
    reason = Column(Text, nullable=True)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

