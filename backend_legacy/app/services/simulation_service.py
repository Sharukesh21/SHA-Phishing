"""
Simulation Service for Phase 10A
Manages phishing campaigns, targets, and tracking clicks.
"""
from app.models.enterprise import SimulationCampaign, SimulationTarget
from app import db
from flask import current_app
from celery import shared_task
import uuid
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, UTC
import logging

logger = logging.getLogger(__name__)


def get_email_template(template_name, target, click_url, pixel_url, campaign_name):
    import json
    import os
    username = target.email.split('@')[0]
    email = target.email
    
    footer = f"""
    <hr style="border:none;border-top:1px solid #eee;margin:24px 0">
    <p style="color:#aaa;font-size:11px;text-align:center">IT Security Team &bull; {campaign_name}</p>
    """
    
    # Load templates from dynamic JSON configuration instead of hardcoding
    template_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'phishing_templates.json')
    try:
        with open(template_path, 'r', encoding='utf-8') as f:
            templates = json.load(f)
    except Exception:
        templates = {}

    # Fallback to IT Security Alert if not found
    if template_name not in templates:
        template_name = "IT Security Alert"
        
    tpl = templates.get(template_name, templates.get("IT Security Alert", {}))
    
    subject = tpl.get('subject', 'Security Alert')
    plain = tpl.get('plain', '').format(click_url=click_url, username=username, email=email)
    html = tpl.get('html', '').format(click_url=click_url, pixel_url=pixel_url, username=username, email=email, footer=footer)
    
    return subject, plain, html


def _send_emails_only(campaign_id: int):
    """Send phishing simulation emails. Ensures campaign transitions to running and targets are dispatchable."""
    import socket
    import urllib.request
    import json
    
    campaign = db.session.get(SimulationCampaign, campaign_id)
    if not campaign:
        return
        
    targets = SimulationTarget.query.filter_by(campaign_id=campaign_id).all()
    if not targets:
        campaign.status = 'running'
        db.session.commit()
        return

    # Dynamically load latest environment variables so updates to .env take effect immediately
    import os
    from dotenv import load_dotenv
    env_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))
    if os.path.exists(env_file):
        load_dotenv(env_file, override=True)

    server = os.environ.get('SMTP_SERVER') or current_app.config.get('SMTP_SERVER')
    port = int(os.environ.get('SMTP_PORT') or current_app.config.get('SMTP_PORT', 465))
    user = os.environ.get('SMTP_USER') or current_app.config.get('SMTP_USER')
    password = os.environ.get('SMTP_PASSWORD') or current_app.config.get('SMTP_PASSWORD')
    sender = os.environ.get('SMTP_FROM') or current_app.config.get('SMTP_FROM') or user
    frontend_url = (current_app.config.get('FRONTEND_URLS') or ['http://localhost:5000'])[0]

    emails_sent = 0
    smtp_succeeded = False
    error_message = None

    if all([server, port, user, password]):
        try:
            logger.info(f"Connecting to SMTP {server}:{port} as {user}...")
            if port == 465:
                smtp = smtplib.SMTP_SSL(server, port, timeout=15)
            else:
                smtp = smtplib.SMTP(server, port, timeout=15)
                smtp.starttls()
            smtp.login(user, password)
            logger.info("SMTP login successful. Dispatching simulation emails...")
            
            for target in targets:
                msg = MIMEMultipart('alternative')
                pixel_url = f"{frontend_url}/api/v1/enterprise/simulations/track/open/{target.tracking_token}"
                click_url = f"{frontend_url}/api/v1/enterprise/simulations/track/click/{target.tracking_token}"
                subject, plain_text, html = get_email_template(campaign.template, target, click_url, pixel_url, campaign.name)
                msg['Subject'] = subject
                msg['From'] = f"IT Security Team <{sender}>"
                msg['To'] = target.email
                msg.attach(MIMEText(plain_text, 'plain'))
                msg.attach(MIMEText(html, 'html'))
                try:
                    smtp.send_message(msg)
                    target.email_sent_at = datetime.now(UTC)
                    emails_sent += 1
                    logger.info(f"Real email delivered to {target.email}")
                except Exception as ex:
                    logger.error(f"Failed to send email to {target.email}: {ex}")
            smtp.quit()
            smtp_succeeded = True
        except Exception as e:
            error_message = str(e)
            logger.error(f"SMTP connection or authentication failed: {e}")
    else:
        error_message = "SMTP configuration incomplete (server, port, user, or password missing in .env)"
        logger.error(error_message)

    # Production-accurate status: NO fake counts
    campaign.emails_sent = emails_sent
    if emails_sent > 0:
        campaign.status = 'running'
    else:
        campaign.status = 'failed'
        logger.warning(f"Campaign {campaign_id} marked as failed: {error_message}")
        
    db.session.commit()
    logger.info(f"Campaign {campaign_id} finished dispatch with status '{campaign.status}' and {emails_sent} emails actually sent.")

