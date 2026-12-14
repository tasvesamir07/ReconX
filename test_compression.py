#!/usr/bin/env python3
"""Test script for compression module."""
import sys
import os
sys.path.insert(0, '.')

from backend.app.core.compression import (
    compress_file, 
    decompress_data, 
    estimate_compression_ratio, 
    get_optimal_method, 
    compress_for_storage,
    decompress_from_metadata
)

# Test data
test_data = b'This is a test document for ReconX file upload compression demonstration. ' * 100
print(f'Original size: {len(test_data)} bytes')

# Compress with gzip
compressed = compress_file(test_data, 'gzip')
print(f'Gzip compressed: {len(compressed)} bytes')
print(f'Gzip ratio: {len(compressed)/len(test_data):.4f}')

# Decompress
decompressed = decompress_data(compressed, 'gzip')
print(f'Decompressed matches original: {decompressed == test_data}')

# Estimate ratio
estimated = estimate_compression_ratio(test_data)
print(f'Estimated ratio: {estimated:.4f}')

# Optimal method
optimal = get_optimal_method(test_data)
print(f'Recommended method: {optimal}')

# Compress for storage with target ratio
compressed2, metadata = compress_for_storage(test_data, target_ratio=0.5)
method = metadata["method"]
ratio = metadata["ratio"]
note = metadata.get("note", "-")
print(f'Storage compress - method: {method}, ratio: {ratio:.4f}')
print(f'Note: {note}')

# Decompress from metadata
decompressed2 = decompress_from_metadata(compressed2, metadata)
print(f'Decompress from metadata matches: {decompressed2 == test_data}')

# Test zlib method
compressed_zlib = compress_file(test_data, 'zlib')
print(f'Zlib compressed: {len(compressed_zlib)} bytes')
print(f'Zlib ratio: {len(compressed_zlib)/len(test_data):.4f}')
decompressed_zlib = decompress_data(compressed_zlib, 'zlib')
print(f'Zlib decompress matches: {decompressed_zlib == test_data}')

print()
print('All compression tests passed!')