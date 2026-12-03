"""Report, evidence, finding status, PDF export, and two-scan diff routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Evidence, Finding, Scan, ScanStep, UserRole
from app.db.session import get_db_session
from app.routers.scans import _load_authorized_scan
from app.schemas.reports import (
    EvidencePublic,
    FindingPublic,
    ReportBundlePublic,
    ScanDiffResponse,
    ScanTraceStep,
)
from app.security.rbac import AuthenticatedPrincipal, assert_row_ownership, get_current_principal
from app.services.report_service import (
    build_minimal_pdf_bytes,
    compute_findings_diff,
    generate_report_for_scan,
)

router = APIRouter(tags=["reports"])


@router.get("/scans/diff", response_model=ScanDiffResponse)
async def diff_scans(
    scan_a: uuid.UUID = Query(...),
    scan_b: uuid.UUID = Query(...),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> ScanDiffResponse:
    """Compare findings between two authorized scans."""
    await _load_authorized_scan(db, scan_a, principal)
    await _load_authorized_scan(db, scan_b, principal)

    fa = (await db.execute(select(Finding).where(Finding.scan_id == scan_a))).scalars().all()
    fb = (await db.execute(select(Finding).where(Finding.scan_id == scan_b))).scalars().all()
    new_f, resolved_f, unchanged_f = compute_findings_diff(list(fa), list(fb))

    return ScanDiffResponse(
        scan_a_id=scan_a,
        scan_b_id=scan_b,
        new_findings=[FindingPublic.model_validate(f) for f in new_f],
        resolved_findings=[FindingPublic.model_validate(f) for f in resolved_f],
        unchanged_findings=[FindingPublic.model_validate(f) for f in unchanged_f],
    )


@router.get("/scans/{scan_id}/report", response_model=ReportBundlePublic)
async def get_scan_report(
    scan_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> ReportBundlePublic:
    """Return or generate the evidence-cited report bundle for an authorized scan."""
    scan = await _load_authorized_scan(db, scan_id, principal)
    report = await generate_report_for_scan(db, scan)

    findings = (
        await db.execute(select(Finding).where(Finding.scan_id == scan.id))
    ).scalars().all()
    evidences = (
        await db.execute(select(Evidence).where(Evidence.scan_id == scan.id))
    ).scalars().all()
    steps = (
        await db.execute(
            select(ScanStep).where(ScanStep.scan_id == scan.id).order_by(ScanStep.step_index.asc())
        )
    ).scalars().all()

    return ReportBundlePublic(
        id=report.id,
        scan_id=scan.id,
        target_url=scan.target_url,
        completeness=report.completeness,
        completeness_reason=report.completeness_reason,
        executive_summary=report.executive_summary,
        detected_versions=report.detected_versions,
        findings=[FindingPublic.model_validate(f) for f in findings],
        evidences=[EvidencePublic.model_validate(e) for e in evidences],
        scan_trace=[
            ScanTraceStep(
                step_index=s.step_index,
                tool_name=s.tool_name,
                status=s.status.value,
                gate_denied=s.gate_denied,
                rationale=s.rationale,
            )
            for s in steps
        ],
        created_at=report.created_at,
    )


@router.get("/scans/{scan_id}/report/pdf")
async def export_report_pdf(
    scan_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Export a valid downloadable PDF summary for the scan report."""
    scan = await _load_authorized_scan(db, scan_id, principal)
    report = await generate_report_for_scan(db, scan)
    findings = (
        await db.execute(select(Finding).where(Finding.scan_id == scan.id))
    ).scalars().all()

    lines = [
        f"Target: {scan.target_url}",
        f"Completeness: {report.completeness.upper()}",
        f"Findings: {len(findings)}",
        "",
    ]
    for f in findings:
        lines.append(f"[{f.severity.value.upper()}] {f.title} (conf={float(f.confidence):.2f})")

    pdf_bytes = build_minimal_pdf_bytes(f"ReconX Report - {scan.target_host}", lines)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="reconx-report-{scan.id}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.patch("/findings/{finding_id}/fixed", response_model=FindingPublic)
async def toggle_finding_fixed(
    finding_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db_session),
) -> FindingPublic:
    """Toggle is_fixed state on a finding with row-level ownership check."""
    row = (
        await db.execute(
            select(Finding, Scan)
            .join(Scan, Scan.id == Finding.scan_id)
            .where(Finding.id == finding_id)
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Finding not found.")
    finding, scan = row
    assert_row_ownership(
        principal,
        scan.client_id,
        bypass_roles=(UserRole.ADMIN, UserRole.MODERATOR),
    )
    finding.is_fixed = not finding.is_fixed
    await db.commit()
    await db.refresh(finding)
    return FindingPublic.model_validate(finding)