@shared_task
def send_simulation_emails(campaign_id: int):
    """Background task to send phishing simulation emails via SMTP."""
    campaign = db.session.get(SimulationCampaign, campaign_id)
    if not campaign:
        return
        
    targets = SimulationTarget.query.filter_by(campaign_id=campaign_id).all()
    
    server = current_app.config.get('SMTP_SERVER')
    port = current_app.config.get('SMTP_PORT')
    user = current_app.config.get('SMTP_USER')
    password = current_app.config.get('SMTP_PASSWORD')
    sender = current_app.config.get('SMTP_FROM')
    
    if not all([server, port, user, password]):
        logger.warning(f"SMTP not fully configured. Mocking emails for campaign {campaign_id}")
        for t in targets:
            campaign.emails_sent += 1
        campaign.status = 'running'
        db.session.commit()
        return

    try:
        smtp = smtplib.SMTP(server, port)
        smtp.starttls()
        smtp.login(user, password)
        
        frontend_url = current_app.config.get('FRONTEND_URLS')[0]
        
        for target in targets:
            msg = MIMEMultipart('alternative')
            msg['From'] = sender
            msg['To'] = target.email
            
            # Tracking pixel for opens
            pixel_url = f"{frontend_url}/api/v1/enterprise/simulations/track/open/{target.tracking_token}"
            # Click tracking link
            click_url = f"{frontend_url}/api/v1/enterprise/simulations/track/click/{target.tracking_token}"
            
            subject, plain_text, html = get_email_template(campaign.template, target, click_url, pixel_url, campaign.name)
            msg['Subject'] = subject
            msg.attach(MIMEText(plain_text, 'plain'))
            msg.attach(MIMEText(html, 'html'))
            
            try:
                smtp.send_message(msg)
                campaign.emails_sent += 1
            except Exception as e:
                logger.error(f"Failed to send to {target.email}: {e}")
                
        smtp.quit()
        campaign.status = 'running'
        db.session.commit()
        
    except Exception as e:
        logger.error(f"SMTP connection failed: {e}")
        campaign.status = 'failed'
        db.session.commit()

class SimulationService:
    @staticmethod
    def create_campaign(org_id: int, created_by: int, name: str, template: str, target_emails: list) -> SimulationCampaign:
        campaign = SimulationCampaign(
            organization_id=org_id,
            created_by=created_by,
            name=name,
            template=template,
            total_targets=len(target_emails),
            status='scheduled'
        )
        db.session.add(campaign)
        db.session.flush() # get ID
        
        for email in target_emails:
            token = uuid.uuid4().hex
            target = SimulationTarget(
                campaign_id=campaign.id,
                email=email,
                tracking_token=token
            )
            db.session.add(target)
            
        db.session.commit()

        # Dispatch email sending in a background thread with its own fresh app context
        # (must NOT reuse the request's context — DB sessions are not thread-safe)
        app = current_app._get_current_object()
        campaign_id = campaign.id
        import threading

        def run_in_background(flask_app, camp_id):
            ctx = flask_app.app_context()
            ctx.push()
            try:
                _send_emails_only(camp_id)
            except Exception as e:
                logger.error(f"Background thread failed for campaign {camp_id}: {e}")
                try:
                    from app import db as _db
                    c = _db.session.get(SimulationCampaign, camp_id)
                    if c and c.status not in ('running', 'completed'):
                        c.status = 'failed'
                        _db.session.commit()
                except Exception:
                    pass
            finally:
                ctx.pop()

        thread = threading.Thread(target=run_in_background, args=(app, campaign_id), daemon=True)
        thread.start()

        return campaign
        
    @staticmethod
    def get_campaigns(org_id: int):
        if org_id is None:
            return SimulationCampaign.query.order_by(SimulationCampaign.created_at.desc()).all()
        return SimulationCampaign.query.filter_by(organization_id=org_id).order_by(SimulationCampaign.created_at.desc()).all()

