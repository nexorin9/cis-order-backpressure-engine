"""APScheduler-based scheduler with baseline task for timeout queue processing."""

import logging
from datetime import datetime, timedelta
from typing import Any, Callable

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.events import (
    EVENT_JOB_EXECUTED,
    EVENT_JOB_ERROR,
    EVENT_JOB_MISSED,
)

logger = logging.getLogger(__name__)


class Scheduler:
    """APScheduler wrapper for timeout event scheduling."""

    def __init__(self):
        self._scheduler = BackgroundScheduler(
            timezone="Asia/Shanghai",
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300,  # 5 minutes grace for misfires
            }
        )
        self._jobs: dict[str, dict[str, Any]] = {}
        self._tick_interval_seconds = 60  # Default: check every minute

    def start(self) -> None:
        """Start the scheduler."""
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("Scheduler started")

    def stop(self) -> None:
        """Stop the scheduler."""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")

    def add_timeout_check_job(
        self,
        func: Callable,
        tick_interval: int = 60,
        trigger: str = "interval",
        **kwargs: Any,
    ) -> str:
        """Add a timeout check job.

        Args:
            func: The function to call on each tick
            tick_interval: Interval in seconds (default 60)
            trigger: Trigger type ("interval", "cron", etc.)
            **kwargs: Additional arguments for the trigger

        Returns:
            Job ID
        """
        job_id = f"timeout_check_{len(self._jobs)}"

        if trigger == "interval":
            job = self._scheduler.add_job(
                func,
                trigger="interval",
                seconds=tick_interval,
                id=job_id,
                name="Timeout Queue Checker",
                replace_existing=True,
            )
        elif trigger == "cron":
            job = self._scheduler.add_job(
                func,
                trigger="cron",
                id=job_id,
                name="Timeout Queue Checker (Cron)",
                **kwargs,
            )
        else:
            raise ValueError(f"Unsupported trigger type: {trigger}")

        self._jobs[job_id] = {
            "func": func,
            "tick_interval": tick_interval,
            "trigger": trigger,
            "job": job,
        }
        logger.info(f"Added timeout check job: {job_id} (interval={tick_interval}s)")
        return job_id

    def add_one_shot_job(
        self,
        func: Callable,
        run_date: datetime,
        job_id: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Add a one-shot job to run at a specific time.

        Args:
            func: The function to call
            run_date: When to run the job
            job_id: Optional job ID
            **kwargs: Additional arguments

        Returns:
            Job ID
        """
        if job_id is None:
            job_id = f"oneshot_{len(self._jobs)}"

        job = self._scheduler.add_job(
            func,
            trigger="date",
            run_date=run_date,
            id=job_id,
            name=f"One-shot: {func.__name__}",
            replace_existing=True,
        )
        self._jobs[job_id] = {"func": func, "job": job}
        logger.info(f"Added one-shot job: {job_id} (run_date={run_date})")
        return job_id

    def remove_job(self, job_id: str) -> bool:
        """Remove a job by ID.

        Returns:
            True if removed, False if not found
        """
        try:
            self._scheduler.remove_job(job_id)
            self._jobs.pop(job_id, None)
            logger.info(f"Removed job: {job_id}")
            return True
        except Exception:
            return False

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        """Get job info by ID."""
        return self._jobs.get(job_id)

    def get_all_jobs(self) -> list[dict[str, Any]]:
        """Get all registered jobs."""
        return list(self._jobs.values())

    def is_running(self) -> bool:
        """Check if scheduler is running."""
        return self._scheduler.running

    def print_jobs(self) -> None:
        """Print all jobs (for debugging)."""
        for job_id, job_info in self._jobs.items():
            job = job_info.get("job")
            if job:
                logger.info(
                    f"Job {job_id}: {job.name}, "
                    f"next_run={getattr(job, 'next_run_time', 'N/A')}"
                )


class BaselineTask:
    """Baseline task that runs every minute to process timeout queue."""

    def __init__(self, timeout_queue, engine_core, tick_interval: int = 60):
        """Initialize baseline task.

        Args:
            timeout_queue: The TimeoutPriorityQueue instance
            engine_core: The engine core (trigger + strategy executor)
            tick_interval: Interval in seconds (default 60)
        """
        self.queue = timeout_queue
        self.engine = engine_core
        self.tick_interval = tick_interval
        self._last_trigger_count = 0
        self._consecutive_misses = 0

    def run(self) -> dict[str, Any]:
        """Run one tick of the baseline task.

        Returns:
            Dict with processing stats
        """
        stats = {
            "tick_time": datetime.now().isoformat(),
            "queue_size": self.queue.size(),
            "processed": 0,
            "triggered": 0,
            "missed": 0,
            "errors": 0,
        }

        try:
            # Process all events in the queue
            while not self.queue.is_empty():
                event = self.queue.pop()
                if event:
                    try:
                        # Trigger the timeout event
                        self.engine.trigger(event)
                        stats["triggered"] += 1
                    except Exception as e:
                        logger.error(f"Error triggering event {event.order_id}: {e}")
                        stats["errors"] += 1
                    stats["processed"] += 1

        except Exception as e:
            logger.error(f"Baseline task error: {e}")
            stats["errors"] += 1

        return stats

    def get_last_stats(self) -> dict[str, Any]:
        """Get the last processing stats."""
        return {
            "last_run": getattr(self, "_last_run", "never"),
            "consecutive_misses": self._consecutive_misses,
        }