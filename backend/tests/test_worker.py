"""Tests for the standalone scan worker process (`python -m app.worker`)."""
import asyncio
import uuid
from types import SimpleNamespace

import pytest

from app import worker


class FakeDb:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class DummySemaphore:
    def __init__(self):
        self.releases = 0

    def release(self):
        self.releases += 1


def test_make_worker_id_contains_hostname_and_pid():
    worker_id = worker.make_worker_id()
    assert worker_id.count("-") >= 2
    assert worker_id.rsplit("-", 1)[-1]
    assert len(worker_id.rsplit("-", 1)[-1]) == 6


@pytest.mark.asyncio
async def test_heartbeat_loop_sends_heartbeat_until_stopped(monkeypatch):
    stop_event = asyncio.Event()
    db = FakeDb()
    heartbeats = []

    async def fake_wait_for(awaitable, timeout):
        awaitable.close()
        raise asyncio.TimeoutError

    def fake_heartbeat(session, job_id, worker_id):
        heartbeats.append((session, job_id, worker_id))
        stop_event.set()

    monkeypatch.setattr(worker.asyncio, "wait_for", fake_wait_for)
    monkeypatch.setattr(worker, "SessionLocal", lambda: db)
    monkeypatch.setattr(worker.job_queue, "heartbeat", fake_heartbeat)

    job_id = uuid.uuid4()
    await worker._heartbeat_loop(job_id, "worker-1", stop_event)

    assert heartbeats == [(db, job_id, "worker-1")]
    assert db.closed is True


@pytest.mark.asyncio
async def test_heartbeat_loop_swallows_errors(monkeypatch, caplog):
    stop_event = asyncio.Event()
    db = FakeDb()

    async def fake_wait_for(awaitable, timeout):
        awaitable.close()
        raise asyncio.TimeoutError

    def boom(*_args):
        stop_event.set()
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(worker.asyncio, "wait_for", fake_wait_for)
    monkeypatch.setattr(worker, "SessionLocal", lambda: db)
    monkeypatch.setattr(worker.job_queue, "heartbeat", boom)

    await worker._heartbeat_loop(uuid.uuid4(), "worker-1", stop_event)

    assert db.closed is True
    assert any("Heartbeat failed" in record.message for record in caplog.records)


@pytest.mark.asyncio
async def test_run_job_completes_and_releases_semaphore(monkeypatch):
    calls = []

    async def fake_execute(scan_id):
        calls.append(("scan", scan_id))

    async def fake_heartbeat(*_args):
        calls.append(("heartbeat",))

    monkeypatch.setattr(worker, "execute_scan_job", fake_execute)
    monkeypatch.setattr(worker, "_heartbeat_loop", fake_heartbeat)
    monkeypatch.setattr(worker, "SessionLocal", FakeDb)
    monkeypatch.setattr(worker.job_queue, "complete", lambda db, job_id, worker_id: calls.append(("complete", job_id, worker_id)))
    monkeypatch.setattr(worker.job_queue, "fail", lambda *args: calls.append(("fail",) + args))

    semaphore = DummySemaphore()
    scan_id = uuid.uuid4()
    job_id = uuid.uuid4()
    await worker._run_job(job_id, scan_id, "worker-1", semaphore)

    assert ("scan", scan_id) in calls
    assert ("complete", job_id, "worker-1") in calls
    assert not any(call[0] == "fail" for call in calls)
    assert semaphore.releases == 1


@pytest.mark.asyncio
async def test_run_job_marks_failure_and_releases_semaphore(monkeypatch):
    calls = []

    async def failing_execute(scan_id):
        raise RuntimeError("engine exploded")

    async def fake_heartbeat(*_args):
        calls.append(("heartbeat",))

    monkeypatch.setattr(worker, "execute_scan_job", failing_execute)
    monkeypatch.setattr(worker, "_heartbeat_loop", fake_heartbeat)
    monkeypatch.setattr(worker, "SessionLocal", FakeDb)
    monkeypatch.setattr(worker.job_queue, "complete", lambda *args: calls.append(("complete",) + args))
    monkeypatch.setattr(worker.job_queue, "fail", lambda db, job_id, worker_id, error: calls.append(("fail", job_id, worker_id, error)))

    semaphore = DummySemaphore()
    job_id = uuid.uuid4()
    await worker._run_job(job_id, uuid.uuid4(), "worker-1", semaphore)

    failures = [call for call in calls if call[0] == "fail"]
    assert failures and failures[0][1] == job_id
    assert "engine exploded" in failures[0][3]
    assert semaphore.releases == 1


class FakeLoop:
    def __init__(self):
        self.time_value = 100.0
        self.signal_handlers = []

    def time(self):
        return self.time_value

    def add_signal_handler(self, sig, callback):
        raise NotImplementedError


@pytest.mark.asyncio
async def test_run_worker_reaps_claims_and_shuts_down(monkeypatch):
    captured = {}
    calls = {"reclaim": 0, "claim": 0, "signals": [], "runs": []}

    class CapturingEvent(asyncio.Event):
        def __init__(self):
            super().__init__()
            captured["shutdown"] = self

    fake_loop = FakeLoop()

    def fake_claim(db, worker_id, lease):
        calls["claim"] += 1
        if calls["claim"] == 1:
            return None
        captured["shutdown"].set()
        return SimpleNamespace(id=uuid.uuid4(), scan_id=uuid.uuid4())

    async def fake_run_job(job_id, scan_id, worker_id, semaphore):
        calls["runs"].append((job_id, scan_id, worker_id))

    def fake_reclaim(db, lease):
        calls["reclaim"] += 1
        return 1

    monkeypatch.setattr(worker.asyncio, "Event", CapturingEvent)
    monkeypatch.setattr(worker.asyncio, "get_running_loop", lambda: fake_loop)
    monkeypatch.setattr(worker, "SessionLocal", FakeDb)
    monkeypatch.setattr(worker, "_run_job", fake_run_job)
    monkeypatch.setattr(worker.job_queue, "reclaim_stale", fake_reclaim)
    monkeypatch.setattr(worker.job_queue, "claim", fake_claim)
    monkeypatch.setattr(worker.signal, "signal", lambda sig, handler: calls["signals"].append(sig))
    monkeypatch.setattr(worker.settings, "WORKER_MAX_CONCURRENCY", 1)

    await worker.run_worker()

    assert calls["reclaim"] == 1
    assert calls["claim"] == 2
    assert len(calls["runs"]) == 1
    assert captured["shutdown"].is_set()


@pytest.mark.asyncio
async def test_run_worker_survives_reaper_errors(monkeypatch):
    captured = {}

    class CapturingEvent(asyncio.Event):
        def __init__(self):
            super().__init__()
            captured["shutdown"] = self

    def broken_reclaim(*_args):
        raise RuntimeError("reaper down")

    def fake_claim(*_args):
        captured["shutdown"].set()
        return None

    monkeypatch.setattr(worker.asyncio, "Event", CapturingEvent)
    monkeypatch.setattr(worker.asyncio, "get_running_loop", lambda: FakeLoop())
    monkeypatch.setattr(worker, "SessionLocal", FakeDb)
    monkeypatch.setattr(worker.job_queue, "reclaim_stale", broken_reclaim)
    monkeypatch.setattr(worker.job_queue, "claim", fake_claim)
    monkeypatch.setattr(worker.signal, "signal", lambda *_: None)
    monkeypatch.setattr(worker.settings, "WORKER_MAX_CONCURRENCY", 1)

    await worker.run_worker()

    assert captured["shutdown"].is_set()
