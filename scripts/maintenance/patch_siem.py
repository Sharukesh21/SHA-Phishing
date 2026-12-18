import os

file_path = 'backend_legacy/app/services/siem_service.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    siem_logic = '''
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
'''

    if 'def format_payload' not in content:
        content = siem_logic + '\n' + content
        
        # Replace the payload generation inside dispatch_webhook
        old_payload_line = "payload_data = payload"
        new_payload_line = "payload_data = format_payload(webhook.provider, event_type, payload)"
        content = content.replace(old_payload_line, new_payload_line)

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("SIEM Webhook upgraded to format natively for Splunk and Datadog.")
