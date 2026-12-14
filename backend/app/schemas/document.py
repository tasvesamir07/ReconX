#!/usr/bin/env python3
"""Pydantic schemas for Document model.

Defines JSON serialization/deserialization for document upload,
management, and download endpoints.
"""

from datetime import datetime
from pydantic import BaseModel, Field, validator
from typing import Optional


class DocumentCreate(BaseModel):
    """Schema for document creation (internal use)."""
    original_filename: str = Field(..., description="Original filename as uploaded")
    mime_type: str = Field(..., description="MIME type of the file")
    original_size: int = Field(..., ge=1, description="Original uncompressed size in bytes")
    compressed_size: int = Field(..., ge=1, description="Compressed size in bytes")
    compression_ratio: float = Field(..., ge=0.0, le=1.0, description="Compression ratio")
    compression_method: str = Field(..., description="Compression method used (gzip/zlib)")


class DocumentResponse(BaseModel):
    """Schema for document response to API consumer."""
    
    id: int
    original_filename: str
    storage_key: str = Field(..., description="Storage object key (not exposed publicly)")
    mime_type: str
    original_size: int
    compressed_size: int
    compression_ratio: float = Field(..., ge=0.0, le=1.0, description="Compressed/original size ratio")
    compression_method: str = Field(..., description="Compression algorithm used")
    created_at: Optional[datetime] = None
    download_url: str = Field(..., description="URL for downloading the document")
    
    model_config = {
        "from_attributes": True,
    }
    
    @validator("compression_ratio", pre=True)
    def normalize_ratio(cls, v):
        """Ensure compression ratio is between 0 and 1."""
        if v is not None:
            return max(0.0, min(1.0, float(v)))
        return 1.0


class DocumentDownload(BaseModel):
    """Schema for document download request."""
    document_id: int = Field(..., ge=1, description="ID of document to download")
    download_format: Optional[str] = Field(
        None, 
        description="Requested format (original or compressed)",
        pattern="^(original|compressed|auto)$"
    )
    
    @validator("download_format")
    def validate_format(cls, v):
        """Ensure download format is valid."""
        if v and v not in ("original", "compressed", "auto"):
            raise ValueError("download_format must be one of: original, compressed, auto")
        return v


class DocumentListResponse(BaseModel):
    """Schema for paginated document list response."""
    documents: list[DocumentResponse]
    total: int = Field(default=0, description="Total document count")
    page: int = Field(default=1, ge=1, description="Current page number")
    size: int = Field(default=100, ge=1, le=1000, description="Page size")
    pages: int = Field(default=1, ge=1, description="Total number of pages")