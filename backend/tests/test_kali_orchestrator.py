"""Tests for the Kali/native scan orchestrator and its result ingestion."""
import json
import os
import uuid
from types import SimpleNamespace

import pytest

from app.core.constants import PRESET_BUDGETS, ScanPreset
from app.core.job_signing import verify_job_config
from app.models.scan import CheckRun
from app.workers import kali_orchestrator
from app.workers.kali_orchestrator import (
    KaliWorkerOrchestrator,
    budget_for,
    compute_hash,
    to_wsl_path,
)


class FakeDb:
    def __init__(self, scan=None):
        self.added = []
        self.commits = 0
        self.scan = scan
        self.refreshed = 0

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.commits += 1

    def refresh(self, scan):
        self.refreshed += 1
        if self.scan is not None:
            scan.status = self.scan


def make_scan(**overrides):
    values = dict(
        id=uuid.uuid4(),
        target_url="https://example.com",
        preset="normal",
        budget_seconds_snapshot=300,
        status="running",
    )
    values.update(overrides)
    return SimpleNamespace(**values)


# ── helpers ───────────────────────────────────────────────────────────────

def test_compute_hash_is_deterministic_and_order_insensitive():
    first = compute_hash({"b": 2, "a": [1, 3]})
    second = compute_hash({"a": [1, 3], "b": 2})
    assert first == second
    assert len(first) == 64


def test_to_wsl_path():
    expected = os.path.abspath("/tmp/jobs").replace("\\", "/")
    if os.name == "nt" and len(expected) >= 2 and expected[1] == ":":
        expected = f"/mnt/{expected[0].lower()}{expected[2:]}"
        assert to_wsl_path(r"F:\project\jobs") == "/mnt/f/project/jobs"
    assert to_wsl_path("/tmp/jobs") == expected


def test_budget_for_prefers_snapshot_then_preset_then_default():
    assert budget_for(make_scan(budget_seconds_snapshot=900)) == 900
    assert budget_for(make_scan(budget_seconds_snapshot=0, preset="normal")) == PRESET_BUDGETS[ScanPreset.NORMAL]
    assert budget_for(make_scan(budget_seconds_snapshot=0, preset="unknown")) == 120


def test_is_wsl_kali_available_false_when_not_windows(monkeypatch):
    monkeypatch.setattr(kali_orchestrator.os, "name", "posix")
    assert KaliWorkerOrchestrator.is_wsl_kali_available() is False


def test_is_wsl_kali_available_detects_distro(monkeypatch):
    monkeypatch.setattr(kali_orchestrator.os, "name", "nt")
    monkeypatch.setattr(kali_orchestrator.subprocess, "CREATE_NO_WINDOW", 0, raising=False)

    seen = {}

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        return SimpleNamespace(stdout="Ubuntu\nkali-linux\n")

    monkeypatch.setattr(kali_orchestrator.subprocess, "run", fake_run)
    assert KaliWorkerOrchestrator.is_wsl_kali_available() is True
    assert seen["cmd"][0] == "wsl.exe"


def test_is_wsl_kali_available_handles_errors(monkeypatch):
    monkeypatch.setattr(kali_orchestrator.os, "name", "nt")
    monkeypatch.setattr(kali_orchestrator.subprocess, "CREATE_NO_WINDOW", 0, raising=False)

    def broken_run(*_args, **_kwargs):
        raise FileNotFoundError("wsl.exe missing")

    monkeypatch.setattr(kali_orchestrator.subprocess, "run", broken_run)
    assert KaliWorkerOrchestrator.is_wsl_kali_available() is False


# ── native execution path ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_execute_kali_scan_native_success(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_orchestrator, "JOBS_DIR", str(tmp_path))
    monkeypatch.setattr(kali_orchestrator.settings, "SCAN_EXECUTION_BACKEND", "native")
    killed = []

    monkeypatch.setattr(
        KaliWorkerOrchestrator,
        "_log_event",
        staticmethod(lambda *args: killed.append(args)),
    )

    captured = {}

    async def fake_secure_scan(**kwargs):
        captured.update(kwargs)
        return True

    async def fake_process(db, scan, job_dir, evidence_path, started_checks):
        captured["processed"] = True
        return True

    monkeypatch.setattr(kali_orchestrator, "execute_secure_scan", fake_secure_scan)
    monkeypatch.setattr(KaliWorkerOrchestrator, "_process_scan_results", fake_process)

    scan = make_scan()
    result = await KaliWorkerOrchestrator.execute_kali_scan(
        FakeDb(), scan, SimpleNamespace(id="asset"), "example.com", "93.184.216.34"
    )

    assert result is True
    assert captured["processed"] is True
    assert captured["scan_id"] == scan.id
    assert captured["time_budget"] == 300

    config_path = tmp_path / f"job_{str(scan.id)[:8]}" / "config.json"
    envelope = json.loads(config_path.read_text(encoding="utf-8"))
    assert verify_job_config(envelope, kali_orchestrator.settings.worker_job_signing_secret) is True
    assert envelope["scan_id"] == str(scan.id)
    assert envelope["canonical_host"] == "example.com"


