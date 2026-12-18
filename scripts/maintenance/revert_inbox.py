import os
import re

file_path = 'backend_legacy/app/services/inbox_service.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Revert get_oauth_url
    content = re.sub(
        r'        # MOCK MODE.*?return f"\{base_url\}/api/v1/enterprise/inbox/oauth/callback\?code=mock_auth_code_123&state=\{org_id\}:\{provider\}"',
        '', 
        content, 
        flags=re.DOTALL
    )

    # Revert handle_oauth_callback
    old_callback = '''    @staticmethod
    def handle_oauth_callback(provider: str, code: str, org_id: int) -> InboxIntegration:
        if code == 'mock_auth_code_123':
            # Create a mock integration successfully
            integration = InboxIntegration.query.filter_by(organization_id=org_id, provider=provider).first()
            if not integration:
                integration = InboxIntegration(
                    organization_id=org_id,
                    provider=provider,
                    tenant_id="mock-tenant-id-112233",
                    email=f"admin@{provider}-demo.com",
                    access_token="mock_access_token",
                    refresh_token="mock_refresh_token",
                    token_expires_at=datetime.now(UTC) + timedelta(days=365)
                )
                db.session.add(integration)
            else:
                integration.access_token = "mock_access_token"
                integration.token_expires_at = datetime.now(UTC) + timedelta(days=365)
            
            db.session.commit()
            return integration'''
            
    new_callback = '''    @staticmethod
    def handle_oauth_callback(provider: str, code: str, org_id: int) -> InboxIntegration:
        # Strict Professional Mode: Requires real OAuth token exchange with Google/Microsoft APIs
        raise NotImplementedError("Real OAuth token exchange requires a registered Developer App and Client Secret validation. Mock mode has been disabled.")'''

    if 'mock_auth_code_123' in content:
        content = content.replace(old_callback, new_callback)

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Inbox Integration mock mode removed.")
