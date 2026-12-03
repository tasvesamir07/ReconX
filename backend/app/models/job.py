import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import utc_now


class ScanJob(Base):
    """Durable PostgreSQL-backed job queue entry for scan execution."""

    __tablename__ = "scan_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("scans.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    # status: queued | running | completed | failed | cancelled
    status = Column(String(32), default="queued", nullable=False, index=True)
    attempts = Column(Integer, default=0, nullable=False)
    max_attempts = Column(Integer, default=3, nullable=False)
    available_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    locked_at = Column(DateTime(timezone=True), nullable=True)
    locked_by = Column(String(120), nullable=True)
    heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    scan = relationship("Scan")

    __table_args__ = (
        Index("ix_scan_jobs_claim", "status", "available_at"),
    )
