#!/usr/bin/env python3
"""MinIO client for ReconX document storage.

Provides secure object storage for compressed documents with
lifecycle management and error handling.
"""

import io
import os
from minio import Minio
from minio.error import MinioError

# MinIO configuration - these should be set via environment variables
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_SECURE = os.getenv("MINIO_SECURE", "False").lower() == "true"
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "reconx-documents")


def get_minio_client():
    """Get or create MinIO client instance."""
    return Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE,
    )


def ensure_bucket():
    """Create bucket if it doesn't exist."""
    client = get_minio_client()
    try:
        if not client.bucket_exists(MINIO_BUCKET):
            client.make_bucket(MINIO_BUCKET)
            print(f"Created bucket: {MINIO_BUCKET}")
    except MinioError as e:
        print(f"Bucket creation error: {e}")
        raise


def upload_document(compressed_data: bytes, object_name: str) -> bool:
    """Upload compressed document to MinIO.
    
    Args:
        compressed_data: Gzip-compressed file bytes
        object_name: Storage key (e.g., "documents/user123/abc123.bin")
    
    Returns:
        True if upload successful
    """
    try:
        client = get_minio_client()
        client.put_object(
            bucket_name=MINIO_BUCKET,
            object_name=object_name,
            data=io.BytesIO(compressed_data),
            length=len(compressed_data),
            content_type="application/gzip",
        )
        return True
    except MinioError as e:
        print(f"MinIO upload error: {e}")
        return False


def download_document(object_name: str) -> bytes:
    """Download compressed document from MinIO.
    
    Args:
        object_name: Storage key
    
    Returns:
        Compressed bytes, or None on failure
    """
    try:
        client = get_minio_client()
        response = client.get_object(MINIO_BUCKET, object_name)
        data = response.read()
        return data
    except MinioError as e:
        print(f"MinIO download error: {e}")
        return None


def delete_document(object_name: str) -> bool:
    """Delete document from MinIO storage.
    
    Args:
        object_name: Storage key
    
    Returns:
        True if deletion successful
    """
    try:
        client = get_minio_client()
        client.remove_object(MINIO_BUCKET, object_name)
        return True
    except MinioError as e:
        print(f"MinIO delete error: {e}")
        return False


def list_documents(prefix: str = "") -> list:
    """List documents with optional prefix filter.
    
    Args:
        prefix: Filter objects by this prefix
    
    Returns:
        List of object names
    """
    try:
        client = get_minio_client()
        objects = client.list_objects(MINIO_BUCKET, prefix=prefix, recursive=True)
        return [obj.object_name for obj in objects]
    except MinioError as e:
        print(f"MinIO list error: {e}")
        return []


# Initialize bucket on module import
ensure_bucket()