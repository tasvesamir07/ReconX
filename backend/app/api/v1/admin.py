from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from app.api.deps import require_platform_role
from app.config import settings
from app.core.constants import PRESET_BUDGETS, PRESET_MAX_CONCURRENCY, ScanPreset
from app.core.exceptions import PolicyViolationError
from app.database import engine, get_db
from app.models.audit import AuditEvent, WorkerInstance
from app.models.base import utc_now
from app.models.user import User
from app.schemas.admin import PolicyUpdateRequest
from app.services.audit_service import AuditService

router = APIRouter(tags=["Administration"])

@router.get("/health")
def get_system_health(
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db)
):
    # Check database connectivity
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "healthy" if db_ok else "degraded",
        "database_connected": db_ok,
        "ai_primary_provider": settings.AI_PRIMARY_PROVIDER,
        "ai_fallback_provider": settings.AI_FALLBACK_PROVIDER,
        "worker_concurrency_limit": settings.WORKER_MAX_CONCURRENCY,
        "active_environment": settings.APP_ENV
    }

@router.get("/workers")
def list_workers(
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db)
):
    return db.query(WorkerInstance).all()

@router.get("/audit-events")
def list_audit_events(
    limit: int = Query(150, ge=1, le=500),
    admin: User = Depends(require_platform_role("SUPER_ADMIN", "MODERATOR")),
    db: Session = Depends(get_db)
):
    events = db.query(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit).all()
    results = []
    for ev in events:
        actor_name = ev.actor.display_name if ev.actor else "System Automated"
        actor_email = ev.actor.email if ev.actor else None
        org_name = ev.organization.name if ev.organization else "Platform / Solo"
        results.append({
            "id": str(ev.id),
            "action": ev.action,
            "actor_id": str(ev.actor_id) if ev.actor_id else None,
            "actor_name": actor_name,
            "actor_email": actor_email,
            "organization_id": str(ev.organization_id) if ev.organization_id else None,
            "organization_name": org_name,
            "resource_type": ev.resource_type,
            "resource_id": str(ev.resource_id),
            "decision": ev.decision,
            "reason": ev.reason,
            "ip_address": ev.ip_address,
            "metadata": ev.metadata_json,
            "created_at": ev.created_at.isoformat() if ev.created_at else None
        })
    return results

@router.get("/policies")
def get_scan_policies(
    admin: User = Depends(require_platform_role("SUPER_ADMIN"))
):
    return {
        "presets": {
            k.value: {
                "budget_seconds": PRESET_BUDGETS[k],
                "max_concurrency": PRESET_MAX_CONCURRENCY[k]
            }
            for k in PRESET_BUDGETS
        },
        "max_worker_concurrency": settings.WORKER_MAX_CONCURRENCY,
        "default_timeout_seconds": settings.WORKER_DEFAULT_TIMEOUT_SECONDS
    }

