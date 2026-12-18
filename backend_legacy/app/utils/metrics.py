from prometheus_client import Counter, Histogram

# API Metrics (Handled automatically by prometheus-flask-exporter where enabled, but we can track specifics)

# Scan Metrics
SHA_SCANS_TOTAL = Counter(
    'sha_scans_total',
    'Total number of scans processed',
    ['scan_type', 'status', 'ml_source']
)

SHA_SCAN_FAILURES = Counter(
    'sha_scan_failures_total',
    'Total number of scan failures or rejections',
    ['scan_type', 'error_type']
)

SHA_SCAN_DURATION = Histogram(
    'sha_scan_duration_seconds',
    'Time spent processing a scan',
    ['scan_type']
)

# Threat Intel Metrics
SHA_THREAT_INTEL_REQUESTS = Counter(
    'sha_threat_intel_requests_total',
    'Total requests to external threat intel providers',
    ['provider', 'status']
)

SHA_THREAT_INTEL_DURATION = Histogram(
    'sha_threat_intel_duration_seconds',
    'Time spent waiting for external threat intel providers',
    ['provider']
)

# Celery / Worker Metrics
SHA_WORKER_TASKS = Counter(
    'sha_worker_tasks_total',
    'Total worker tasks executed',
    ['task_name', 'status']
)

# Incident Metrics
SHA_INCIDENTS_CREATED = Counter(
    'sha_incidents_created_total',
    'Total incidents created from scans',
    ['severity']
)
