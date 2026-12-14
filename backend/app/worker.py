"""Standalone horizontally scalable scan worker process (`python -m app.worker`)."""
import asyncio
import logging
import os
import signal
import socket
import uuid
from typing import Set

from app.config import settings
from app.database import SessionLocal
from app.services import job_queue
from app.services.scan_executor import execute_scan_job

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("reconx.worker")


def make_worker_id() -> str:
    return f"{socket.gethostname()}-{os.getpid()}-{uuid.uuid4().hex[:6]}"


async def _heartbeat_loop(job_id: uuid.UUID, worker_id: str, stop_event: asyncio.Event) -> None:
    interval = max(5, settings.WORKER_HEARTBEAT_SECONDS)
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
            break
        except asyncio.TimeoutError:
            db = SessionLocal()
            try:
                job_queue.heartbeat(db, job_id, worker_id)
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Heartbeat failed for job %s: %s", job_id, exc)
            finally:
                db.close()


async def _run_job(
    job_id: uuid.UUID,
    scan_id: uuid.UUID,
    worker_id: str,
    semaphore: asyncio.Semaphore,
) -> None:
    stop_hb = asyncio.Event()
    hb_task = asyncio.create_task(_heartbeat_loop(job_id, worker_id, stop_hb))
    try:
        logger.info("Worker %s starting scan %s (job %s)", worker_id, scan_id, job_id)
        await asyncio.to_thread(lambda: asyncio.run(execute_scan_job(scan_id)))
        db = SessionLocal()
        try:
            job_queue.complete(db, job_id, worker_id)
        finally:
            db.close()
        logger.info("Worker %s completed scan %s", worker_id, scan_id)
    except Exception as exc:
        logger.exception("Worker %s failed scan %s: %s", worker_id, scan_id, exc)
        db = SessionLocal()
        try:
            job_queue.fail(db, job_id, worker_id, str(exc))
        finally:
            db.close()
    finally:
        stop_hb.set()
        await hb_task
        semaphore.release()


async def run_worker() -> None:
    worker_id = make_worker_id()
    concurrency = max(1, settings.WORKER_MAX_CONCURRENCY)
    semaphore = asyncio.Semaphore(concurrency)
    active_tasks: Set[asyncio.Task] = set()
    shutdown_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, shutdown_event.set)
        except NotImplementedError:  # Windows event loop
            signal.signal(sig, lambda *_: shutdown_event.set())

    logger.info(
        "ReconX worker %s started (concurrency=%d, lease=%ds)",
        worker_id,
        concurrency,
        settings.WORKER_LEASE_SECONDS,
    )

    last_reap = 0.0
    poll_interval = max(0.2, settings.WORKER_POLL_INTERVAL_SECONDS)

    while not shutdown_event.is_set():
        now = loop.time()
        if now - last_reap >= max(10, settings.WORKER_HEARTBEAT_SECONDS):
            last_reap = now
            db = SessionLocal()
            try:
                reclaimed = job_queue.reclaim_stale(db, settings.WORKER_LEASE_SECONDS)
                if reclaimed:
                    logger.warning("Reclaimed %d stale scan job(s)", reclaimed)
            except Exception as exc:
                logger.warning("Stale job reaper error: %s", exc)
            finally:
                db.close()

        await semaphore.acquire()
        if shutdown_event.is_set():
            semaphore.release()
            break

        db = SessionLocal()
        try:
            job = job_queue.claim(db, worker_id, settings.WORKER_LEASE_SECONDS)
        finally:
            db.close()

        if job is None:
            semaphore.release()
            try:
                await asyncio.wait_for(shutdown_event.wait(), timeout=poll_interval)
            except asyncio.TimeoutError:
                continue
            continue

        task = asyncio.create_task(_run_job(job.id, job.scan_id, worker_id, semaphore))
        active_tasks.add(task)
        task.add_done_callback(active_tasks.discard)

    if active_tasks:
        logger.info("Waiting for %d active scan job(s) to finish...", len(active_tasks))
        await asyncio.gather(*active_tasks, return_exceptions=True)

    logger.info("ReconX worker %s stopped cleanly.", worker_id)


if __name__ == "__main__":
    asyncio.run(run_worker())
