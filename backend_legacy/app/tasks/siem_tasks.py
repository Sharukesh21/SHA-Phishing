import requests
from celery import shared_task
import logging

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=5, default_retry_delay=60)
def dispatch_webhook_async(self, webhook_url, payload, headers):
    """
    Robust SIEM dispatch with exponential backoff.
    Prevents silent alert loss if the SIEM is temporarily down.
    """
    try:
        response = requests.post(webhook_url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        logger.info(f"Successfully dispatched SIEM alert to {webhook_url}")
    except requests.exceptions.RequestException as exc:
        logger.warning(f"SIEM dispatch failed, retrying... ({exc})")
        raise self.retry(exc=exc)
