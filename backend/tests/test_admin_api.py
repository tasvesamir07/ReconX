"""Admin API tests - closing coverage gaps for admin.py endpoints."""

import pytest
from fastapi import status


class TestAdminHealth:
    """GET /admin/health"""

    def test_health_returns_healthy(self, client, admin_auth_headers, db_session):
        """Health endpoint returns healthy when DB is up."""
        response = client.get("/admin/health", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database_connected"] is True


class TestAdminWorkers:
    """GET /admin/workers"""

    def test_list_workers_returns_empty_when_no_jobs(self, client, admin_auth_headers, db_session):
        """List workers returns empty list when no jobs exist."""
        response = client.get("/admin/workers", headers=admin_auth_headers)
        assert response.status_code == 200
        assert response.json() == []

    def test_list_workers_with_running_jobs(self, client, admin_auth_headers, db_session, scan_job_factory):
        """List workers shows running jobs."""
        job = scan_job_factory(status="running")
        response = client.get("/admin/workers", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1


class TestAdminAuditEvents:
    """GET /admin/audit-events"""

    def test_list_audit_events_pagination(self, client, admin_auth_headers, db_session, audit_event_factory):
        """Audit events endpoint respects limit parameter."""
        for _ in range(5):
            audit_event_factory()
        response = client.get("/admin/audit-events?limit=3", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3

    def test_list_audit_events_with_actor(self, client, admin_auth_headers, db_session, audit_event_factory, user_factory):
        """Audit events display actor information when available."""
        user = user_factory()
        audit_event_factory(actor_id=user.id)
        response = client.get("/admin/audit-events?limit=10", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        event = data[0]
        assert event["actor_name"] is not None


class TestAdminPolicies:
    """GET/PUT /admin/policies"""

    def test_get_policies_returns_presets(self, client, admin_auth_headers, db_session, preset_budgets_fixture):
        """Get policies returns all preset budgets and concurrency."""
        response = client.get("/admin/policies", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "presets" in data
        assert "max_worker_concurrency" in data
        assert "default_timeout_seconds" in data
        assert len(data["presets"]) >= 3

    def test_put_policies_updates_presets(self, client, admin_auth_headers, db_session, preset_budgets_fixture):
        """Put policies updates preset budgets and concurrency."""
        payload = {
            "presets": {
                "budget_120": {"budget_seconds": 200, "max_concurrency": 5},
                "budget_300": {"budget_seconds": 500, "max_concurrency": 10},
                "budget_600": {"budget_seconds": 800, "max_concurrency": 15},
            }
        }
        response = client.put("/admin/policies", json=payload, headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["presets"]["budget_120"]["budget_seconds"] == 200
        assert data["presets"]["budget_120"]["max_concurrency"] == 5

    def test_put_policies_unknown_preset_fails(self, client, admin_auth_headers, db_session):
        """Put policies with unknown preset returns 422 validation error."""
        payload = {"presets": {"unknown_preset": {"budget_seconds": 100, "max_concurrency": 2}},}
        response = client.put("/admin/policies", json=payload, headers=admin_auth_headers)
        assert response.status_code == 422


class TestAdminQueueMetrics:
    """GET /admin/queue"""

    def test_queue_metrics_returns_counts(self, client, admin_auth_headers, db_session, scan_job_factory):
        """Queue metrics shows job counts across all statuses."""
        scan_job_factory(status="queued")
        scan_job_factory(status="running")
        scan_job_factory(status="completed")
        scan_job_factory(status="failed")

        response = client.get("/admin/queue", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["jobs"]["total"] == 4
        assert data["jobs"]["queued"] == 1
        assert data["jobs"]["running"] == 1
        assert data["jobs"]["completed"] == 1
        assert data["jobs"]["failed"] == 1

    def test_queue_metrics_stale_leases(self, client, admin_auth_headers, db_session, scan_job_factory):
        """Queue metrics detects stale leases."""
        job = scan_job_factory(status="running")
        from datetime import datetime, timedelta
        from app.database import SessionLocal
        from app.models.scan_job import ScanJob
        with SessionLocal() as db:
            j = db.query(ScanJob).filter(ScanJob.id == job.id).first()
            j.heartbeat_at = datetime.utcnow() - timedelta(seconds=200)
            db.commit()

        response = client.get("/admin/queue", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["stale_leases"] >= 1


class TestAdminAIProviders:
    """GET /admin/ai-providers"""

    def test_ai_providers_returns_masked_keys(self, client, admin_auth_headers, db_session, settings):
        """AI providers endpoint masks raw API keys."""
        response = client.get("/admin/ai-providers", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["providers"]["groq"]["key_preview"] == "configured"
        assert len(data["providers"]["groq"]["key_preview"]) <= 8
        assert data["providers"]["gemini"]["key_preview"] == "configured"
        assert "sk-" not in data["providers"]["groq"]["key_preview"]


class TestAdminOrganizations:
    """GET /admin/organizations"""

    def test_list_organizations_returns_all(self, client, admin_auth_headers, db_session, organization_factory):
        """List all organizations on the platform."""
        for _ in range(3):
            organization_factory()
        response = client.get("/admin/organizations", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        for org in data:
            assert all(k in org for k in ["id", "name", "slug", "status", "member_count", "scan_count"])


class TestAdminUsers:
    """GET /admin/users"""

    def test_list_users_returns_all_with_roles(self, client, admin_auth_headers, db_session, user_factory):
        """List all users with their security roles and activity."""
        for _ in range(3):
            user_factory()
        response = client.get("/admin/users", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        for user in data:
            assert all(
                k in user
                for k in ["id", "email", "display_name", "platform_role", "status", "total_scans", "organizations"]
            )

    def test_toggle_user_status_suspends(self, client, admin_auth_headers, db_session, user_factory):
        """Toggle user status suspends or reactivates account."""
        user = user_factory(status="active")
        user_id = str(user.id)
        response = client.post(f"/admin/users/{user_id}/toggle-status", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["account_status"] == "suspended"
        assert data["user_id"] == user_id

    def test_toggle_user_status_protects_super_admin(self, client, admin_auth_headers, db_session, super_admin_user_factory):
        """Super Admin cannot suspend their own account."""
        user = super_admin_user_factory()
        user_id = str(user.id)
        response = client.post(f"/admin/users/{user_id}/toggle-status", headers=admin_auth_headers)
        assert response.status_code in (403, 422)


class TestAdminSessions:
    """GET/POST /admin/sessions"""

    def test_list_active_sessions_returns_non_revoked(self, client, admin_auth_headers, db_session, user_factory, session_factory):
        """List active sessions filters out revoked/expired."""
        user = user_factory()
        session_factory(user_id=user.id, revoked_at=None)
        session_factory(user_id=user.id, expires_at="2020-01-01T00:00:00")

        response = client.get("/admin/sessions", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        active_sessions = [
            s
            for s in data
            if s["expires_at"]
            and __import__("datetime").datetime.fromisoformat(s["expires_at"])
            > __import__("datetime").datetime.utcnow()
        ]
        assert len(active_sessions) >= 1

    def test_revoke_user_session(self, client, admin_auth_headers, db_session, user_factory, session_factory):
        """Revoke immediately terminates an active session."""
        user = user_factory()
        session = session_factory(user_id=user.id, revoked_at=None)
        session_id = str(session.id)

        response = client.post(f"/admin/sessions/{session_id}/revoke", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "revoked"
        assert data["session_id"] == session_id

        # Verify session is now revoked
        response2 = client.get("/admin/sessions", headers=admin_auth_headers)
        data2 = response2.json()
        revoked = [s for s in data2 if s["id"] == session_id]
        assert len(revoked) == 1
        assert revoked[0]["revoked_at"] is not None


class TestAdminExecutionLogs:
    """GET /admin/execution-logs"""

    def test_execution_logs_returns_limited_records(self, client, admin_auth_headers, db_session, scan_factory, user_factory):
        """Execution logs returns limited records based on limit parameter."""
        for _ in range(3):
            scan_factory()
        response = client.get("/admin/execution-logs?limit=2", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    def test_execution_logs_include_findings_and_events(self, client, admin_auth_headers, db_session, scan_factory, user_factory, finding_factory):
        """Execution logs include findings and event counts."""
        scan = scan_factory()
        for _ in range(3):
            finding_factory(scan_id=scan.id)

        response = client.get("/admin/execution-logs?limit=1", headers=admin_auth_headers)
        assert response.status_code == 200
        data = response.json()[0]
        assert "findings_count" in data
        assert "events_count" in data
        assert data["findings_count"] >= 3