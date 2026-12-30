import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend_legacy')))

from app.services.email_forensics import analyze_raw_email


def test_analyze_raw_email_detects_reply_to_mismatch_and_auth():
    raw = (
        b"From: Support <support@paypal.com>\r\n"
        b"Reply-To: attacker@evil-domain.com\r\n"
        b"Subject: Account Alert\r\n"
        b"Authentication-Results: mx.google.com; spf=fail; dkim=none; dmarc=fail\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"Verify at https://evil-domain.com/login\r\n"
    )
    res = analyze_raw_email(raw)
    assert res['reply_to_mismatch'] is True
    assert res['spf'] == 'unverified'
    assert res['dmarc'] == 'unverified'
    assert 'https://evil-domain.com/login' in res['urls']
