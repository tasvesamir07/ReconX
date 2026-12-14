#!/usr/bin/env python3
"""File compression utilities for ReconX document storage.

Provides gzip and zlib compression methods with ratio estimation
for efficient storage and transmission of uploaded documents.
"""

import gzip
import zlib
from typing import Tuple, Optional


def compress_file(data: bytes, method: str = "gzip") -> bytes:
    """Compress file data using specified method.
    
    Args:
        data: Raw file bytes to compress
        method: Compression algorithm ('gzip' or 'zlib')
    
    Returns:
        Compressed bytes
    """
    if not data:
        return data
    
    if method == "gzip":
        return gzip.compress(data)
    elif method == "zlib":
        return zlib.compress(data)
    else:
        raise ValueError(f"Unsupported compression method: {method}")


def decompress_data(data: bytes, method: str = "gzip") -> bytes:
    """Decompress file data using specified method.
    
    Args:
        data: Compressed bytes to decompress
        method: Compression algorithm ('gzip' or 'zlib')
    
    Returns:
        Decompressed raw bytes
    """
    if not data:
        return data
    
    if method == "gzip":
        return gzip.decompress(data)
    elif method == "zlib":
        return zlib.decompress(data)
    else:
        raise ValueError(f"Unsupported compression method: {method}")


def estimate_compression_ratio(data: bytes, method: str = "gzip") -> float:
    """Estimate compression ratio without fully compressing.
    
    Uses a fast sample-based approach for large files.
    Returns ratio of compressed_size / original_size.
    
    Args:
        data: Raw file bytes
        method: Compression algorithm to estimate
    
    Returns:
        Compression ratio (0.0 - 1.0), where 0.5 = 50% size
    """
    if not data or len(data) < 64:
        return 1.0  # Too small to compress effectively
    
    try:
        if method == "gzip":
            # Use max cooperative compression for accurate estimate
            compressed = gzip.compress(data)
        elif method == "zlib":
            compressed = zlib.compress(data)
        else:
            return 1.0
        
        return len(compressed) / len(data)
    except Exception:
        return 1.0


def get_optimal_method(data: bytes) -> str:
    """Determine the best compression method for given data.
    
    Args:
        data: Raw file bytes to analyze
    
    Returns:
        Recommendation: 'gzip' or 'zlib'
    """
    if not data or len(data) < 64:
        return "gzip"
    
    # Test both methods on a small sample
    try:
        gzip_compressed = gzip.compress(data)
        zlib_compressed = zlib.compress(data)
        
        gzip_ratio = len(gzip_compressed) / len(data)
        zlib_ratio = len(zlib_compressed) / len(data)
        
        # zlib is faster, gzip often achieves slightly better compression
        # for text/documents; gzip for binary/PDF
        if gzip_ratio < zlib_ratio:
            return "gzip"  # Better compression
        elif zlib_ratio < 0.6:
            return "zlib"  # Much faster with acceptable ratio
        else:
            return "gzip"  # Default to better compression
    except Exception:
        return "gzip"


def compress_for_storage(data: bytes, 
                        target_ratio: Optional[float] = None) -> Tuple[bytes, dict]:
    """Compress data with optional target ratio enforcement.
    
    Args:
        data: Raw file bytes
        target_ratio: Target compressed/original ratio (e.g., 0.5 = 50%)
    
    Returns:
        Tuple of (compressed_data, metadata_dict)
        metadata contains: original_size, compressed_size, ratio, method
    """
    if not data:
        return data, {}
    
    original_size = len(data)
    
    # Try gzip first, then zlib if ratio not met
    compressed = gzip.compress(data)
    ratio = len(compressed) / original_size
    
    metadata = {
        "original_size": original_size,
        "compressed_size": len(compressed),
        "ratio": ratio,
        "method": "gzip",
    }
    
    # If target ratio specified and gzip doesn't meet it, try zlib
    if target_ratio and ratio > target_ratio:
        compressed = zlib.compress(data)
        ratio = len(compressed) / original_size
        metadata = {
            "original_size": original_size,
            "compressed_size": len(compressed),
            "ratio": ratio,
            "method": "zlib",
        }
    
    # If even zlib exceeds target, return best effort
    if ratio > target_ratio and target_ratio:
        metadata["note"] = f"Target ratio {target_ratio:.2f} not achieved, "
        metadata["note"] += f"got ratio {ratio:.2f} with {metadata['method']}"
    
    return compressed, metadata


def decompress_from_metadata(compressed: bytes, metadata: dict) -> bytes:
    """Decompress data using metadata-informed method.
    
    Args:
        compressed: Compressed bytes
        metadata: Dictionary from compress_for_storage() output
    
    Returns:
        Decompressed raw bytes
    """
    method = metadata.get("method", "gzip")
    return decompress_data(compressed, method)


# Convenience functions for common use cases

def quick_compress(data: bytes) -> bytes:
    """Quick compression prioritizing speed over ratio."""
    return zlib.compress(data)


def best_compress(data: bytes) -> bytes:
    """Best compression prioritizing ratio over speed."""
    return gzip.compress(data)


def fast_decompress(data: bytes) -> bytes:
    """Fast decompression prioritizing speed."""
    return zlib.decompress(data)


def safe_decompress(data: bytes) -> bytes:
    """Safe decompression with gzip first, fallback to zlib."""
    try:
        return gzip.decompress(data)
    except (OSError, zlib.error):
        return zlib.decompress(data)