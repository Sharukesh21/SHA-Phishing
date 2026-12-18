"""
ml_tasks.py — Celery tasks for automated ML model retraining.

Architecture:
  - Celery Beat schedule triggers retrain_model_task daily at 2:00 AM
  - The task fetches all user-flagged false-positives/negatives from DB
  - Sends the new samples to the ML microservice for model update
  - If model accuracy improves, the new weights are persisted
  - Reports success/failure back to the task result backend
"""
import logging
import requests
from datetime import datetime, timedelta, UTC

from app import celery_app, db
from flask import current_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name='tasks.retrain_model', max_retries=1)
def retrain_model_task(self):
    """
    Background task: collect user-reported corrections and retrain the ML model.
    Runs on Celery Beat schedule (see config/settings.py beat_schedule).
    """
    from app import create_app
    app = create_app()

    with app.app_context():
        task_start = datetime.now(UTC)
        logger.info(
            "ML retraining task started",
            extra={"event": "ml_retrain_start", "task_id": self.request.id}
        )

        try:
            # Collect training samples from the last 30 days of reported scans
            samples = _collect_training_samples(days=30)

            if not samples:
                logger.info(
                    "No new training samples found, skipping retraining",
                    extra={"event": "ml_retrain_skip", "reason": "no_samples"}
                )
                return {"status": "skipped", "reason": "no_new_samples"}

            logger.info(
                f"Collected {len(samples)} training samples",
                extra={"event": "ml_retrain_samples", "count": len(samples)}
            )

            # Send samples to ML service for retraining
            ml_url = current_app.config.get('ML_SERVICE_URL', 'http://localhost:8000')
            response = requests.post(
                f"{ml_url}/retrain",
                json={"samples": samples},
                timeout=300  # Allow up to 5 minutes for retraining
            )

            if response.status_code != 200:
                raise Exception(f"ML service returned status {response.status_code}: {response.text}")

            result = response.json()
            duration_s = (datetime.now(UTC) - task_start).total_seconds()

            logger.info(
                "ML retraining completed",
                extra={
                    "event": "ml_retrain_complete",
                    "task_id": self.request.id,
                    "new_accuracy": result.get("new_accuracy"),
                    "old_accuracy": result.get("old_accuracy"),
                    "model_updated": result.get("model_updated"),
                    "duration_s": round(duration_s, 2),
                }
            )
            return {
                "status": "success",
                "samples_used": len(samples),
                "old_accuracy": result.get("old_accuracy"),
                "new_accuracy": result.get("new_accuracy"),
                "model_updated": result.get("model_updated"),
                "duration_s": round(duration_s, 2),
            }

        except requests.exceptions.ConnectionError:
            logger.warning(
                "ML service unavailable for retraining — will retry later",
                extra={"event": "ml_retrain_unavailable", "task_id": self.request.id}
            )
            return {"status": "skipped", "reason": "ml_service_unavailable"}

        except Exception as exc:
            logger.error(
                "ML retraining task failed",
                extra={"event": "ml_retrain_error", "task_id": self.request.id, "error": str(exc)},
                exc_info=True
            )
            raise self.retry(exc=exc, countdown=3600)  # Retry in 1 hour


def _collect_training_samples(days: int = 30) -> list:
    """
    Query the database for user-reported scan corrections from the last N days.
    Returns a list of { url, label } dicts for the ML training pipeline.
    """
    try:
        # Import here to avoid circular imports
        from app.models.scan import Scan  # noqa: F401 — model may not exist yet
        cutoff = datetime.now(UTC) - timedelta(days=days)

        # Query scans that users have flagged as incorrectly classified
        flagged = db.session.execute(
            db.text(
                "SELECT target_url, user_label FROM scans "
                "WHERE user_label IS NOT NULL AND created_at > :cutoff"
            ),
            {"cutoff": cutoff}
        ).fetchall()

        return [{"url": row[0], "label": row[1]} for row in flagged]

    except Exception as e:
        logger.warning(
            f"Could not collect training samples: {e}",
            extra={"event": "ml_retrain_collect_error"}
        )
        return []