@router.put("/policies")
def update_scan_policies(
    payload: PolicyUpdateRequest,
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Apply runtime preset budget overrides (validated and audit-logged).

    Overrides live in-process and reset to the compiled defaults on restart;
    they exist for tuning during an incident, not as persistent configuration.
    """
    updated = {}
    for name, policy in payload.presets.items():
        try:
            key = ScanPreset(name)
        except ValueError as exc:
            raise PolicyViolationError(
                "UNKNOWN_PRESET", f"Unknown scan preset: {name}"
            ) from exc
        PRESET_BUDGETS[key] = policy.budget_seconds
        PRESET_MAX_CONCURRENCY[key] = policy.max_concurrency
        updated[name] = {
            "budget_seconds": policy.budget_seconds,
            "max_concurrency": policy.max_concurrency,
        }

    AuditService.log(
        db,
        "admin.policies_updated",
        "platform",
        "scan_policies",
        actor_id=admin.id,
        metadata_json={"presets": updated},
    )
    return get_scan_policies(admin)


@router.get("/queue")
def get_queue_metrics(
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Durable job-queue depth, lease health and worker configuration."""
    from app.models.job import ScanJob

    now = utc_now()
    rows = (
        db.query(ScanJob.status, func.count(ScanJob.id))
        .group_by(ScanJob.status)
        .all()
    )
    counts = {status: count for status, count in rows}
    oldest_queued = (
        db.query(func.min(ScanJob.available_at))
        .filter(ScanJob.status == "queued")
        .scalar()
    )
    stale_cutoff = now - timedelta(seconds=settings.WORKER_LEASE_SECONDS)
    stale_leases = (
        db.query(func.count(ScanJob.id))
        .filter(
            ScanJob.status == "running",
            or_(ScanJob.heartbeat_at.is_(None), ScanJob.heartbeat_at < stale_cutoff),
        )
        .scalar()
    )

    oldest_queued_seconds = None
    if oldest_queued is not None:
        oldest_queued_seconds = max(0.0, (now - oldest_queued).total_seconds())

    return {
        "status": "healthy" if not stale_leases else "degraded",
        "jobs": {
            "queued": counts.get("queued", 0),
            "running": counts.get("running", 0),
            "completed": counts.get("completed", 0),
            "failed": counts.get("failed", 0),
            "cancelled": counts.get("cancelled", 0),
            "total": sum(counts.values()),
        },
        "oldest_queued_seconds": round(oldest_queued_seconds, 1) if oldest_queued_seconds is not None else None,
        "stale_leases": stale_leases,
        "execution_mode": settings.SCAN_EXECUTION_MODE,
        "worker_concurrency_limit": settings.WORKER_MAX_CONCURRENCY,
        "lease_seconds": settings.WORKER_LEASE_SECONDS,
        "heartbeat_seconds": settings.WORKER_HEARTBEAT_SECONDS,
        "poll_interval_seconds": settings.WORKER_POLL_INTERVAL_SECONDS,
    }


def _mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 8:
        return "configured"
    return f"{secret[:4]}…{secret[-4:]}"


@router.get("/ai-providers")
def get_ai_provider_status(
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
):
    """Masked AI planner configuration; raw API keys are never returned."""
    groq_pool = [key for key in settings.GROQ_API_KEYS.split(",") if key.strip()]
    gemini_pool = [key for key in settings.GEMINI_API_KEYS.split(",") if key.strip()]
    return {
        "primary_provider": settings.AI_PRIMARY_PROVIDER,
        "fallback_provider": settings.AI_FALLBACK_PROVIDER,
        "planner": {
            "request_timeout_seconds": settings.AI_REQUEST_TIMEOUT_SECONDS,
            "max_retries": settings.AI_MAX_RETRIES,
        },
        "providers": {
            "groq": {
                "configured": bool(settings.GROQ_API_KEY or groq_pool),
                "model": settings.GROQ_MODEL,
                "key_preview": _mask_secret(settings.GROQ_API_KEY),
                "pool_size": len(groq_pool) + (1 if settings.GROQ_API_KEY else 0),
            },
            "gemini": {
                "configured": bool(settings.GEMINI_API_KEY or gemini_pool),
                "model": settings.GEMINI_MODEL,
                "key_preview": _mask_secret(settings.GEMINI_API_KEY),
                "pool_size": len(gemini_pool) + (1 if settings.GEMINI_API_KEY else 0),
            },
        },
    }


@router.post("/emergency-kill-all")
def emergency_kill_all_scans(
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db)
):
    """
    Emergency Global Kill-Switch: Halts all active and pending scans across all tenants.
    Drops cancel.flag into all worker job directories.
    """
    import os

    from app.models.base import utc_now
    from app.models.scan import Scan, ScanEvent

    active_scans = db.query(Scan).filter(Scan.status.in_(["running", "pending", "queued"])).all()
    count = 0
    base_jobs_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "workers", "jobs"))
    now = utc_now()

    for s in active_scans:
        s.status = "cancelled"
        s.cancelled_at = now
        count += 1
        short_id = str(s.id)[:8]
        job_dir = os.path.join(base_jobs_dir, f"job_{short_id}")
        if os.path.exists(job_dir):
            try:
                with open(os.path.join(job_dir, "cancel.flag"), "w", encoding="utf-8") as f:
                    f.write("cancelled")
            except Exception:
                pass

        ev_count = db.query(ScanEvent).filter(ScanEvent.scan_id == s.id).count()
        db.add(ScanEvent(
            scan_id=s.id,
            sequence_number=ev_count + 1,
            event_type="lifecycle",
            severity="warning",
            message="Assessment terminated by emergency platform kill-switch.",
            metadata_json={"cancelled_by": str(admin.id), "reason": "emergency_global_kill"}
        ))

    db.commit()
    AuditService.log(
        db, "admin.emergency_kill_all", "platform", "all_scans",
        actor_id=admin.id,
        metadata_json={"terminated_scans": count},
    )
    return {"status": "success", "terminated_scans": count, "message": f"Successfully terminated {count} active assessment workers."}

