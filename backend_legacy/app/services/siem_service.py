
def format_payload(provider, event_type, payload):
    import time
    if provider.lower() == 'splunk':
        return {
            "time": time.time(),
            "source": "aegis-phishing-scanner",
            "sourcetype": "_json",
            "event": {
                "action": event_type,
                "status": "success",
                "details": payload
            }
        }
    elif provider.lower() == 'datadog':
        # Ensure we don't accidentally exceed limits, but give Datadog format
        status_type = "error" if "phishing" in str(payload.get('status', '')).lower() else "info"
        return {
            "title": f"Aegis Scan: {event_type}",
            "text": str(payload),
            "priority": "normal",
            "alert_type": status_type,
            "source_type_name": "aegis"
        }
    # Generic format
    return {
        "event_type": event_type,
        "timestamp": time.time(),
        "data": payload
    }

"""
SIEM Webhook Service for Phase 10B
"""
from app.models.enterprise import SiemWebhook
from app import db
from celery import shared_task
import requests
import logging
from datetime import datetime, UTC

logger = logging.getLogger(__name__)

@shared_task
def send_webhook_event(webhook_id: int, event_type: str, payload: dict):
    """Background task to POST event data to a SIEM webhook."""
    webhook = db.session.get(SiemWebhook, webhook_id)
    if not webhook or not webhook.is_active:
        return
        
    if event_type not in webhook.event_types and '*' not in webhook.event_types:
        return
        
    headers = {'Content-Type': 'application/json'}
    if webhook.secret_header and webhook.secret_value:
        headers[webhook.secret_header] = webhook.secret_value
        
    try:
        response = requests.post(webhook.url, json={'event': event_type, 'data': payload}, headers=headers, timeout=10)
        if response.ok:
            webhook.total_events_sent += 1
            webhook.last_fired_at = datetime.now(UTC)
            db.session.commit()
        else:
            logger.warning(f"Webhook {webhook_id} failed with status {response.status_code}")
    except Exception as e:
        logger.error(f"Webhook {webhook_id} delivery failed: {e}")

class SiemService:
    @staticmethod
    def create_webhook(org_id: int, name: str, provider: str, url: str, event_types: list, secret_header: str = None, secret_value: str = None) -> SiemWebhook:
        webhook = SiemWebhook(
            organization_id=org_id,
            name=name,
            provider=provider,
            url=url,
            event_types=event_types,
            secret_header=secret_header,
            secret_value=secret_value
        )
        db.session.add(webhook)
        db.session.commit()
        return webhook
        
    @staticmethod
    def get_webhooks(org_id: int):
        if org_id is None:
            return SiemWebhook.query.all()
        return SiemWebhook.query.filter_by(organization_id=org_id).all()
        
    @staticmethod
    def dispatch_event(org_id: int, event_type: str, payload: dict):
        """Finds all active webhooks for an org and dispatches the event asynchronously."""
        if not org_id:
            return
        
        webhooks = SiemWebhook.query.filter_by(organization_id=org_id, is_active=True).all()
        for webhook in webhooks:
            try:
                send_webhook_event.delay(webhook.id, event_type, payload)
            except Exception as e:
                logger.warning(f"Failed to queue webhook {webhook.id} for event {event_type}: {e}")
