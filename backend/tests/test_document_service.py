"""Tests for secure document upload handling and text extraction."""
import hashlib
import io
import zipfile

import pytest
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app.config import settings
from app.services import document_service
from app.services.document_service import DocumentService


def upload(content: bytes, filename="letter.pdf", content_type="application/pdf"):
    return UploadFile(
        file=io.BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


@pytest.fixture(autouse=True)
def no_ai_keys(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    monkeypatch.setattr(settings, "GROQ_API_KEYS", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "")


def test_validate_valid_pdf():
    detected, name = DocumentService.validate_file(upload(b"%PDF-1.7\nbody"))
    assert detected == "application/pdf"
    assert name == "letter.pdf"


def test_validate_rejects_long_filename():
    with pytest.raises(HTTPException) as exc:
        DocumentService.validate_file(upload(b"%PDF", filename="a" * 300))
    assert exc.value.detail["code"] == "FILENAME_TOO_LONG"


def test_validate_rejects_unlisted_content_type():
    with pytest.raises(HTTPException) as exc:
        DocumentService.validate_file(upload(b"%PDF", content_type="application/x-msdownload"))
    assert exc.value.detail["code"] == "INVALID_FILE_TYPE"


def test_validate_rejects_empty_file():
    with pytest.raises(HTTPException) as exc:
        DocumentService.validate_file(upload(b""))
    assert exc.value.detail["code"] == "EMPTY_FILE"


def test_validate_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr(document_service, "MAX_FILE_SIZE", 10)
    with pytest.raises(HTTPException) as exc:
        DocumentService.validate_file(upload(b"%PDF-1.7 more than ten bytes"))
    assert exc.value.detail["code"] == "FILE_TOO_LARGE"


def test_validate_rejects_mislabeled_content():
    with pytest.raises(HTTPException) as exc:
        DocumentService.validate_file(upload(b"\xff\xfe\x00\x01binary", content_type="application/pdf"))
    assert exc.value.detail["code"] == "INVALID_FILE_CONTENT"


@pytest.mark.parametrize(
    "content,expected",
    [
        (b"%PDF-1.4", "application/pdf"),
        (b"\x89PNG\r\n\x1a\nrest", "image/png"),
        (b"\xff\xd8\xff\xe0rest", "image/jpeg"),
        (b"GIF89a....", "image/gif"),
        (b"RIFF1234WEBPrest", "image/webp"),
        ("plain text letter".encode(), "text/plain"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "application/msword"),
        (b"\xff\xfe\x00\x01\x03", "application/octet-stream"),
    ],
)
def test_detect_mime_type(content, expected):
    assert DocumentService._detect_mime_type(content) == expected


def test_detect_docx_mime_type():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", "<w:document>hi</w:document>")
    assert (
        DocumentService._detect_mime_type(buffer.getvalue())
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


def test_compute_sha256_rewinds_file():
    stream = io.BytesIO(b"hello world")
    digest = DocumentService.compute_sha256(stream)
    assert digest == hashlib.sha256(b"hello world").hexdigest()
    assert stream.tell() == 0


def test_generate_storage_path_sanitizes_extension(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    import uuid

    request_id = uuid.uuid4()
    path = DocumentService.generate_storage_path(request_id, "letter.PDF")
    assert str(request_id) in path
    assert path.endswith(".pdf")
    dangerous = DocumentService.generate_storage_path(request_id, "evil.exe")
    assert dangerous.endswith(".exe") is False
    assert ".." not in path


def test_save_and_delete_file(tmp_path):
    target = tmp_path / "docs" / "letter.pdf"
    target.parent.mkdir()
    size = DocumentService.save_file(upload(b"%PDF-1.7 data"), str(target))
    assert size == len(b"%PDF-1.7 data")
    assert target.read_bytes() == b"%PDF-1.7 data"
    assert DocumentService.delete_file(str(target)) is True
    assert not target.exists()
    assert DocumentService.delete_file(str(target)) is False


def test_extract_plain_text():
    assert DocumentService.extract_text_from_bytes(b"hello", "text/plain") == "hello"


def test_extract_docx_text():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "word/document.xml",
            "<w:document xmlns:w='w'><w:t>Authorization</w:t><w:t>Letter</w:t></w:document>",
        )
    text = DocumentService.extract_text_from_bytes(
        buffer.getvalue(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert "Authorization" in text


def test_extract_docx_invalid_archive():
    text = DocumentService.extract_text_from_bytes(
        b"not a zip", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert text == ""


def test_extract_pdf_literals():
    raw = b"%PDF-1.4\nstream\nBT (Acme Defense Corp) Tj ET\nendstream\n%%EOF"
    text = DocumentService.extract_text_from_bytes(raw, "application/pdf")
    assert "Acme Defense Corp" in text


def test_extract_image_metadata():
    import struct
    import zlib

    # Minimal 1x1 PNG
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(
            ">I", zlib.crc32(kind + data) & 0xFFFFFFFF
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff"))
        + chunk(b"IEND", b"")
    )
    text = DocumentService.extract_text_from_bytes(png, "image/png")
    assert text.startswith("[IMAGE_DOCUMENT")


def test_extract_unreadable_image():
    text = DocumentService.extract_text_from_bytes(b"not-an-image", "image/png")
    assert text == "[IMAGE_DOCUMENT]"


@pytest.mark.asyncio
async def test_validate_authorization_document_matching_text():
    body = (
        "AUTHORIZATION LETTER\nAcme Defense Corp authorizes Jane Analyst "
        "to assess example.com and www.example.com."
    ).encode()
    status, fields, flags = await DocumentService.validate_authorization_document(
        body, "text/plain", "Acme Defense Corp", "Jane Analyst", ["example.com"]
    )
    assert status == "approved"
    assert fields["extracted_company"] == "Acme Defense Corp"
    assert fields["extracted_employee"] == "Jane Analyst"
    assert fields["missing_domains"] == []
    assert fields["ai_decision"] == "approved"
    assert any("Automated Review" in flag["message"] for flag in flags)


@pytest.mark.asyncio
async def test_validate_authorization_document_reports_mismatches():
    body = b"AUTHORIZATION\nSome other company authorizes Bob to assess nothing.example."
    status, fields, flags = await DocumentService.validate_authorization_document(
        body, "text/plain", "Acme Defense Corp", "Jane Analyst", ["example.com"]
    )
    messages = " ".join(flag["message"] for flag in flags)
    assert status == "escalated_to_moderator"
    assert fields["extracted_company"] is None
    assert "not found verbatim" in messages
    assert "missing from document text" in messages


@pytest.mark.asyncio
async def test_validate_authorization_document_unreadable_pdf():
    status, fields, flags = await DocumentService.validate_authorization_document(
        b"%PDF-1.4\n", "application/pdf", "Acme", "Jane", ["example.com"]
    )
    assert status == "escalated_to_moderator"
    assert fields["ai_decision"] == "escalate"
    assert any("Could not extract readable text" in flag["message"] for flag in flags)


@pytest.mark.asyncio
async def test_validate_authorization_document_image_requires_manual_review():
    status, fields, flags = await DocumentService.validate_authorization_document(
        b"fake image bytes", "image/png", "Acme", "Jane", ["example.com"]
    )
    assert status == "escalated_to_moderator"
    assert any("manual moderator visual inspection" in flag["message"] for flag in flags)
