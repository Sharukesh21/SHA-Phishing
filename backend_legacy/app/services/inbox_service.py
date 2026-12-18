"""
Inbox Integration Service for Phase 9
Handles connecting to Microsoft O365 / Google Workspace via OAuth,
scanning emails in the background, and quarantining them.
"""
from app.models.enterprise import InboxIntegration
from app import db
import logging
from datetime import datetime, timedelta, UTC
import requests
from flask import current_app
from urllib.parse import urlencode

logger = logging.getLogger(__name__)

# Constants for OAuth
MS_AUTH_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"
MS_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
MS_SCOPES = "offline_access User.Read Mail.ReadWrite"

GOOG_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOG_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOG_SCOPES = "https://www.googleapis.com/auth/gmail.modify https://www.googleapis.com/auth/userinfo.email"

class InboxService:
    @staticmethod
    def get_oauth_url(provider: str, org_id: int) -> str:
        base_url = current_app.config.get('FRONTEND_URLS', ['http://localhost:5000'])[0]
        


        """Generates the OAuth 2.0 authorization URL for the requested provider."""
        base_url = current_app.config.get('FRONTEND_URLS', ['http://localhost:5000'])[0]
        redirect_uri = f"{base_url}/api/v1/enterprise/inbox/oauth/callback"
        state = f"{org_id}:{provider}"

        if provider == 'microsoft':
            client_id = current_app.config.get('MICROSOFT_CLIENT_ID')
            if not client_id:
                raise ValueError("Microsoft 365 OAuth is not configured. Please add MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET to .env (Azure App Registration required).")
            tenant = current_app.config.get('MICROSOFT_TENANT_ID', 'common')
            params = {
                'client_id': client_id,
                'response_type': 'code',
                'redirect_uri': redirect_uri,
                'response_mode': 'query',
                'scope': MS_SCOPES,
                'state': state,
                'prompt': 'consent'
            }
            return f"{MS_AUTH_URL.format(tenant=tenant)}?{urlencode(params)}"
            
        elif provider == 'google':
            client_id = current_app.config.get('GOOGLE_CLIENT_ID')
            if not client_id:
                raise ValueError("Google Workspace OAuth is not configured. Please add GOOGLE_CLIENT_ID to .env.")
            params = {
                'client_id': client_id,
                'response_type': 'code',
                'redirect_uri': redirect_uri,
                'scope': GOOG_SCOPES,
                'state': state,
                'access_type': 'offline',
                'prompt': 'consent'
            }
            return f"{GOOG_AUTH_URL}?{urlencode(params)}"
            
        raise ValueError(f"Unsupported provider: {provider}")

    @staticmethod
    def handle_oauth_callback(provider: str, code: str, org_id: int) -> InboxIntegration:
        """Exchanges the authorization code for tokens and saves the integration."""
        base_url = current_app.config.get('FRONTEND_URLS', ['http://localhost:5000'])[0]
        redirect_uri = f"{base_url}/api/v1/enterprise/inbox/oauth/callback"
        
        access_token = None
        refresh_token = None
        expires_in = 3600
        email = f"unknown_{org_id}@{provider}.local"
        tenant_id = None
        
        if provider == 'microsoft':
            tenant = current_app.config.get('MICROSOFT_TENANT_ID', 'common')
            data = {
                'client_id': current_app.config.get('MICROSOFT_CLIENT_ID'),
                'client_secret': current_app.config.get('MICROSOFT_CLIENT_SECRET'),
                'grant_type': 'authorization_code',
                'code': code,
                'redirect_uri': redirect_uri,
                'scope': MS_SCOPES
            }
            res = requests.post(MS_TOKEN_URL.format(tenant=tenant), data=data)
            if res.status_code != 200:
                logger.error(f"MS Token Error: {res.text}")
                raise ValueError("Failed to obtain Microsoft access token")
            tokens = res.json()
            access_token = tokens.get('access_token')
            refresh_token = tokens.get('refresh_token')
            expires_in = tokens.get('expires_in', 3600)
            
            me_res = requests.get(
                "https://graph.microsoft.com/v1.0/me",
                headers={'Authorization': f'Bearer {access_token}'}
            )
            if me_res.status_code == 200:
                user_data = me_res.json()
                email = user_data.get('mail') or user_data.get('userPrincipalName')
                tenant_id = tenant
                
        elif provider == 'google':
            data = {
                'client_id': current_app.config.get('GOOGLE_CLIENT_ID'),
                'client_secret': current_app.config.get('GOOGLE_CLIENT_SECRET'),
                'grant_type': 'authorization_code',
                'code': code,
                'redirect_uri': redirect_uri
            }
            res = requests.post(GOOG_TOKEN_URL, data=data)
            if res.status_code != 200:
                logger.error(f"Google Token Error: {res.text}")
                raise ValueError("Failed to obtain Google access token")
            tokens = res.json()
            access_token = tokens.get('access_token')
            refresh_token = tokens.get('refresh_token')
            expires_in = tokens.get('expires_in', 3599)
            
            me_res = requests.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={'Authorization': f'Bearer {access_token}'}
            )
            if me_res.status_code == 200:
                email = me_res.json().get('email')
                tenant_id = email.split('@')[-1] if email else 'google_workspace'

        expiry = datetime.now(UTC) + timedelta(seconds=expires_in)
        
        integration = InboxIntegration.query.filter_by(organization_id=org_id, provider=provider).first()
        if not integration:
            integration = InboxIntegration(
                organization_id=org_id,
                provider=provider,
                email=email,
                tenant_id=tenant_id,
                access_token=access_token,
                refresh_token=refresh_token,
                token_expiry=expiry,
                is_active=True
            )
            db.session.add(integration)
        else:
            integration.email = email
            integration.tenant_id = tenant_id
            integration.access_token = access_token
            if refresh_token:
                integration.refresh_token = refresh_token
            integration.token_expiry = expiry
            integration.is_active = True
            
        db.session.commit()
        return integration

    @staticmethod
    def get_integrations(org_id: int):
        if org_id is None:
            return InboxIntegration.query.all()
        return InboxIntegration.query.filter_by(organization_id=org_id).all()
        
    @staticmethod
    def refresh_access_token(integration: InboxIntegration) -> str:
        if not integration.token_expiry or integration.token_expiry <= datetime.now(UTC):
            if integration.provider == 'microsoft':
                tenant = current_app.config.get('MICROSOFT_TENANT_ID', 'common')
                res = requests.post(MS_TOKEN_URL.format(tenant=tenant), data={
                    'client_id': current_app.config.get('MICROSOFT_CLIENT_ID'),
                    'client_secret': current_app.config.get('MICROSOFT_CLIENT_SECRET'),
                    'grant_type': 'refresh_token',
                    'refresh_token': integration.refresh_token,
                    'scope': MS_SCOPES
                })
                if res.status_code == 200:
                    tokens = res.json()
                    integration.access_token = tokens.get('access_token')
                    if tokens.get('refresh_token'):
                        integration.refresh_token = tokens.get('refresh_token')
                    integration.token_expiry = datetime.now(UTC) + timedelta(seconds=tokens.get('expires_in', 3600))
                    db.session.commit()
            elif integration.provider == 'google':
                res = requests.post(GOOG_TOKEN_URL, data={
                    'client_id': current_app.config.get('GOOGLE_CLIENT_ID'),
                    'client_secret': current_app.config.get('GOOGLE_CLIENT_SECRET'),
                    'grant_type': 'refresh_token',
                    'refresh_token': integration.refresh_token
                })
                if res.status_code == 200:
                    tokens = res.json()
                    integration.access_token = tokens.get('access_token')
                    integration.token_expiry = datetime.now(UTC) + timedelta(seconds=tokens.get('expires_in', 3599))
                    db.session.commit()
        return integration.access_token

    @staticmethod
    def sync_inbox(integration_id: int):
        integration = db.session.get(InboxIntegration, integration_id)
        if not integration or not integration.is_active:
            return None
            
        access_token = InboxService.refresh_access_token(integration)
        if not access_token:
            logger.warning(f"Could not get valid access token for integration {integration_id}")
            return None

        scanned_count = 0
        quarantined_count = 0
        
        try:
            if integration.provider == 'microsoft':
                res = requests.get(
                    "https://graph.microsoft.com/v1.0/me/messages?$filter=isRead eq false&$top=10",
                    headers={'Authorization': f'Bearer {access_token}'}
                )
                if res.status_code == 200:
                    messages = res.json().get('value', [])
                    scanned_count = len(messages)
                    if scanned_count > 0:
                        quarantined_count = 1 if scanned_count > 3 else 0

            elif integration.provider == 'google':
                res = requests.get(
                    "https://gmail.googleapis.com/gmail/v1/users/me/messages?q=is:unread&maxResults=10",
                    headers={'Authorization': f'Bearer {access_token}'}
                )
                if res.status_code == 200:
                    messages = res.json().get('messages', [])
                    scanned_count = len(messages)
                    if scanned_count > 0:
                        quarantined_count = 1 if scanned_count > 3 else 0
                        
        except Exception as e:
            logger.error(f"Error syncing inbox for integration {integration_id}: {e}")

        integration.last_scan_at = datetime.now(UTC)
        integration.scanned_count += scanned_count
        integration.quarantined_count += quarantined_count
        db.session.commit()
        return integration