@pytest.mark.asyncio
async def test_execute_kali_scan_native_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_orchestrator, "JOBS_DIR", str(tmp_path))
    monkeypatch.setattr(kali_orchestrator.settings, "SCAN_EXECUTION_BACKEND", "native")
    monkeypatch.setattr(KaliWorkerOrchestrator, "_log_event", staticmethod(lambda *args: None))

    async def failing_scan(**kwargs):
        return False

    monkeypatch.setattr(kali_orchestrator, "execute_secure_scan", failing_scan)
    result = await KaliWorkerOrchestrator.execute_kali_scan(
        FakeDb(), make_scan(), SimpleNamespace(), "example.com", "127.0.0.1"
    )
    assert result is False


@pytest.mark.asyncio
async def test_execute_kali_scan_wsl_path_launches_process(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_orchestrator, "JOBS_DIR", str(tmp_path))
    monkeypatch.setattr(kali_orchestrator.settings, "SCAN_EXECUTION_BACKEND", "auto")
    monkeypatch.setattr(KaliWorkerOrchestrator, "is_wsl_kali_available", classmethod(lambda cls: True))
    monkeypatch.setattr(KaliWorkerOrchestrator, "_log_event", staticmethod(lambda *args: None))

    launched = {}

    class FakeProc:
        returncode = 0

        def poll(self):
            return 0

    def fake_popen(cmd, env=None):
        launched["cmd"] = cmd
        launched["env"] = env
        return FakeProc()

    async def fake_monitor(*args, **kwargs):
        launched["monitored"] = (args, kwargs)
        return True

    monkeypatch.setattr(kali_orchestrator.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(KaliWorkerOrchestrator, "_monitor_wsl_process", fake_monitor)

    result = await KaliWorkerOrchestrator.execute_kali_scan(
        FakeDb(), make_scan(), SimpleNamespace(), "example.com", "127.0.0.1"
    )
    assert result is True
    assert launched["cmd"][0] == "cmd.exe"
    assert "RECONX_JOB_SIGNING_SECRET" in launched["env"]
    assert "RECONX_JOB_SIGNING_SECRET" in launched["env"]["WSLENV"].split(":")


@pytest.mark.asyncio
async def test_execute_kali_scan_wsl_launch_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_orchestrator, "JOBS_DIR", str(tmp_path))
    monkeypatch.setattr(kali_orchestrator.settings, "SCAN_EXECUTION_BACKEND", "auto")
    monkeypatch.setattr(KaliWorkerOrchestrator, "is_wsl_kali_available", classmethod(lambda cls: True))
    events = []
    monkeypatch.setattr(KaliWorkerOrchestrator, "_log_event", staticmethod(lambda *args: events.append(args)))

    def broken_popen(*_args, **_kwargs):
        raise OSError("cannot start")

    monkeypatch.setattr(kali_orchestrator.subprocess, "Popen", broken_popen)

    result = await KaliWorkerOrchestrator.execute_kali_scan(
        FakeDb(), make_scan(), SimpleNamespace(), "example.com", "127.0.0.1"
    )
    assert result is False
    assert any("Failed to start scan engine" in event[4] for event in events)


# ── evidence ingestion ────────────────────────────────────────────────────

def write_evidence(tmp_path, payload):
    path = tmp_path / "evidence.json"
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


@pytest.mark.asyncio
async def test_process_scan_results_updates_and_creates_check_runs(tmp_path):
    db = FakeDb()
    scan = make_scan()
    existing = SimpleNamespace(id=None, status="running", finished_at=None, exit_code=None, output_summary=None)
    started_checks = {"headers.security_headers": existing}
    evidence_path = write_evidence(tmp_path, [
        {
            "capability_id": "headers.security_headers",
            "status": "ok",
            "summary": "all headers present",
            "normalized_data": {"hsts": True},
            "confidence": 0.9,
        },
        {"capability_id": "tls.certificate", "status": "skipped", "summary": "not applicable"},
        {"capability_id": "dns.records", "status": "error", "summary": "timeout"},
        {"capability_id": "engine.manifest", "status": "ok", "normalized_data": {"manifest": 1}},
        {"capability_id": "ports.scan", "status": "running"},
    ])

    result = await KaliWorkerOrchestrator._process_scan_results(
        db, scan, str(tmp_path), evidence_path, started_checks
    )

    assert result is True
    assert existing.status == "success"
    assert existing.exit_code == 0
    assert existing.output_summary == "all headers present"
    assert started_checks["tls.certificate"].status == "skipped"
    assert started_checks["tls.certificate"].exit_code is None
    assert started_checks["dns.records"].status == "failed"
    assert started_checks["dns.records"].exit_code == 1
    # Unknown evidence status defaults to success.
    assert started_checks["ports.scan"].status == "success"
    # engine.manifest never gets a check run.
    assert "engine.manifest" not in started_checks
    check_runs = [item for item in db.added if isinstance(item, CheckRun)]
    assert len(check_runs) == 3
    assert db.commits >= 2


