from typing import List, Optional
from uuid import UUID
import uuid as py_uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_platform_role
from app.core.exceptions import NotFoundError, PolicyViolationError
from app.database import get_db
from app.models.authorization import ApprovedAsset, AuthorizationRequest
from app.models.base import utc_now
from app.models.scan import Scan, ScanDeletionRequest
from app.models.user import User
from app.schemas.authorization import AuthRequestResponse, ModeratorDecisionRequest
from app.services.audit_service import AuditService

router = APIRouter(prefix="/moderation", tags=["Moderation"])

@router.get("/authorizations", response_model=List[AuthRequestResponse])
def list_pending_authorizations(
    moderator: User = Depends(require_platform_role("MODERATOR", "SUPER_ADMIN")),
    db: Session = Depends(get_db)
):
    return db.query(AuthorizationRequest).filter(
        AuthorizationRequest.status.in_(["submitted", "under_review", "info_requested"])
    ).order_by(AuthorizationRequest.created_at.asc()).all()

@router.post("/authorizations/{auth_id}/decision", response_model=AuthRequestResponse)
def make_moderator_decision(
    auth_id: UUID,
    data: ModeratorDecisionRequest,
    moderator: User = Depends(require_platform_role("MODERATOR", "SUPER_ADMIN")),
    db: Session = Depends(get_db)
):
    req = db.query(AuthorizationRequest).filter(AuthorizationRequest.id == auth_id).first()
    if not req:
        raise NotFoundError("Authorization request not found.")

    # Separation of duties: Moderator cannot approve their own submission
    if req.requested_by == moderator.id:
        raise PolicyViolationError("CONFLICT_OF_INTEREST", "Moderator cannot review or approve their own authorization request.")

    # Get original requested subdomain scope
    req_subdomains = bool(req.requested_scope.get("allow_subdomains", False))
    
    # Determine final subdomain setting
    subdomains_allowed = data.allow_subdomains if data.allow_subdomains is not None else req_subdomains
    
    # Validate subdomain scope change confirmation
    if subdomains_allowed != req_subdomains:
        if not data.subdomain_scope_confirmed:
            raise PolicyViolationError(
                "SUBDOMAIN_SCOPE_CONFIRMATION_REQUIRED",
                f"Subdomain scope change detected: original request had allow_subdomains={req_subdomains}, "
                f"but moderator decision sets allow_subdomains={subdomains_allowed}. "
                f"Explicit confirmation via subdomain_scope_confirmed=true is required."
            )

    now = utc_now()
    req.status = data.decision
    req.moderator_id = moderator.id
    req.moderator_decision_at = now
    req.moderator_reason = data.reason

    if data.decision == "approved":
        approved_domains = data.approved_domains or req.requested_scope.get("domains", [])
        expiry = data.approved_expiry_at or req.requested_expiry_at

        # Create approved assets for each domain
        for domain in approved_domains:
            clean_host = domain.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0].split(":")[0]
            asset = ApprovedAsset(
                organization_id=req.organization_id,
                authorization_request_id=req.id,
                canonical_host=clean_host,
                scope_type="wildcard_subdomains" if subdomains_allowed else "exact_host",
                permitted_categories=data.permitted_categories or ["dns", "tls", "http", "headers"],
                valid_from=now,
                expires_at=expiry,
                status="active"
            )
            db.add(asset)

    db.commit()
    db.refresh(req)

    AuditService.log(
        db, f"auth_request.{data.decision}", "authorization_request", str(req.id),
        actor_id=moderator.id, organization_id=req.organization_id,
        decision=data.decision, reason=data.reason,
        metadata_json={
            "subdomain_scope_changed": subdomains_allowed != req_subdomains,
            "original_allow_subdomains": req_subdomains,
            "approved_allow_subdomains": subdomains_allowed,
        }
    )
    return req


class DeletionDecisionPayload(BaseModel):
    decision: str  # "approved" | "rejected"
    reason: Optional[str] = None


def _serialize_deletion_request(req: ScanDeletionRequest, users_by_id: dict) -> dict:
    requester = users_by_id.get(req.requested_by)
    reviewer = users_by_id.get(req.reviewed_by) if req.reviewed_by else None
    return {
        "id": req.id,
        "scan_id": req.scan_id,
        "scan_target": req.scan_target,
        "organization_id": str(req.organization_id) if req.organization_id else None,
        "requested_by": str(req.requested_by),
        "requester_name": requester.display_name if requester else "Unknown User",
        "requester_email": requester.email if requester else "",
        "status": req.status,
        "reason": req.reason,
        "reviewed_by": str(req.reviewed_by) if req.reviewed_by else None,
        "reviewer_name": reviewer.display_name if reviewer else None,
        "reviewed_at": req.reviewed_at.isoformat() if req.reviewed_at else None,
        "created_at": req.created_at.isoformat() if req.created_at else None,
    }


