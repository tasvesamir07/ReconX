import asyncio
import hashlib
import json
import logging
import os
import platform
import subprocess
import time
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.config import settings
from app.core.constants import PRESET_BUDGETS, ScanPreset
from app.core.job_signing import sign_job_config
from app.models.authorization import ApprovedAsset
from app.models.base import utc_now
from app.models.evidence import Evidence
from app.models.scan import CheckRun, Scan
from app.workers.secure_runner import execute_secure_scan

logger = logging.getLogger("reconx.worker.orchestrator")

RUNNER_SCRIPT = os.path.abspath(os.path.join(os.path.dirname(__file__), "kali_worker_runner.py"))
JOBS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "jobs"))

# Worker evidence status -> CheckRun status
_CHECK_STATUS = {"ok": "success", "skipped": "skipped", "error": "failed"}


def compute_hash(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def to_wsl_path(win_path: str) -> str:
    r"""Converts a Windows path (e.g. F:\project\...) to WSL mount path (/mnt/f/project/...)."""
    norm = os.path.abspath(win_path).replace("\\", "/")
    if len(norm) >= 2 and norm[1] == ":":
        drive = norm[0].lower()
        return f"/mnt/{drive}{norm[2:]}"
    return norm


def budget_for(scan: Scan) -> int:
    if scan.budget_seconds_snapshot:
        return int(scan.budget_seconds_snapshot)
    try:
        return PRESET_BUDGETS[ScanPreset(scan.preset)]
    except (ValueError, KeyError):
        return 120


class KaliWorkerOrchestrator:
    """
    Dispatches the deterministic scan engine (kali_worker_runner.py) and streams
    its telemetry and evidence into the database.

    Runtime selection:
      - Windows with a 'kali-linux' WSL distribution: runs inside Kali in a visible terminal
      - otherwise: runs the same engine natively with this Python interpreter
        (Linux hosts and Docker images include nmap / dig / nuclei; see Dockerfile)
    
    Security hardening:
      - Linux: seccomp-bpf syscall filtering, capability dropping, resource limits
      - Process isolation via new session and process group
      - Filesystem isolation via job directory isolation
    """

    @staticmethod
    def is_wsl_kali_available() -> bool:
        if os.name != "nt":
            return False
        try:
            res = subprocess.run(
                ["wsl.exe", "-l", "-q"], capture_output=True, text=True, timeout=4,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return "kali-linux" in res.stdout.replace("\x00", "").lower()
        except Exception as e:
            logger.warning(f"Error checking WSL Kali availability: {e}")
            return False

    # Backwards-compatible name used by older callers
    is_kali_available = is_wsl_kali_available

    @classmethod
    async def execute_kali_scan(
        cls,
        db: Session,
        scan: Scan,
        asset: ApprovedAsset,
        canonical_host: str,
        resolved_ip: str,
    ) -> bool:
        """Runs the scan engine for this scan. Returns True when evidence was ingested."""
        scan_id_str = str(scan.id)
        short_id = scan_id_str[:8]
        job_dir = os.path.join(JOBS_DIR, f"job_{short_id}")
        os.makedirs(job_dir, exist_ok=True)

        config_path = os.path.join(job_dir, "config.json")
        events_path = os.path.join(job_dir, "events.jsonl")
        evidence_path = os.path.join(job_dir, "evidence.json")
        status_path = os.path.join(job_dir, "status.json")
        cancel_path = os.path.join(job_dir, "cancel.flag")
        for f in (events_path, evidence_path, status_path, cancel_path, os.path.join(job_dir, "nuclei.jsonl")):
            if os.path.exists(f):
                try:
                    os.remove(f)
                except OSError:
                    pass

        time_budget = budget_for(scan)
        job_config = {
            "scan_id": scan_id_str,
            "target_url": scan.target_url,
            "canonical_host": canonical_host,
            "resolved_ip": resolved_ip,
            "preset": scan.preset,
            "time_budget": time_budget,
            "nuclei_path": settings.NUCLEI_PATH or None,
            "nuclei_rate_limit": settings.NUCLEI_RATE_LIMIT,
            "groq_api_keys": settings.groq_keys_list,
            "groq_model": settings.GROQ_MODEL,
            "gemini_api_keys": settings.gemini_keys_list,
            "gemini_model": settings.GEMINI_MODEL,
        }
        # Sign the envelope so the engine can reject tampered job files.
        signed_job_config = sign_job_config(job_config, settings.worker_job_signing_secret)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(signed_job_config, f, indent=2)

        cls._print_scan_banner(scan, canonical_host, resolved_ip, time_budget)
        backend = (settings.SCAN_EXECUTION_BACKEND or "auto").strip().lower()
        use_wsl = backend != "native" and cls.is_wsl_kali_available()
        if use_wsl:
            # WSL path - runs in Kali Linux terminal window (less isolated)
            cmd = [
                "cmd.exe", "/c", "start",
                f"ReconX Scan Engine [{short_id} - {canonical_host}]",
                "wsl.exe", "-d", "kali-linux", "bash", "-c",
                f"python3 '{to_wsl_path(RUNNER_SCRIPT)}' '{to_wsl_path(job_dir)}'; echo ''; "
                f"echo 'Scan complete. This window closes in 15s...'; read -t 15 || true",
            ]
            cls._log_event(db, scan.id, "lifecycle", "info", "Dispatching scan engine to Kali Linux worker (WSL2).")
            logger.info(f"Launching scan engine for scan {short_id} ({canonical_host}) via WSL Kali")
            
            try:
                env = os.environ.copy()
                env["RECONX_JOB_SIGNING_SECRET"] = settings.worker_job_signing_secret
                # WSL only forwards the Windows variables listed in WSLENV.
                wsl_env = [v for v in env.get("WSLENV", "").split(":") if v]
                if "RECONX_JOB_SIGNING_SECRET" not in wsl_env:
                    wsl_env.append("RECONX_JOB_SIGNING_SECRET")
                env["WSLENV"] = ":".join(wsl_env)
                proc = subprocess.Popen(cmd, env=env)
            except Exception as e:
                logger.error(f"Failed to start scan engine: {e}")
                cls._log_event(db, scan.id, "error", "critical", f"Failed to start scan engine: {e}")
                return False

            # Monitor WSL process (limited isolation)
            return await cls._monitor_wsl_process(
                db, scan, proc, job_dir, events_path, evidence_path, status_path, cancel_path, time_budget, started_checks={}
            )
        else:
            # Native Linux path - use secure runner with hardening
            cls._log_event(db, scan.id, "lifecycle", "info", 
                          "Dispatching scan engine to native worker runtime with security hardening (seccomp, capabilities, resource limits).")
            logger.info(f"Launching scan engine for scan {short_id} ({canonical_host}) via native secure runner")

            # Use the secure runner for native execution
            def log_event_fn(scan_id, event_type, severity, message):
                cls._log_event(db, scan_id, event_type, severity, message)

            started_checks: Dict[str, CheckRun] = {}
            success = await execute_secure_scan(
                job_dir=job_dir,
                runner_script=RUNNER_SCRIPT,
                config=job_config,
                time_budget=time_budget,
                db_session=db,
                scan_id=scan.id,
                log_event_fn=log_event_fn,
                started_checks=started_checks,
                extra_env={"RECONX_JOB_SIGNING_SECRET": settings.worker_job_signing_secret},
            )

            if not success:
                logger.warning(f"Secure scan execution failed for scan {short_id}")
                return False

            # Process results (same as before)
            return await cls._process_scan_results(db, scan, job_dir, evidence_path, started_checks=started_checks)

    @classmethod
    async def _monitor_wsl_process(
        cls,
        db: Session,
        scan: Scan,
        proc: subprocess.Popen,
        job_dir: str,
        events_path: str,
        evidence_path: str,
        status_path: str,
        cancel_path: str,
        time_budget: int,
        started_checks: Dict[str, CheckRun],
    ) -> bool:
        """Monitors WSL-based scan process (limited isolation)."""
        processed_lines = 0
        start_time = time.time()
        max_wait_seconds = time_budget + 90
        exited_at = None

        while time.time() - start_time < max_wait_seconds:
            await asyncio.sleep(0.5)

            db.refresh(scan)
            if scan.status == "cancelled":
                with open(cancel_path, "w", encoding="utf-8") as f:
                    f.write("cancel")
                logger.info(f"Cancellation signal sent to scan engine for scan {str(scan.id)[:8]}")
                break

            if os.path.exists(events_path):
                try:
                    with open(events_path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                    for line in lines[processed_lines:]:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            ev_data = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        cls._log_event(db, scan.id, ev_data.get("event_type", "worker"),
                                       ev_data.get("severity", "info"), ev_data.get("message", ""))
                        msg = ev_data.get("message", "")
                        if ev_data.get("event_type") == "check_start" and "probe:" in msg:
                            cap = msg.split("probe:")[1].strip().split()[0]
                            if cap and cap not in started_checks:
                                run = CheckRun(scan_id=scan.id, capability_id=cap, status="running", started_at=utc_now())
                                db.add(run)
                                db.commit()
                                started_checks[cap] = run
                    processed_lines = len(lines)
                except Exception as e:
                    logger.debug(f"Error reading events.jsonl: {e}")

            if os.path.exists(status_path):
                try:
                    with open(status_path, "r", encoding="utf-8") as f:
                        st = json.load(f)
                    if st.get("status") in ("completed", "cancelled", "failed"):
                        logger.info(f"Scan engine finished with status: {st.get('status')}")
                        break
                except Exception:
                    pass

            # Native runs: detect a worker that died without writing status.json
            if proc.poll() is not None:
                exited_at = exited_at or time.time()
                if time.time() - exited_at > 3:
                    cls._log_event(db, scan.id, "error", "critical",
                                   f"Scan engine exited unexpectedly (code {proc.returncode}) before completing.")
                    break

        return await cls._process_scan_results(db, scan, job_dir, evidence_path, started_checks)

    @classmethod
    async def _process_scan_results(
        cls,
        db: Session,
        scan: Scan,
        job_dir: str,
        evidence_path: str,
        started_checks: Dict[str, CheckRun],
    ) -> bool:
        """Processes scan results from evidence.json."""
        if not os.path.exists(evidence_path):
            return False
        try:
            with open(evidence_path, "r", encoding="utf-8") as f:
                evidence_list = json.load(f)
        except Exception as e:
            logger.error(f"Error reading scan engine evidence: {e}")
            return False

        for item in evidence_list:
            cap_id = item.get("capability_id")
            status = _CHECK_STATUS.get(item.get("status", "ok"), "success")
            run = started_checks.get(cap_id)
            if cap_id != "engine.manifest":
                if not run:
                    run = CheckRun(scan_id=scan.id, capability_id=cap_id, started_at=utc_now())
                    db.add(run)
                    started_checks[cap_id] = run
                run.status = status
                run.finished_at = utc_now()
                run.exit_code = 0 if status == "success" else (None if status == "skipped" else 1)
                run.output_summary = item.get("summary", "")
                db.commit()
            db.add(Evidence(
                scan_id=scan.id,
                check_run_id=run.id if run else None,
                evidence_type=cap_id,
                normalized_data=item.get("normalized_data", {}),
                source=item.get("source", "reconx.engine"),
                confidence=float(item.get("confidence", 1.0) or 1.0),
                content_hash=item.get("content_hash") or compute_hash(item.get("normalized_data")),
                observed_at=utc_now(),
            ))
        for run in started_checks.values():
            if run.status == "running":
                run.status = "failed"
                run.finished_at = utc_now()
        db.commit()
        logger.info(f"Ingested {len(evidence_list)} evidence records from scan engine.")
        return True

    @staticmethod
    def _print_scan_banner(scan: Scan, canonical_host: str, resolved_ip: str, time_budget: int) -> None:
        red = "\033[38;2;244;63;94m"
        cyan = "\033[36m"
        green = "\033[32m"
        magenta = "\033[35m"
        dim = "\033[2m"
        bold = "\033[1m"
        reset = "\033[0m"
        uname = platform.uname()
        kernel_arch = f"{uname.system} {uname.machine} ({uname.release})"
        groq_count = len(settings.groq_keys_list)
        gemini_count = len(settings.gemini_keys_list)
        banner = f"""
{red}{bold}██████╗ ███████╗ ██████╗ ██████╗ ███╗   ██╗██╗  ██╗
██╔══██╗██╔════╝██╔════╝██╔═══██╗████╗  ██║╚██╗██╔╝
██████╔╝█████╗  ██║     ██║   ██║██╔██╗ ██║ ╚███╔╝
██╔══██╗██╔══╝  ██║     ██║   ██║██║╚██╗██║ ██╔██╗
██║  ██║███████╗╚██████╗╚██████╔╝██║ ╚████║██╔╝ ██╗
╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝╚═╝  ╚═╝{reset}
{dim}- AUTONOMOUS VULNERABILITY ASSESSMENT ENGINE v4.0 (CVE / NVD / OSV / Nuclei / ExploitDB) -{reset}

[+] KALI WORKER PID  : {green}{os.getpid()}{reset}
[+] KERNEL / ARCH    : {kernel_arch}
[+] TARGET URL       : {cyan}{scan.target_url}{reset}
[+] CANONICAL HOST   : {canonical_host} [{resolved_ip}]
[+] PRESET PROFILE   : {magenta}{scan.preset.upper()}{reset} ({time_budget}s Time Budget)
[+] PRIMARY AI POOL  : {cyan}{settings.GROQ_MODEL}{reset} ({groq_count} active key{'s' if groq_count != 1 else ''})
[+] FAILOVER AI POOL : {cyan}{settings.GEMINI_MODEL}{reset} ({gemini_count} active key{'s' if gemini_count != 1 else ''})
[+] SECURITY POLICY  : {green}ACTIVE (Least-Privilege, Non-Destructive Vulnerability Audit){reset}
================================================================================
"""
        print(banner, flush=True)

    @staticmethod
    def _log_event(db: Session, scan_id, event_type: str, severity: str, message: str):
        from app.services.scan_executor import append_scan_event

        append_scan_event(db, scan_id, event_type, severity, message)
