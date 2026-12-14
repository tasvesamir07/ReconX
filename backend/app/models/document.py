#!/usr/bin/env python3
"""Document model for ReconX file upload management.

Handles storage of uploaded authorization letters and other documents
with compression metadata for efficient storage and retrieval.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, Text
from sqlalchemy.sql import func

from app.database import Base


class Document(Base):
    """Database model for uploaded and compressed documents.
    
    Stores metadata about uploaded files including original/ compressed sizes,
    file type information, and ownership. Files themselves are stored in
    object storage (MinIO/S3) with only the key reference kept here.
    """
    
    __tablename__ = "documents"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Ownership
    user_id = Column(Integer, nullable=False, index=True)
    
    # File identification
    original_filename = Column(String(255), nullable=False)
    storage_key = Column(String(500), nullable=False, unique=True)
    mime_type = Column(String(100), nullable=False)
    
    # Size information (original vs compressed)
    original_size = Column(Integer, nullable=False)
    compressed_size = Column(Integer, nullable=False)
    compression_ratio = Column(Float, nullable=False)
    
    # Compression method used
    compression_method = Column(String(20), default="gzip", nullable=False)
    
    # Status and audit
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        default=func.now(),
        onupdate=func.now(),
    )
    
    # Audit fields
    is_active = Column(Integer, default=1, nullable=False)  # 1=active, 0=deleted
    
    # Relationship hints (not foreign key to avoid circular deps)
    # user relationship would be: user = relationship("User", back_populates="documents")