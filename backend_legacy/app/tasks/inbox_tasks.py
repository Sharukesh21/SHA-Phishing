"""
Inbox Integration Celery Tasks
Periodically polls connected Microsoft 365 and Google Workspace inboxes
for threats and malicious links.
"""
from app import celery_app, db
from app.models.enterprise import InboxIntegration
from app.services.inbox_service import InboxService
import logging

logger = logging.getLogger(__name__)

@celery_app.task(name='tasks.poll_all_inboxes')
def poll_all_inboxes():
    """
    Periodic task to poll all active inbox integrations.
    Should be scheduled to run every 5 minutes.
    """
    logger.info("Starting periodic inbox polling for all active integrations...")
    integrations = InboxIntegration.query.filter_by(is_active=True).all()
    
    if not integrations:
        logger.info("No active inbox integrations found.")
        return
        
    for integration in integrations:
        try:
            logger.info(f"Polling inbox for {integration.email} ({integration.provider})")
            updated = InboxService.sync_inbox(integration.id)
            if updated:
                logger.info(f"Successfully polled {integration.email}: scanned {updated.scanned_count}, quarantined {updated.quarantined_count}.")
        except Exception as e:
            logger.error(f"Failed to poll inbox for {integration.email}: {str(e)}")
            
    logger.info("Finished polling all active inboxes.")
