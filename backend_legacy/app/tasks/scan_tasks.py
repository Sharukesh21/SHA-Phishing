"""
scan_tasks.py — Celery background tasks for URL and Email scanning.

Architecture flow (with Celery):
  HTTP Request → POST /api/scan/url
               → Returns { job_id } immediately (non-blocking)
               → Celery worker picks up the task
               → Runs: ScannerService.scan_url (which calls ML service)
  HTTP Poll    → GET /api/scan/result/<job_id>
"""
import logging
import time

from app import celery_app
from app.services.scanner_service import ScannerService

logger = logging.getLogger(__name__)


def _record_worker_metric(task_name: str, status: str):
    """Safely record worker metrics — never propagates failure."""
    try:
        from app.utils.metrics import SHA_WORKER_TASKS
        SHA_WORKER_TASKS.labels(task_name=task_name, status=status).inc()
    except Exception:
        pass  # Observability must never break detection


@celery_app.task(bind=True, name='tasks.scan_url', max_retries=2)
def scan_url_task(self, url: str, user_id=None):
    """
    Background task: run the full URL scan pipeline and save to DB.
    Delegates to ScannerService which handles the microservice call.
    """
    task_start = time.time()
    logger.info(
        "URL scan task started",
        extra={"event": "task_start", "task_id": self.request.id, "user_id": user_id, "url_len": len(url)}
    )

    try:
        # Delegate to ScannerService (which calls ML Service via HTTP)
        result_dict, status_code = ScannerService.scan_url(url, user_id)
        
        if status_code not in (200, 201):
            raise Exception(f"Scan failed with status {status_code}: {result_dict.get('error')}")

        total_latency = round(time.time() - task_start, 3)
        logger.info(
            "URL scan task complete",
            extra={
                "event":      "task_complete",
                "task_id":    self.request.id,
                "scan_id":    result_dict.get('scan_id'),
                "user_id":    user_id,
                "status":     result_dict.get('result', {}).get('status'),
                "risk_score": result_dict.get('result', {}).get('risk_score'),
                "total_latency_s": total_latency,
            }
        )
        _record_worker_metric('scan_url', 'success')
        return result_dict

    except Exception as exc:
        logger.error(
            "URL scan task failed",
            extra={"event": "task_error", "task_id": self.request.id, "error": str(exc)},
            exc_info=True
        )
        _record_worker_metric('scan_url', 'failure')
        raise self.retry(exc=exc, countdown=5)


@celery_app.task(bind=True, name='tasks.scan_email', max_retries=2)
def scan_email_task(self, content: str, user_id=None):
    """Background task: run the email scan pipeline."""
    task_start = time.time()
    logger.info(
        "Email scan task started",
        extra={"event": "task_start", "task_id": self.request.id, "user_id": user_id}
    )

    try:
        # Delegate to ScannerService
        result_dict, status_code = ScannerService.scan_email(content, user_id)
        
        if status_code not in (200, 201):
            raise Exception(f"Scan failed with status {status_code}: {result_dict.get('error')}")

        total_latency = round(time.time() - task_start, 3)
        logger.info(
            "Email scan task complete",
            extra={
                "event":      "task_complete",
                "task_id":    self.request.id,
                "scan_id":    result_dict.get('scan_id'),
                "user_id":    user_id,
                "status":     result_dict.get('result', {}).get('status'),
                "risk_score": result_dict.get('result', {}).get('risk_score'),
                "total_latency_s": total_latency,
            }
        )
        _record_worker_metric('scan_email', 'success')
        return result_dict

    except Exception as exc:
        logger.error(
            "Email scan task failed",
            extra={"event": "task_error", "task_id": self.request.id, "error": str(exc)},
            exc_info=True
        )
        _record_worker_metric('scan_email', 'failure')
        raise self.retry(exc=exc, countdown=5)
