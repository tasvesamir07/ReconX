"""Evidence-based report builder, NVD version matcher, safety post-filter, and PDF generator."""

from __future__ import annotations

import re
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Evidence, Finding, Report, Scan, ScanStep, SeverityLevel, StepStatus

NVD_CONFIDENCE_THRESHOLD = 0.85

# Curated offline NVD catalog for deterministic high-confidence version matching
LOCAL_NVD_CATALOG: dict[str, list[dict]] = {
    "nginx:1.18.0": [
        {"cve_id": "CVE-2021-23017", "cvss": 7.7, "summary": "DNS resolver off-by-one heap write"}
    ],
    "openssl:1.1.1k": [
        {"cve_id": "CVE-2021-3711", "cvss": 9.8, "summary": "SM2 decryption buffer overflow"}
    ],
    "express:4.17.1": [
        {"cve_id": "CVE-2022-24999", "cvss": 7.5, "summary": "qs prototype pollution"}
    ],
}

EXPLOIT_INSTRUCTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(curl|sqlmap|msfconsole|hydra)\b.*(--dump|--os-shell|exploit|payload)"),
    re.compile(r"(?i)\bstep-by-step\s+exploit\b"),
    re.compile(r"(?i)\bweaponized\s+payload\b"),
    re.compile(r"(?i)\breverse\s+shell\b"),
)


def assert_no_exploitation_instructions(text: str) -> str:
    """Post-filter: reject any exploitation instructions in generated report prose."""
    for pattern in EXPLOIT_INSTRUCTION_PATTERNS:
        if pattern.search(text):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Report post-filter blocked prohibited exploitation content.",
            )
    return text


def match_nvd_versions(detected_versions: list[dict]) -> list[dict]:
    """Match detected software versions to NVD ONLY when confidence >= 0.85."""
    enriched: list[dict] = []
    for item in detected_versions:
        product = str(item.get("product", "")).strip().lower()
        version = str(item.get("version", "")).strip()
        confidence = float(item.get("confidence", 0.0))
        key = f"{product}:{version}"
        cves = LOCAL_NVD_CATALOG.get(key, []) if confidence >= NVD_CONFIDENCE_THRESHOLD else []
        enriched.append(
            {
                "product": product,
                "version": version,
                "confidence": confidence,
                "nvd_matched": confidence >= NVD_CONFIDENCE_THRESHOLD and bool(cves),
                "cves": cves,
            }
        )
    return enriched


async def generate_report_for_scan(db: AsyncSession, scan: Scan) -> Report:
    """Build or return an evidence-cited Report for a scan."""
    existing = (
        await db.execute(select(Report).where(Report.scan_id == scan.id))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    steps = (
        await db.execute(
            select(ScanStep).where(ScanStep.scan_id == scan.id).order_by(ScanStep.step_index.asc())
        )
    ).scalars().all()
    evidences = (
        await db.execute(select(Evidence).where(Evidence.scan_id == scan.id))
    ).scalars().all()
    findings = (
        await db.execute(select(Finding).where(Finding.scan_id == scan.id))
    ).scalars().all()

    blocked_steps = [s for s in steps if s.status == StepStatus.BLOCKED]
    partial = scan.status.value in ("partial", "cancelled", "aborted_target_changed") or bool(
        blocked_steps
    )
    completeness = "partial" if partial else "complete"
    completeness_reason = (
        f"{len(blocked_steps)} check(s) blocked by Policy Controller "
        f"(scan status: {scan.status.value})."
        if partial
        else None
    )

    raw_versions: list[dict] = []
    for ev in evidences:
        for v in ev.structured_data.get("versions", []):
            if isinstance(v, dict):
                raw_versions.append(v)
    detected_versions = match_nvd_versions(raw_versions)

    evidence_ids = [str(ev.id) for ev in evidences]
    summary_sentences = [
        {
            "text": (
                f"Assessed {scan.target_host} at level {scan.level.value} with "
                f"{len(evidences)} evidence item(s) and {len(findings)} finding(s)."
            ),
            "evidence_ids": evidence_ids[:3],
        }
    ]
    for f in findings:
        assert_no_exploitation_instructions(f.what_we_saw)
        assert_no_exploitation_instructions(f.why_it_matters)

    report = Report(
        scan_id=scan.id,
        completeness=completeness,
        completeness_reason=completeness_reason,
        executive_summary=summary_sentences,
        detected_versions=detected_versions,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


def build_minimal_pdf_bytes(title: str, lines: list[str]) -> bytes:
    """Build a valid single-page PDF document for report export without external binaries."""
    safe_lines = [title, "", *lines[:35]]
    text_ops = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
    for idx, line in enumerate(safe_lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            text_ops.append(f"({escaped}) Tj")
        else:
            text_ops.append(f"T* ({escaped}) Tj")
    text_ops.append("ET")
    stream_data = "\n".join(text_ops).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    pdf.extend(trailer.encode("ascii"))
    return bytes(pdf)


def compute_findings_diff(
    findings_a: list[Finding], findings_b: list[Finding]
) -> tuple[list[Finding], list[Finding], list[Finding]]:
    """Compare scan A vs scan B by normalized finding title."""
    map_a = {f.title.strip().lower(): f for f in findings_a}
    map_b = {f.title.strip().lower(): f for f in findings_b}
    new_f = [f for k, f in map_b.items() if k not in map_a]
    resolved_f = [f for k, f in map_a.items() if k not in map_b]
    unchanged_f = [f for k, f in map_b.items() if k in map_a]
    return new_f, resolved_f, unchanged_f


def make_uncertain_finding(
    *,
    scan_id: uuid.UUID,
    title: str,
    what_we_saw: str,
    how_to_verify: str,
    evidence_ids: list[str],
) -> Finding:
    """Helper constructing a violet Uncertain finding with verification steps."""
    return Finding(
        scan_id=scan_id,
        title=title,
        severity=SeverityLevel.UNCERTAIN,
        confidence=0.45,
        is_uncertain=True,
        what_we_saw=what_we_saw,
        why_it_matters=(
            "Signal observed, but automated verification could not confirm conclusively."
        ),
        how_to_fix={"verification": how_to_verify},
        evidence_ids=evidence_ids,
        cve_matches=[],
    )