@router.get("/deletion-requests")
def list_deletion_requests(
    moderator: User = Depends(require_platform_role("MODERATOR", "SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ScanDeletionRequest)
        .order_by(ScanDeletionRequest.created_at.desc())
        .limit(100)
        .all()
    )
    user_ids = {r.requested_by for r in rows if r.requested_by} | {
        r.reviewed_by for r in rows if r.reviewed_by
    }
    users_by_id = (
        {u.id: u for u in db.query(User).filter(User.id.in_(list(user_ids))).all()}
        if user_ids
        else {}
    )
    return [_serialize_deletion_request(r, users_by_id) for r in rows]


@router.post("/deletion-requests/{req_id}/decision")
def decide_deletion_request(
    req_id: str,
    data: DeletionDecisionPayload,
    moderator: User = Depends(require_platform_role("MODERATOR", "SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    if data.decision not in ("approved", "rejected"):
        raise PolicyViolationError("INVALID_DECISION", "Decision must be 'approved' or 'rejected'.")

    req = db.query(ScanDeletionRequest).filter(ScanDeletionRequest.id == req_id).first()
    if not req:
        raise NotFoundError("Deletion request not found.")
    if req.status != "pending":
        raise PolicyViolationError("ALREADY_RESOLVED", "This deletion request has already been resolved.")

    req.status = data.decision
    req.reviewed_by = moderator.id
    req.reviewed_at = utc_now()
    req.reason = data.reason.strip() if data.reason and data.reason.strip() else None

    if data.decision == "approved":
        from app.api.v1.scans import _execute_scan_deletion

        try:
            scan_uuid = py_uuid.UUID(str(req.scan_id))
            scan = db.query(Scan).filter(Scan.id == scan_uuid).first()
        except (ValueError, TypeError):
            scan = None

        db.commit()
        db.refresh(req)

        if scan:
            _execute_scan_deletion(db, scan, moderator, was_org_moderator=True)
        AuditService.log(
            db, "scan.deletion_approved", "scan", req.scan_id,
            actor_id=moderator.id, organization_id=req.organization_id,
            decision="approved", reason=req.reason,
            metadata_json={"request_id": req.id, "target": req.scan_target},
        )
    else:
        db.commit()
        db.refresh(req)
        AuditService.log(
            db, "scan.deletion_rejected", "scan", req.scan_id,
            actor_id=moderator.id, organization_id=req.organization_id,
            decision="rejected", reason=req.reason,
            metadata_json={"request_id": req.id, "target": req.scan_target},
        )

    users_by_id = {
        u.id: u
        for u in db.query(User)
        .filter(User.id.in_([uid for uid in (req.requested_by, req.reviewed_by) if uid]))
        .all()
    }
    return _serialize_deletion_request(req, users_by_id)


@router.get("/notifications")
def get_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.platform_role in ("MODERATOR", "SUPER_ADMIN"):
        pending_auths = (
            db.query(AuthorizationRequest)
            .filter(AuthorizationRequest.status.in_(["submitted", "under_review", "info_requested"]))
            .order_by(AuthorizationRequest.created_at.desc())
            .limit(10)
            .all()
        )
        pending_dels = (
            db.query(ScanDeletionRequest)
            .filter(ScanDeletionRequest.status == "pending")
            .order_by(ScanDeletionRequest.created_at.desc())
            .limit(15)
            .all()
        )
        items = []
        for d in pending_dels:
            items.append({
                "id": d.id,
                "type": "deletion_request",
                "title": f"Scan deletion requested: {d.scan_target}",
                "subtitle": "Awaiting moderator approval",
                "created_at": d.created_at.isoformat() if d.created_at else None,
                "href": "/dashboard/moderator/requests",
                "status": d.status,
            })
        for a in pending_auths:
            domains = (a.requested_scope or {}).get("domains") or []
            items.append({
                "id": str(a.id),
                "type": "authorization",
                "title": f"LOA review: {', '.join(domains[:2]) or 'Authorization'}",
                "subtitle": f"Status: {a.status}",
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "href": "/dashboard/moderator",
                "status": a.status,
            })
        items.sort(key=lambda x: x["created_at"] or "", reverse=True)
        pending_del_count = (
            db.query(ScanDeletionRequest).filter(ScanDeletionRequest.status == "pending").count()
        )
        pending_auth_count = (
            db.query(AuthorizationRequest)
            .filter(AuthorizationRequest.status.in_(["submitted", "under_review", "info_requested"]))
            .count()
        )
        return {
            "unread_count": pending_del_count + pending_auth_count,
            "pending_deletion_requests": pending_del_count,
            "pending_authorizations": pending_auth_count,
            "items": items[:15],
        }

    # Regular analyst: show their deletion request statuses
    my_reqs = (
        db.query(ScanDeletionRequest)
        .filter(ScanDeletionRequest.requested_by == user.id)
        .order_by(ScanDeletionRequest.created_at.desc())
        .limit(10)
        .all()
    )
    items = [
        {
            "id": r.id,
            "type": "deletion_request_status",
            "title": f"Deletion {r.status}: {r.scan_target}",
            "subtitle": r.reason if r.reason else (
                "Pending moderator review" if r.status == "pending"
                else f"Request {r.status}"
            ),
            "created_at": (r.reviewed_at or r.created_at).isoformat() if (r.reviewed_at or r.created_at) else None,
            "href": "/dashboard/reports",
            "status": r.status,
        }
        for r in my_reqs
    ]
    pending_count = sum(1 for r in my_reqs if r.status == "pending")
    return {
        "unread_count": len(items),
        "pending_deletion_requests": pending_count,
        "pending_authorizations": 0,
        "items": items,
    }
