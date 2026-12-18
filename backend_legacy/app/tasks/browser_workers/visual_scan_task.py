"""
visual_scan_task.py — SHA v2.0 Decoupled Browser Worker

Runs the Playwright visual scan in a DEDICATED Celery queue ('sha.visual')
completely separated from the Flask API worker pool. This prevents browser
instances from consuming all Flask worker memory and causing OOM crashes
under concurrent scan load.

Architecture:
  Flask API  →  Celery queue 'sha.visual'  →  This worker (separate process)
                                                ↓
                                          Playwright (max 3 concurrent)
                                                ↓
                                          pHash comparison
                                                ↓
                                          Result dict returned to API

Start this worker separately:
  celery -A app.celery_app worker -Q sha.visual --concurrency 2 --loglevel info

Production: Use higher-memory nodes for browser workers (t3.xlarge on AWS).
"""
import logging
import threading

logger = logging.getLogger(__name__)

# ── Browser concurrency limit ──────────────────────────────────────────────────
# Max 3 concurrent Playwright instances per process to prevent OOM.
_BROWSER_SEMAPHORE = threading.Semaphore(3)


def _run_visual_scan(url: str) -> dict:
    """
    Core visual scan logic — runs inside the semaphore guard.
    Reuses the existing VisualScanService but with the semaphore pool applied.
    """
    from app.services.visual_scan_service import VisualScanService
    return VisualScanService.analyze(url)


def register_visual_scan_task(celery_app):
    """
    Register the visual scan Celery task.
    Call this from the app factory so the task is registered under celery_app.
    """
    @celery_app.task(
        name='tasks.visual_scan',
        bind=True,
        max_retries=1,
        time_limit=30,          # Hard kill after 30s (browser hung)
        soft_time_limit=25,     # Raise SoftTimeLimitExceeded at 25s
        rate_limit='10/m',      # Max 10 browser tasks per minute per worker
        queue='sha.visual',
    )
    def visual_scan_task(self, url: str) -> dict:
        """
        Celery task: capture screenshot and compare to brand fingerprints.
        Runs in the 'sha.visual' queue with browser pool concurrency limit.
        """
        logger.info(f"Visual scan task started: {url[:80]}")

        # Acquire browser slot (blocks if 3 browsers already running)
        acquired = _BROWSER_SEMAPHORE.acquire(timeout=20)
        if not acquired:
            logger.warning("Browser semaphore timeout — all slots busy")
            return {
                "status":       "skipped",
                "brand_match":  None,
                "similarity_score": 0.0,
                "is_trusted_domain": True,
                "screenshot_b64": None,
                "message":      "Browser pool exhausted — skipped",
            }

        try:
            result = _run_visual_scan(url)
            logger.info(f"Visual scan complete: status={result.get('status')}")
            return result
        except Exception as exc:
            logger.error(f"Visual scan task error: {exc}")
            try:
                raise self.retry(exc=exc, countdown=5)
            except Exception:
                return {
                    "status":       "error",
                    "brand_match":  None,
                    "similarity_score": 0.0,
                    "is_trusted_domain": True,
                    "screenshot_b64": None,
                    "message":      f"Visual scan error: {exc}",
                }
        finally:
            _BROWSER_SEMAPHORE.release()

    return visual_scan_task
