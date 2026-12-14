"""Tests for the hardening helpers and secure subprocess wrapper.

The host may be Windows or Linux, so platform-specific hardening calls are
verified through their return contracts and mocked primitives rather than by
weakening the real process.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.workers import secure_runner
from app.workers.secure_runner import (
    SECCOMP_ALLOWLIST,
    SecureWorkerRunner,
    apply_seccomp_filter,
    build_seccomp_filter,
    drop_capabilities,
    execute_secure_scan,
    setup_filesystem_isolation,
    setup_network_namespace,
    setup_resource_limits,
)

# ── seccomp ───────────────────────────────────────────────────────────────

def test_build_seccomp_filter_is_well_formed():
    blob = build_seccomp_filter()
    assert isinstance(blob, bytes)
    assert len(blob) % 8 == 0
    # Header (4 instructions) + one allow+kill pair per syscall + final kill.
    expected = (4 + 2 * len(SECCOMP_ALLOWLIST & set(secure_runner.SYSCALL_NUMBERS)) + 1) * 8
    assert len(blob) >= expected


def test_build_seccomp_filter_empty_allowlist():
    blob = build_seccomp_filter(allowlist=set())
    # arch load + arch check + kill + syscall load + kill = 5 instructions
    assert len(blob) == 5 * 8


def test_apply_seccomp_filter_never_raises():
    assert apply_seccomp_filter(b"\x00" * 8) in (True, False)


def test_drop_capabilities_never_raises():
    assert drop_capabilities() in (True, False)
    assert drop_capabilities(keep=["CAP_NET_RAW"]) in (True, False)


# ── resource limits / namespaces ──────────────────────────────────────────

def test_setup_resource_limits_without_resource_module(monkeypatch):
    monkeypatch.setattr(secure_runner, "resource", None)
    assert setup_resource_limits() is False


def test_setup_resource_limits_applies_all_limits(monkeypatch):
    calls = []

    fake = SimpleNamespace(
        RLIMIT_CPU=1,
        RLIMIT_AS=2,
        RLIMIT_FSIZE=3,
        RLIMIT_NOFILE=4,
        RLIMIT_CORE=5,
        setrlimit=lambda which, values: calls.append((which, values)),
    )
    monkeypatch.setattr(secure_runner, "resource", fake)
    assert setup_resource_limits(cpu_seconds=60, memory_mb=256, file_size_mb=10, max_fds=64) is True
    assert [which for which, _ in calls] == [1, 2, 3, 4, 5]
    assert calls[0][1] == (60, 70)
    assert calls[1][1] == (256 * 1024 * 1024, 256 * 1024 * 1024)
    assert calls[4][1] == (0, 0)


def test_setup_resource_limits_failure_is_caught(monkeypatch):
    def boom(*_):
        raise ValueError("not permitted")

    fake = SimpleNamespace(
        RLIMIT_CPU=1,
        RLIMIT_AS=2,
        RLIMIT_FSIZE=3,
        RLIMIT_NOFILE=4,
        RLIMIT_CORE=5,
        setrlimit=boom,
    )
    monkeypatch.setattr(secure_runner, "resource", fake)
    assert setup_resource_limits() is False


def test_namespace_and_filesystem_helpers():
    assert setup_network_namespace(isolate=False) is True
    assert setup_network_namespace(isolate=True) is True
    assert setup_filesystem_isolation("/tmp/job", "/tmp/storage", ["/etc"]) is True


# ── SecureWorkerRunner lifecycle ──────────────────────────────────────────

def _runner(tmp_path, **overrides):
    script = tmp_path / "runner.py"
    script.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    options = dict(
        job_dir=str(tmp_path),
        runner_script=str(script),
        config={"scan": "x"},
        time_budget=30,
        enable_seccomp=False,
        enable_capability_drop=False,
        enable_network_isolation=False,
        enable_resource_limits=False,
    )
    options.update(overrides)
    return SecureWorkerRunner(**options)


def test_runner_build_command(tmp_path):
    runner = _runner(tmp_path)
    command = runner._build_command()
    assert command[0] == sys.executable
    assert command[1] == str(Path(tmp_path / "runner.py").resolve())
    assert command[2] == str(Path(tmp_path).resolve())


def test_runner_pre_exec_runs_all_branches(tmp_path):
    runner = _runner(
        tmp_path,
        enable_seccomp=True,
        enable_capability_drop=True,
        enable_resource_limits=True,
    )
    runner._pre_exec()  # must never raise on any platform


def test_runner_start_wait_and_status(tmp_path):
    runner = _runner(tmp_path, extra_env={"RX_FLAG": "1"})
    assert runner.is_running() is False
    assert runner.terminate() is True
    assert runner.start() is True
    assert runner.wait(timeout=30) == 0
    assert runner.is_running() is False
    assert runner.terminate() is True
    stderr_log = tmp_path / "worker_stderr.log"
    assert stderr_log.exists()


def test_runner_start_failure_when_job_dir_missing(tmp_path):
    script = tmp_path / "runner.py"
    script.write_text("pass\n", encoding="utf-8")
    runner = SecureWorkerRunner(
        job_dir=str(tmp_path / "does-not-exist"),
        runner_script=str(script),
        config={},
        time_budget=5,
        enable_seccomp=False,
        enable_capability_drop=False,
        enable_network_isolation=False,
        enable_resource_limits=False,
    )
    assert runner.start() is False


# ── execute_secure_scan ───────────────────────────────────────────────────

class FakeRunner:
    start_result = True
    running_states = [False]
    returncode = 0
    stderr_text = ""

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self._stderr_file = None
        self.process = SimpleNamespace(returncode=FakeRunner.returncode)
        FakeRunner.instance = self

    def start(self):
        if self.start_result:
            # Materialise the stderr log the real runner writes.
            log = Path(self.kwargs["job_dir"]) / "worker_stderr.log"
            if FakeRunner.stderr_text:
                log.write_text(FakeRunner.stderr_text, encoding="utf-8")
            self._stderr_file = open(log, "a", encoding="utf-8")
        return self.start_result

    def is_running(self):
        if len(FakeRunner.running_states) > 1:
            return FakeRunner.running_states.pop(0)
        return FakeRunner.running_states[0]

    def terminate(self):
        FakeRunner.terminated = True


class FakeQuery:
    def __init__(self, scan):
        self.scan = scan

    def filter(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.scan


class FakeDb:
    def __init__(self, scan=None):
        self.scan = scan or SimpleNamespace(status="running")
        self.added = []
        self.commits = 0

    def query(self, *_args, **_kwargs):
        return FakeQuery(self.scan)

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.commits += 1


@pytest.fixture
def fake_runner(monkeypatch):
    FakeRunner.start_result = True
    FakeRunner.running_states = [False]
    FakeRunner.returncode = 0
    FakeRunner.stderr_text = ""
    FakeRunner.terminated = False
    monkeypatch.setattr(secure_runner, "SecureWorkerRunner", FakeRunner)
    return FakeRunner


@pytest.mark.asyncio
async def test_execute_secure_scan_success(tmp_path, fake_runner):
    events = [
        {"event_type": "check_start", "severity": "info", "message": "probe: headers.security_headers"},
        {"event_type": "worker", "severity": "info", "message": "hello"},
        "not-json",
    ]
    (tmp_path / "events.jsonl").write_text(
        "\n".join(json.dumps(e) if not isinstance(e, str) else e for e in events),
        encoding="utf-8",
    )
    logged = []
    db = FakeDb()
    result = await execute_secure_scan(
        job_dir=str(tmp_path),
        runner_script="runner.py",
        config={"a": 1},
        time_budget=10,
        db_session=db,
        scan_id="scan-1",
        log_event_fn=lambda *args: logged.append(args),
    )
    assert result is True
    assert any(event[3] == "probe: headers.security_headers" for event in logged)
    assert any(getattr(item, "capability_id", None) == "headers.security_headers" for item in db.added)
    assert any("exited cleanly" in event[3] for event in logged)


@pytest.mark.asyncio
async def test_execute_secure_scan_start_failure(tmp_path, fake_runner):
    fake_runner.start_result = False
    logged = []
    result = await execute_secure_scan(
        job_dir=str(tmp_path),
        runner_script="runner.py",
        config={},
        time_budget=10,
        db_session=FakeDb(),
        scan_id="scan-1",
        log_event_fn=lambda *args: logged.append(args),
    )
    assert result is False
    assert any("Failed to start" in event[3] for event in logged)


@pytest.mark.asyncio
async def test_execute_secure_scan_timeout_and_error_output(tmp_path, fake_runner, monkeypatch):
    clock = {"now": 1_000.0}

    async def fast_sleep(seconds):
        clock["now"] += max(seconds, 1.0)

    monkeypatch.setattr(secure_runner.asyncio, "sleep", fast_sleep)
    monkeypatch.setattr(secure_runner.time, "time", lambda: clock["now"])
    fake_runner.running_states = [True]
    logged = []
    result = await execute_secure_scan(
        job_dir=str(tmp_path),
        runner_script="runner.py",
        config={},
        time_budget=0,
        db_session=FakeDb(),
        scan_id="scan-1",
        log_event_fn=lambda *args: logged.append(args),
    )
    assert result is False
    assert fake_runner.terminated is True
    assert any("timeout" in event[3].lower() for event in logged)


@pytest.mark.asyncio
async def test_execute_secure_scan_nonzero_exit_reports_stderr(tmp_path, fake_runner):
    fake_runner.returncode = 2
    fake_runner.stderr_text = "signature verification failed"
    logged = []
    result = await execute_secure_scan(
        job_dir=str(tmp_path),
        runner_script="runner.py",
        config={},
        time_budget=10,
        db_session=FakeDb(),
        scan_id="scan-1",
        log_event_fn=lambda *args: logged.append(args),
    )
    assert result is False
    assert any("signature verification failed" in event[3] for event in logged)


@pytest.mark.asyncio
async def test_execute_secure_scan_cancellation(tmp_path, fake_runner, monkeypatch):
    async def fast_sleep(_seconds):
        return None

    monkeypatch.setattr(secure_runner.asyncio, "sleep", fast_sleep)
    fake_runner.running_states = [True, False]
    logged = []
    result = await execute_secure_scan(
        job_dir=str(tmp_path),
        runner_script="runner.py",
        config={},
        time_budget=10,
        db_session=FakeDb(scan=SimpleNamespace(status="cancelled")),
        scan_id="scan-1",
        log_event_fn=lambda *args: logged.append(args),
    )
    assert (tmp_path / "cancel.flag").exists()
    assert fake_runner.terminated is True
    # After the cancellation break the fake runner is no longer running.
    assert result is True