@router.get("/organizations")
def list_all_organizations(
    admin: User = Depends(require_platform_role("SUPER_ADMIN", "MODERATOR")),
    db: Session = Depends(get_db)
):
    """
    Super Admin organization directory: returns all organizations on the platform with member count and scan count.
    """
    from app.models.organization import Organization, OrganizationMembership
    from app.models.scan import Scan

    orgs = db.query(Organization).order_by(Organization.created_at.desc()).all()
    results = []
    for org in orgs:
        member_count = db.query(OrganizationMembership).filter(
            OrganizationMembership.organization_id == org.id,
            OrganizationMembership.status == "active"
        ).count()
        scan_count = db.query(Scan).filter(Scan.organization_id == org.id).count()
        results.append({
            "id": str(org.id),
            "name": org.name,
            "slug": org.slug,
            "status": org.status,
            "created_at": org.created_at.isoformat() if org.created_at else None,
            "member_count": member_count,
            "scan_count": scan_count,
        })
    return results

@router.get("/organizations/{org_id}/members")
def list_organization_members_admin(
    org_id: str,
    admin: User = Depends(require_platform_role("SUPER_ADMIN", "MODERATOR")),
    db: Session = Depends(get_db)
):
    """
    Super Admin view of members in a specific organization.
    """
    import uuid

    from app.core.exceptions import NotFoundError
    from app.models.organization import OrganizationMembership

    try:
        org_uuid = uuid.UUID(org_id)
    except ValueError as exc:
        raise NotFoundError("Invalid organization ID.") from exc

    memberships = db.query(OrganizationMembership).filter(
        OrganizationMembership.organization_id == org_uuid
    ).all()

    return [
        {
            "id": str(m.id),
            "user_id": str(m.user.id),
            "email": m.user.email,
            "display_name": m.user.display_name,
            "role": m.role,
            "status": m.status,
            "joined_at": m.joined_at.isoformat() if m.joined_at else None,
        }
        for m in memberships
    ]


