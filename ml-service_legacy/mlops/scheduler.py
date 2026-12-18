import logging
from apscheduler.schedulers.background import BackgroundScheduler
from ml_service.mlops.pipeline import MLOpsPipeline
from ml_service.core.config import settings

logger = logging.getLogger(__name__)

def start_scheduler():
    if not settings.ENABLE_RETRAINING:
        logger.info("MLOps Retraining Scheduler is disabled via config.")
        return

    scheduler = BackgroundScheduler()
    pipeline = MLOpsPipeline()

    # Schedule to run every Sunday at 2 AM
    scheduler.add_job(
        pipeline.run_pipeline,
        'cron',
        day_of_week='sun',
        hour=2,
        minute=0,
        id='weekly_mlops_retraining'
    )

    scheduler.start()
    logger.info("MLOps Retraining Scheduler started (runs every Sunday at 02:00).")
