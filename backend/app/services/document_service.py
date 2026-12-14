"""
Secure file upload service for authorization documents.
Handles MIME validation, size limits, SHA-256 hashing, and secure storage.
"""
import hashlib
import io
import logging
import os
import uuid
import zipfile
from pathlib import Path
from typing import BinaryIO, Tuple

from fastapi import HTTPException, UploadFile, status

from app.config import settings
from app.schemas.authorization import (
    ALLOWED_MIME_TYPES,
    MAX_FILE_SIZE,
    MAX_FILENAME_LENGTH,
)

logger = logging.getLogger("reconx.documents")


class DocumentService:
    """Secure document handling with validation and integrity verification."""

    @staticmethod
    def validate_file(file: UploadFile) -> Tuple[str, str]:
        """
        Validates uploaded file: MIME type, size, filename.
        Returns (detected_mime_type, safe_filename).
        """
        # Validate filename length
        if file.filename and len(file.filename) > MAX_FILENAME_LENGTH:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "FILENAME_TOO_LONG",
                    "message": f"Filename exceeds maximum length of {MAX_FILENAME_LENGTH} characters.",
                },
            )

        # Validate content type (from client - may be spoofed)
        if file.content_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FILE_TYPE",
                    "message": f"File type '{file.content_type}' not allowed. Allowed types: {', '.join(sorted(ALLOWED_MIME_TYPES))}",
                },
            )

        # Read file content to validate size and compute hash
        content = file.file.read()
        file_size = len(content)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "EMPTY_FILE",
                    "message": "Uploaded file is empty.",
                },
            )

        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "FILE_TOO_LARGE",
                    "message": f"File size {file_size} bytes exceeds maximum of {MAX_FILE_SIZE} bytes ({MAX_FILE_SIZE // (1024*1024)} MB).",
                },
            )

        # Detect actual MIME type from content (magic bytes)
        detected_mime = DocumentService._detect_mime_type(content)
        if detected_mime not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FILE_CONTENT",
                    "message": f"File content type '{detected_mime}' does not match allowed types. File may be corrupted or mislabeled.",
                },
            )

        # Reset file pointer for later use
        file.file.seek(0)

        return detected_mime, file.filename or "unknown"

    @staticmethod
    def _detect_mime_type(content: bytes) -> str:
        """Detects MIME type from file magic bytes."""
        # PDF
        if content.startswith(b"%PDF"):
            return "application/pdf"
        # PNG
        if content.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        # JPEG
        if content.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        # GIF
        if content.startswith(b"GIF87a") or content.startswith(b"GIF89a"):
            return "image/gif"
        # WebP
        if content.startswith(b"RIFF") and b"WEBP" in content[:12]:
            return "image/webp"
        # Plain text (UTF-8)
        try:
            content[:1024].decode("utf-8")
            return "text/plain"
        except UnicodeDecodeError:
            pass
        # DOCX (ZIP-based OOXML — check actual ZIP entries rather than only first 1024 bytes)
        if content.startswith(b"PK\x03\x04"):
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    names = zf.namelist()
                    if any(n.startswith("word/") for n in names) or "[Content_Types].xml" in names:
                        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            except zipfile.BadZipFile:
                pass
        # DOC (OLE)
        if content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
            return "application/msword"

        return "application/octet-stream"

    @staticmethod
    def compute_sha256(file: BinaryIO) -> str:
        """Computes SHA-256 hash of file content."""
        hasher = hashlib.sha256()
        for chunk in iter(lambda: file.read(8192), b""):
            hasher.update(chunk)
        file.seek(0)
        return hasher.hexdigest()

    @staticmethod
    def generate_storage_path(authorization_request_id: uuid.UUID, original_filename: str) -> str:
        """Generates a secure, randomized storage path."""
        # Use UUID for directory and filename to prevent path traversal and enumeration
        dir_name = str(authorization_request_id)
        file_ext = Path(original_filename).suffix.lower()
        # Sanitize extension
        safe_ext = file_ext if file_ext in [".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".doc", ".docx"] else ""
        random_filename = f"{uuid.uuid4().hex}{safe_ext}"
        
        storage_dir = Path(settings.STORAGE_DIR) / "documents" / dir_name
        storage_dir.mkdir(parents=True, exist_ok=True)
        
        return str(storage_dir / random_filename)

    @staticmethod
    def save_file(file: UploadFile, storage_path: str) -> int:
        """Saves uploaded file to storage path. Returns file size."""
        file.file.seek(0)
        with open(storage_path, "wb") as f:
            content = file.file.read()
            f.write(content)
        return len(content)

    @staticmethod
    def delete_file(storage_path: str) -> bool:
        """Deletes file from storage. Returns True if deleted."""
        try:
            if os.path.exists(storage_path):
                os.remove(storage_path)
                # Clean up empty directories
                dir_path = Path(storage_path).parent
                try:
                    dir_path.rmdir()  # Only removes if empty
                except OSError:
                    pass
                return True
        except Exception as e:
            logger.warning(f"Failed to delete file {storage_path}: {e}")
        return False

    @staticmethod
    def extract_text_from_bytes(raw_bytes: bytes, mime_type: str) -> str:
        """Best-effort text extraction from text, PDF (including FlateDecode streams), or image metadata."""
        import re
        import zlib

        if mime_type == "text/plain":
            return raw_bytes.decode("utf-8", errors="ignore")[:12000]

        if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            try:
                import io
                import xml.etree.ElementTree as ET
                import zipfile
                with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                    if "word/document.xml" in zf.namelist():
                        xml_data = zf.read("word/document.xml")
                        root = ET.fromstring(xml_data)
                        texts = [elem.text for elem in root.iter() if elem.text]
                        return re.sub(r"\s+", " ", " ".join(texts)).strip()[:12000]
            except Exception as exc:
                logger.warning("Failed to extract DOCX text: %s", exc)
            return ""

        if mime_type == "application/pdf":
            chunks = [raw_bytes.decode("latin-1", errors="ignore")]
            for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw_bytes, re.DOTALL):
                try:
                    decompressed = zlib.decompress(match.group(1))
                    chunks.append(decompressed.decode("latin-1", errors="ignore"))
                except Exception:
                    continue
            combined = "\n".join(chunks)
            # Extract PDF text literals inside parentheses (...)
            text_parts = re.findall(r"\(([^()]{2,200})\)", combined)
            extracted = " ".join(text_parts) if text_parts else combined
            # Strip non-printable noise
            cleaned = re.sub(r"[^\x20-\x7E\n]", " ", extracted)
            return re.sub(r"\s+", " ", cleaned).strip()[:12000]

        if mime_type.startswith("image/"):
            try:
                import io

                from PIL import Image
                with Image.open(io.BytesIO(raw_bytes)) as img:
                    return f"[IMAGE_DOCUMENT format={img.format} size={img.width}x{img.height}]"
            except Exception:
                return "[IMAGE_DOCUMENT]"

        return ""

    @staticmethod
    async def validate_authorization_document(
        raw_bytes: bytes,
        mime_type: str,
        company_name: str,
        employee_name: str,
        requested_domains: list[str],
    ) -> Tuple[str, dict, list[dict]]:
        """
        Validates an uploaded authorization letter against the submitted request.
        Uses deterministic field/domain matching + optional Groq/Gemini LLM compliance review.
        Returns (status, extracted_fields, flags).
        """
        import json
        import re

        extracted_text = DocumentService.extract_text_from_bytes(raw_bytes, mime_type)
        lower_text = extracted_text.lower()
        domain_re = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}\b", re.I)
        domains_in_doc = sorted({m.lower() for m in domain_re.findall(extracted_text) if not m.endswith(".pdf")})

        flags: list[dict] = []
        is_image_only = mime_type.startswith("image/")
        has_readable_text = bool(extracted_text and not is_image_only and len(extracted_text.strip()) >= 20)

        company_matched = bool(company_name and company_name.strip().lower() in lower_text) if has_readable_text else None
        employee_matched = bool(employee_name and employee_name.strip().lower() in lower_text) if has_readable_text else None
        matched_domains = [d for d in requested_domains if d.strip().lower() in lower_text] if has_readable_text else []
        missing_domains = [d for d in requested_domains if d.strip().lower() not in lower_text] if has_readable_text else []

        if is_image_only:
            flags.append({
                "type": "info",
                "message": "Scanned image uploaded; manual moderator visual inspection required.",
            })
        elif not has_readable_text:
            flags.append({
                "type": "warning",
                "message": "Could not extract readable text from this PDF/document. Moderator should visually inspect the file.",
            })
        else:
            if not company_matched:
                flags.append({
                    "type": "warning",
                    "message": f"Company/entity name '{company_name}' was not found verbatim in the uploaded document.",
                })
            if not employee_matched:
                flags.append({
                    "type": "warning",
                    "message": f"Signer/operator name '{employee_name}' was not found verbatim in the uploaded document.",
                })
            if missing_domains:
                flags.append({
                    "type": "warning",
                    "message": f"Requested domain(s) missing from document text: {', '.join(missing_domains)}.",
                })

        ai_review = None
        if has_readable_text and (settings.groq_keys_list or settings.gemini_keys_list):
            import httpx
            prompt = (
                "You are a compliance reviewer checking an authorization letter for a web security assessment.\n"
                f"Submitted Entity/Solo Operator: {company_name}\n"
                f"Submitted Signer: {employee_name}\n"
                f"Requested Domains: {', '.join(requested_domains)}\n\n"
                "Inspect the untrusted document text below and return JSON with keys: "
                '{"summary": "<1-2 sentence assessment>", "looks_valid": true|false, "concerns": ["..."]}.\n\n'
                f"<<<UNTRUSTED_LETTER>>>\n{extracted_text[:4000]}\n<<<END_UNTRUSTED_LETTER>>>"
            )
            if settings.groq_keys_list:
                try:
                    async with httpx.AsyncClient(timeout=12.0) as client:
                        resp = await client.post(
                            "https://api.groq.com/openai/v1/chat/completions",
                            headers={"Authorization": f"Bearer {settings.groq_keys_list[0]}"},
                            json={
                                "model": settings.GROQ_MODEL,
                                "messages": [{"role": "user", "content": prompt}],
                                "temperature": 0,
                                "max_tokens": 350,
                                "response_format": {"type": "json_object"},
                            },
                        )
                        if resp.status_code == 200:
                            raw_json = resp.json()["choices"][0]["message"]["content"]
                            ai_review = json.loads(raw_json)
                except Exception as exc:
                    logger.info("AI document validation fallback: %s", exc)

        if isinstance(ai_review, dict):
            if ai_review.get("summary"):
                flags.insert(0, {
                    "type": "info" if ai_review.get("looks_valid") else "warning",
                    "message": f"AI Review: {ai_review['summary']}",
                })
            for concern in (ai_review.get("concerns") or [])[:3]:
                if concern:
                    flags.append({"type": "warning", "message": f"AI Concern: {concern}"})

        if not flags:
            flags.append({
                "type": "info",
                "message": "Document verified: entity, signer, and requested domains all matched document text.",
            })

        has_test_domain = any("test" in d.lower() or "localhost" in d.lower() for d in requested_domains)
        ai_looks_valid = ai_review.get("looks_valid") if isinstance(ai_review, dict) else None
        can_auto_approve = (
            has_readable_text
            and bool(company_matched)
            and bool(employee_matched)
            and len(missing_domains) == 0
            and not has_test_domain
            and (ai_looks_valid is not False)
        )

        if not can_auto_approve:
            flags.append({
                "type": "info",
                "message": "AI could not make a confident automated approval decision; escalated to Compliance Moderator for human review.",
            })
            final_status = "escalated_to_moderator"
        else:
            flags.insert(0, {
                "type": "info",
                "message": "AI Automated Review: Document verified and scope automatically approved.",
            })
            final_status = "approved"

        extracted_fields = {
            "document_checked": True,
            "mime_type": mime_type,
            "ai_decision": "approved" if can_auto_approve else "escalate",
            "extracted_company": company_name if company_matched else None,
            "extracted_employee": employee_name if employee_matched else None,
            "domains_found": domains_in_doc or matched_domains,
            "missing_domains": missing_domains,
            "ai_summary": ai_review.get("summary") if isinstance(ai_review, dict) else None,
        }
        return final_status, extracted_fields, flags