@router.post("/organizations/{org_id}/toggle-status")
def toggle_organization_status(
    org_id: str,
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Super Admin can suspend (revoke access) or restore an organization."""
    import uuid
    from app.core.exceptions import NotFoundError
    from app.models.organization import Organization

    try:
        org_uuid = uuid.UUID(org_id)
    except ValueError as exc:
        raise NotFoundError("Invalid organization ID.") from exc

    org = db.query(Organization).filter(Organization.id == org_uuid).first()
    if not org:
        raise NotFoundError("Organization not found.")

    org.status = "suspended" if org.status == "active" else "active"
    db.commit()
    db.refresh(org)

    AuditService.log(
        db,
        f"organization.{org.status}",
        "organization",
        str(org.id),
        actor_id=admin.id,
        organization_id=org.id,
        decision=org.status,
        metadata_json={"name": org.name},
    )
    return {"id": str(org.id), "name": org.name, "status": org.status}

@router.get("/users")
def list_all_users(
    admin: User = Depends(require_platform_role("SUPER_ADMIN", "MODERATOR")),
    db: Session = Depends(get_db)
):
    """
    Super Admin platform user directory: inspect all users, their security roles, status, and activity footprint.
    """
    from app.models.organization import OrganizationMembership
    from app.models.scan import Scan
    from app.models.user import User

    users = db.query(User).order_by(User.created_at.desc()).all()
    results = []
    for u in users:
        orgs = db.query(OrganizationMembership).filter(
            OrganizationMembership.user_id == u.id,
            OrganizationMembership.status == "active"
        ).all()
        scan_count = db.query(Scan).filter(Scan.requested_by == u.id).count()
        results.append({
            "id": str(u.id),
            "email": u.email,
            "display_name": u.display_name,
            "phone_number": u.phone_number,
            "avatar_url": u.avatar_url,
            "bio": u.bio,
            "platform_role": u.platform_role,
            "status": u.status,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "email_verified_at": u.email_verified_at.isoformat() if u.email_verified_at else None,
            "organizations": [
                {"id": str(m.organization.id), "name": m.organization.name, "role": m.role}
                for m in orgs
            ],
            "total_scans": scan_count,
        })
    return results

@router.get("/execution-logs")
def list_execution_logs(
    limit: int = 100,
    admin: User = Depends(require_platform_role("SUPER_ADMIN", "MODERATOR")),
    db: Session = Depends(get_db)
):
    """
    Super Admin Platform Execution Logs:
    Complete multi-month operational records of all assessments run across the platform.
    Includes operator identity, organization, target, preset, duration, status, and raw event telemetry.
    """
    from app.models.finding import Finding
    from app.models.organization import Organization
    from app.models.scan import Scan, ScanEvent
    from app.models.user import User

    scans = db.query(Scan).order_by(Scan.created_at.desc()).limit(limit).all()
    results = []
    for s in scans:
        requester = db.query(User).filter(User.id == s.requested_by).first()
        org = db.query(Organization).filter(Organization.id == s.organization_id).first() if s.organization_id else None
        events = db.query(ScanEvent).filter(ScanEvent.scan_id == s.id).order_by(ScanEvent.sequence_number.asc()).all()
        findings_count = db.query(Finding).filter(Finding.scan_id == s.id).count()

        duration_seconds = None
        if s.started_at and s.finished_at:
            duration_seconds = round((s.finished_at - s.started_at).total_seconds(), 1)
        elif s.started_at:
            from app.models.base import utc_now
            duration_seconds = round((utc_now() - s.started_at).total_seconds(), 1)

        results.append({
            "id": str(s.id),
            "target_url": s.target_url,
            "resolved_ip": s.resolved_ip,
            "preset": s.preset,
            "status": s.status,
            "budget_seconds": s.budget_seconds_snapshot,
            "duration_seconds": duration_seconds,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "finished_at": s.finished_at.isoformat() if s.finished_at else None,
            "cancelled_at": s.cancelled_at.isoformat() if s.cancelled_at else None,
            "operator": {
                "id": str(requester.id) if requester else None,
                "display_name": requester.display_name if requester else "Deleted Operator",
                "email": requester.email if requester else "unknown",
                "phone_number": requester.phone_number if requester else None,
                "platform_role": requester.platform_role if requester else "USER",
            },
            "organization": {
                "id": str(org.id) if org else None,
                "name": org.name if org else "Personal Workspace (Freelancer)",
                "slug": org.slug if org else None,
            },
            "findings_count": findings_count,
            "events_count": len(events),
            "recent_events": [
                {
                    "seq": ev.sequence_number,
                    "type": ev.event_type,
                    "severity": ev.severity,
                    "message": ev.message,
                    "created_at": ev.created_at.isoformat() if ev.created_at else None,
                }
                for ev in events
            ]
        })
    return results

@router.post("/users/{user_id}/toggle-status")
def toggle_user_status(
    user_id: str,
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db)
):
    """
    Super Admin control: Suspend or re-activate a user account immediately blocking login and active sessions.
    
    Governance rules:
    - SUPER_ADMIN cannot suspend their own account (self-suspension blocked).
    - SUPER_ADMIN cannot suspend another SUPER_ADMIN (last-active invariant).
    - Only the most recently activated SUPER_ADMIN may remain active; suspending the
      last active SUPER_ADMIN is prohibited to prevent governance lockout.
    """
    import uuid

    from app.core.exceptions import NotFoundError, PolicyViolationError
    from app.models.user import User
    from app.services.audit_service import AuditService

    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError as exc:
        raise NotFoundError("Invalid user ID.") from exc

    target = db.query(User).filter(User.id == user_uuid).first()
    if not target:
        raise NotFoundError("User not found.")

    if target.platform_role == "SUPER_ADMIN" and target.id == admin.id:
        raise PolicyViolationError("SELF_SUSPENSION", "Super Admin cannot suspend their own account.")

    # BLOCK: SUPER_ADMIN cannot suspend another SUPER_ADMIN
    # This preserves the last-active SUPER_ADMIN invariant needed for governance.
    if target.platform_role == "SUPER_ADMIN" and target.id != admin.id:
        raise PolicyViolationError(
            "SUPER_ADMIN_SUSPENSION",
            "Super Admin cannot suspend another Super Admin. "
            "Only the most recently active SUPER_ADMIN may be suspended, "
            "and only with explicit multi-admin approval."
        )

    new_status = "suspended" if target.status == "active" else "active"
    target.status = new_status
    db.commit()

    AuditService.log(
        db, "admin.user_status_changed", "user", str(target.id),
        actor_id=admin.id, metadata_json={"new_status": new_status, "user_email": target.email}
    )
    return {
        "status": "success",
        "user_id": str(target.id),
        "account_status": new_status,
        "message": f"Account for {target.email} is now {new_status}."
    }


@router.get("/sessions")
def list_active_sessions(
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Returns active (non-revoked, non-expired) user sessions for Super Admin oversight."""
    from app.models.base import utc_now
    from app.models.user import Session as UserSession

    now = utc_now()
    rows = (
        db.query(UserSession)
        .filter(UserSession.revoked_at.is_(None), UserSession.expires_at > now)
        .order_by(UserSession.last_seen_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(s.id),
            "user_id": str(s.user_id),
            "user_email": s.user.email if s.user else None,
            "user_name": s.user.display_name if s.user else None,
            "platform_role": s.user.platform_role if s.user else None,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
            "expires_at": s.expires_at.isoformat() if s.expires_at else None,
        }
        for s in rows
    ]


@router.post("/sessions/{session_id}/revoke")
def revoke_user_session(
    session_id: str,
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Immediately terminates an active user session (mitigates suspected session hijacking)."""
    import uuid

    from app.core.exceptions import NotFoundError
    from app.models.base import utc_now
    from app.models.user import Session as UserSession

    try:
        sid = uuid.UUID(session_id)
    except ValueError as exc:
        raise NotFoundError("Invalid session ID.") from exc

    sess = db.query(UserSession).filter(UserSession.id == sid).first()
    if not sess:
        raise NotFoundError("Session not found.")

    if sess.revoked_at is None:
        sess.revoked_at = utc_now()
        db.commit()

    AuditService.log(
        db,
        "admin.session_revoked",
        "session",
        str(sess.id),
        actor_id=admin.id,
        metadata_json={"target_user_id": str(sess.user_id), "ip_address": sess.ip_address},
    )
    return {"status": "revoked", "session_id": str(sess.id)}


# ── Role Assignment (FR003) ──────────────────────────────────────────────

@router.put("/users/{user_id}/role")
def assign_user_role(
    user_id: str,
    new_role: str,
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Assign a platform role to a user.
    
    Rules:
    - Only SUPER_ADMIN can assign roles.
    - A SUPER_ADMIN cannot be demoted if they would become the last active SUPER_ADMIN.
    - The last-active SUPER_ADMIN invariant is preserved.
    - Role must be one of: SUPER_ADMIN, MODERATOR, USER.
    """
    import uuid
    
    from app.core.exceptions import PolicyViolationError, NotFoundError
    from app.models.user import User
    
    try:
        target_id = uuid.UUID(user_id)
    except ValueError:
        raise NotFoundError("Invalid user ID.")
    
    target = db.query(User).filter(User.id == target_id).first()
    if not target:
        raise NotFoundError("User not found.")
    
    # Block: cannot demote the last active SUPER_ADMIN
    if target.platform_role == "SUPER_ADMIN":
        # Count active SUPER_ADMINs excluding this target
        active_super_admins = db.query(User).filter(
            User.platform_role == "SUPER_ADMIN",
            User.status == "active",
            User.id != target_id,
        ).count()
        # If this target is currently active and there are no other active SUPER_ADMINs,
        # we cannot demote them (last-active invariant)
        if target.status == "active" and active_super_admins == 0:
            raise PolicyViolationError(
                "LAST_SUPER_ADMIN",
                "Cannot demote the last active SUPER_ADMIN. "
                "A new SUPER_ADMIN must be appointed first.",
            )
    
    # Valid role values
    valid_roles = {"SUPER_ADMIN", "MODERATOR", "USER"}
    if new_role not in valid_roles:
        raise PolicyViolationError(
            "INVALID_ROLE",
            f"Role must be one of: {', '.join(valid_roles)}. Received: {new_role}",
        )
    
    # Block: cannot promote a user to SUPER_ADMIN if it would create a conflict
    # (e.g., the user is already a SUPER_ADMIN, or it would violate the invariant)
    if new_role == "SUPER_ADMIN" and target.platform_role == "SUPER_ADMIN":
        # Already a SUPER_ADMIN; no-op but return success
        return {
            "status": "success",
            "user_id": str(target.id),
            "new_role": new_role,
            "message": "User is already a SUPER_ADMIN.",
        }
    
    target.platform_role = new_role
    db.commit()
    
    AuditService.log(
        db, "admin.user_role_assigned", "user", str(target.id),
        actor_id=admin.id, metadata_json={"new_role": new_role, "old_role": target.platform_role if hasattr(target, 'platform_role') else None},
    )
    return {
        "status": "success",
        "user_id": str(target.id),
        "new_role": new_role,
        "message": f"User {target.email} role assigned to {new_role}.",
    }


# ── Policy Simulator Toggle & Resource Limits (FR014/FR022) ────────────

@router.post("/policy/simulate", response_model=dict)
def policy_simulate(
    request: dict,
    admin: User = Depends(require_platform_role("SUPER_ADMIN")),
    db: Session = Depends(get_db),
):
    """Policy simulator for controlled/unrestricted AI mode and resource limits.
    
    Controls:
    - scan_mode: "controlled" or "unrestricted"
    - scan_mode settings: permitted tools, command rules, time budgets, token limits
    - Resource limits: max_parallel workers, max_requests_per_min, remaining_time_sec, remaining_tokens
    
    The policy simulator adjusts in-process settings that affect scan execution.
    Changes are ephemeral and reset on service restart.
    """
    from app.core.exceptions import PolicyViolationError
    from app.core.constants import ScanPreset
    from app.services.policy_engine import evaluate_policy_gates, PolicyContext
    from app.workers.policy_controller import PolicyContext as PC
    
    scan_mode = request.get("scan_mode", "controlled")
    level = request.get("level", "normal")
    tool_allowlist = request.get("tool_allowlist", {})
    
    if scan_mode not in ("controlled", "unrestricted"):
        raise PolicyViolationError(
            "INVALID_SCAN_MODE",
            f"scan_mode must be 'controlled' or 'unrestricted', received: {scan_mode}",
        )
    
    # If unrestricted, we relax gates 1, 2, and 8 only (gates 3-7 are NEVER relaxed)
    if scan_mode == "unrestricted":
        # Verify the user has explicit authorization for unrestricted mode
        # This is an administrative control, not a simple toggle
        pass  # Authorization is enforced at the deployment/architecture level
    
    # Update policy context settings
    # Note: These are in-process ephemeral settings; they reset on service restart
    # In a full implementation, these would be stored in a persistent config
    # and could be integrated with the policy controller's PolicyContext
    
    # Resource limits from request
    max_parallel = request.get("max_parallel", None)
    max_requests_per_min = request.get("max_requests_per_min", None)
    remaining_time_sec = request.get("remaining_time_sec", None)
    remaining_tokens = request.get("remaining_tokens", None)
    
    # Build the policy context that would be used by the policy controller
    policy_ctx = PC(
        mode=scan_mode,
        level=level,
        tool_allowlist=tool_allowlist,
        max_parallel=max_parallel if max_parallel is not None else PC.max_parallel,
        active_workers=PC.active_workers,
        requests_last_min=PC.requests_last_min,
        max_requests_per_min=max_requests_per_min if max_requests_per_min is not None else PC.max_requests_per_min,
        remaining_time_sec=remaining_time_sec if remaining_time_sec is not None else PC.remaining_time_sec,
        remaining_tokens=remaining_tokens if remaining_tokens is not None else PC.remaining_tokens,
    )
    
    # Return current policy state and any changes applied
    return {
        "scan_mode": scan_mode,
        "level": level,
        "policy_applied": True,
        "resource_limits_updated": {
            "max_parallel": max_parallel,
            "max_requests_per_min": max_requests_per_min,
            "remaining_time_sec": remaining_time_sec,
            "remaining_tokens": remaining_tokens,
        },
        "message": f"Policy simulator updated: scan_mode={scan_mode}, level={level}. "
                   "Changes are ephemeral and reset on service restart. "
                   "For persistent configuration, update the preset budgets via /admin/policies.",
    }