@pytest.mark.asyncio
async def test_process_scan_results_marks_unfinished_checks_failed(tmp_path):
    db = FakeDb()
    still_running = SimpleNamespace(id=None, status="running", finished_at=None, exit_code=None, output_summary=None)
    started_checks = {"headers.security_headers": still_running}
    evidence_path = write_evidence(tmp_path, [])
    assert await KaliWorkerOrchestrator._process_scan_results(
        db, make_scan(), str(tmp_path), evidence_path, started_checks
    ) is True
    assert still_running.status == "failed"
    assert still_running.finished_at is not None


@pytest.mark.asyncio
async def test_process_scan_results_handles_missing_or_bad_files(tmp_path):
    db = FakeDb()
    missing = str(tmp_path / "missing.json")
    assert await KaliWorkerOrchestrator._process_scan_results(db, make_scan(), str(tmp_path), missing, {}) is False

    bad = tmp_path / "bad.json"
    bad.write_text("{not-json", encoding="utf-8")
    assert await KaliWorkerOrchestrator._process_scan_results(db, make_scan(), str(tmp_path), str(bad), {}) is False


# ── WSL monitor ───────────────────────────────────────────────────────────

def monitor_args(tmp_path, scan, proc, time_budget=120):
    return dict(
        db=FakeDb(),
        scan=scan,
        proc=proc,
        job_dir=str(tmp_path),
        events_path=str(tmp_path / "events.jsonl"),
        evidence_path=str(tmp_path / "evidence.json"),
        status_path=str(tmp_path / "status.json"),
        cancel_path=str(tmp_path / "cancel.flag"),
        time_budget=time_budget,
        started_checks={},
    )


@pytest.mark.asyncio
async def test_monitor_wsl_process_streams_events_and_ingests_results(tmp_path, monkeypatch):
    clock = {"now": 0.0}

    async def fake_sleep(seconds):
        clock["now"] += 1.0

    monkeypatch.setattr(kali_orchestrator.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(kali_orchestrator.time, "time", lambda: clock["now"])
    logged = []
    monkeypatch.setattr(KaliWorkerOrchestrator, "_log_event", staticmethod(lambda *args: logged.append(args)))

    async def fake_process(db, scan, job_dir, evidence_path, started_checks):
        return True

    monkeypatch.setattr(KaliWorkerOrchestrator, "_process_scan_results", fake_process)

    events = [
        {"event_type": "check_start", "severity": "info", "message": "probe: headers.security_headers starting"},
        "not-json",
        {"event_type": "worker", "severity": "info", "message": "still working"},
    ]
    (tmp_path / "events.jsonl").write_text(
        "\n".join(json.dumps(e) if isinstance(e, dict) else e for e in events), encoding="utf-8"
    )
    (tmp_path / "status.json").write_text(json.dumps({"status": "completed"}), encoding="utf-8")

    proc = SimpleNamespace(poll=lambda: None)
    args = monitor_args(tmp_path, make_scan(), proc)
    args["db"].scan = "running"
    result = await KaliWorkerOrchestrator._monitor_wsl_process(**args)
    assert result is True
    assert args["db"].refreshed == 1
    assert "headers.security_headers" in args["started_checks"]
    assert len(logged) == 2


@pytest.mark.asyncio
async def test_monitor_wsl_process_cancellation_writes_flag(tmp_path, monkeypatch):
    clock = {"now": 0.0}

    async def fake_sleep(seconds):
        clock["now"] += 1.0

    monkeypatch.setattr(kali_orchestrator.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(kali_orchestrator.time, "time", lambda: clock["now"])
    monkeypatch.setattr(KaliWorkerOrchestrator, "_log_event", staticmethod(lambda *args: None))

    async def fake_process(*_args, **_kwargs):
        return True

    monkeypatch.setattr(KaliWorkerOrchestrator, "_process_scan_results", fake_process)

    proc = SimpleNamespace(poll=lambda: None)
    args = monitor_args(tmp_path, make_scan(), proc)
    args["db"].scan = "cancelled"
    assert await KaliWorkerOrchestrator._monitor_wsl_process(**args) is True
    assert (tmp_path / "cancel.flag").exists()


@pytest.mark.asyncio
async def test_monitor_wsl_process_reports_unexpected_exit(tmp_path, monkeypatch):
    clock = {"now": 0.0}

    async def fake_sleep(seconds):
        clock["now"] += 4.0

    monkeypatch.setattr(kali_orchestrator.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(kali_orchestrator.time, "time", lambda: clock["now"])
    events = []
    monkeypatch.setattr(KaliWorkerOrchestrator, "_log_event", staticmethod(lambda *args: events.append(args)))

    async def fake_process(*_args, **_kwargs):
        return True

    monkeypatch.setattr(KaliWorkerOrchestrator, "_process_scan_results", fake_process)

    proc = SimpleNamespace(poll=lambda: 1, returncode=1)
    args = monitor_args(tmp_path, make_scan(), proc)
    args["db"].scan = "running"
    assert await KaliWorkerOrchestrator._monitor_wsl_process(**args) is True
    assert any("exited unexpectedly" in event[4] for event in events)
