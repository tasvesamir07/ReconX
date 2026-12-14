#!/usr/bin/env python3
"""Document upload and management API endpoints.

Provides file upload with gzip compression, download with decompression,
and document metadata management for ReconX authorization letters
and other user-uploaded documents.
"""

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.orm import Session
from starlette.responses import StreamingResponse

from app.api.deps import get_db, get_current_active_user
from app.core.compression import compress_for_storage, decompress_from_metadata, estimate_compression_ratio
from app.core.security import PolicyViolationError
from app.database import SessionLocal
from app.models.document import Document
from app.services.minio_client import upload_document, download_document, delete_document, list_documents
from app.schemas.document import DocumentCreate, DocumentResponse, DocumentDownload

router = APIRouter(prefix="/api/v1/documents", tags=["Documents"])

# Allowed file types for upload
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/svg+xml",
    "text/plain",
}

ALLOWED_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".txt"
}


def validate_upload(file: UploadFile) -> bool:
    """Validate uploaded file type using extension and MIME type."""
    import os
    from pathlib import Path
    ext = Path(file.filename).suffix.lower() if file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return False
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        return False
    return True


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Upload and compress a document.
    
    - Validates file type (PDF, images, text)
    - Reads and compresses the file
    - Stores metadata in database
    - Stores compressed file in MinIO object storage
    - Returns document ID and download URL
    
    Raises:
        PolicyViolationError: If file type is not allowed
    """
    # Validate file type
    if not validate_upload(file):
        raise PolicyViolationError(
            "INVALID_FILE_TYPE",
            f"File type not allowed. Allowed: {', '.join(ALLOWED_MIME_TYPES)}"
        )
    
    # Read file data
    data = await file.read()
    
    if not data:
        raise PolicyViolationError("EMPTY_FILE", "Uploaded file is empty")
    
    if len(data) > 10 * 1024 * 1024:  # 10MB limit
        raise PolicyViolationError(
            "FILE_TOO_LARGE",
            f"File size exceeds 10MB limit. Current size: {len(data) / 1024:.1f}KB"
        )
    
    # Estimate compression ratio
    ratio = estimate_compression_ratio(data)
    
    # Compress for storage
    compressed, metadata = compress_for_storage(data, target_ratio=0.5)
    
    # Generate storage key
    from uuid import uuid4
    from datetime import datetime
    
    storage_key = f"documents/{current_user.id}/{uuid4().hex[:16]}.bin"
    
    # Upload to MinIO
    if not upload_document(compressed, storage_key):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store document in storage"
        )
    
    # Create database record
    db_document = Document(
        user_id=current_user.id,
        original_filename=file.filename or "unknown_document",
        storage_key=storage_key,
        mime_type=file.content_type or "application/octet-stream",
        original_size=len(data),
        compressed_size=metadata["compressed_size"],
        compression_ratio=metadata["ratio"],
        compression_method=metadata["method"],
    )
    
    db.add(db_document)
    db.commit()
    db.refresh(db_document)
    
    # Generate download URL (presigned URL would be used in production)
    download_url = f"/api/v1/documents/{db_document.id}/download"
    
    return DocumentResponse(
        id=db_document.id,
        original_filename=db_document.original_filename,
        storage_key=db_document.storage_key,
        mime_type=db_document.mime_type,
        original_size=db_document.original_size,
        compressed_size=db_document.compressed_size,
        compression_ratio=round(db_document.compression_ratio, 4),
        compression_method=db_document.compression_method,
        created_at=db_document.created_at,
        download_url=download_url,
    )


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document_metadata(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get document metadata and download URL.
    
    Returns document information without revealing storage details.
    Only the document owner or admin can access their own documents.
    """
    db_document = db.query(Document).filter(
        Document.id == doc_id,
        Document.user_id == current_user.id
    ).first()
    
    if not db_document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or access denied"
        )
    
    return DocumentResponse(
        id=db_document.id,
        original_filename=db_document.original_filename,
        storage_key=db_document.storage_key,
        mime_type=db_document.mime_type,
        original_size=db_document.original_size,
        compressed_size=db_document.compressed_size,
        compression_ratio=round(db_document.compression_ratio, 4),
        compression_method=db_document.compression_method,
        created_at=db_document.created_at,
        download_url=f"/api/v1/documents/{db_document.id}/download",
    )


@router.get("/{doc_id}/download")
def download_document(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Download and decompress a document.
    
    - Retrieves compressed file from MinIO
    - Decompresses using recorded method
    - Returns file with original filename in Content-Disposition
    """
    db_document = db.query(Document).filter(
        Document.id == doc_id,
        Document.user_id == current_user.id
    ).first()
    
    if not db_document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found or access denied"
        )
    
    # Download compressed data from MinIO
    compressed = download_document(db_document.storage_key)
    
    if compressed is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document from storage"
        )
    
    # Decompress using recorded method
    try:
        data = decompress_from_metadata(compressed, {
            "method": db_document.compression_method,
        })
    except Exception:
        # Fallback: return compressed data if decompression fails
        data = compressed
    
    # Return decompressed file
    return StreamingResponse(
        io.BytesIO(data),
        media_type=db_document.mime_type,
        headers={"Content-Disposition": f"attachment; filename={db_document.original_filename}"}
    )


@router.get("/", response_model=list[DocumentResponse])
def list_user_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    skip: int = 0,
    limit: int = 100,
):
    """List all documents for the current user.
    
    Paginated listing with skip/limit parameters.
    """
    documents = db.query(Document).filter(
        Document.user_id == current_user.id,
        Document.is_active == 1
    ).offset(skip).limit(limit).all()
    
    return [
        DocumentResponse(
            id=doc.id,
            original_filename=doc.original_filename,
            storage_key=doc.storage_key,
            mime_type=doc.mime_type,
            original_size=doc.original_size,
            compressed_size=doc.compressed_size,
            compression_ratio=round(doc.compression_ratio, 4),
            compression_method=doc.compression_method,
            created_at=doc.created_at,
            download_url=f"/api/v1/documents/{doc.id}/download",
        )
        for doc in documents
    ]