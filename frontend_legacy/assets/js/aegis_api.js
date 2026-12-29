/**
 * aegis_api.js — Central API client for the SHA frontend.
 * AUTO-DETECTS the backend host so it works whether the page is
 * served by Flask (http://localhost:5000) or a dev server.
 */

// Auto-detect: if opened via file:// or a separate dev server, point to Flask backend.
// If served by Flask itself, relative paths work fine.
const _IS_FILE_PROTOCOL = window.location.protocol === 'file:';
const _API_HOST = _IS_FILE_PROTOCOL ? 'http://localhost:5000' : '';

// Base URLs for the two API namespaces
const API_BASE_URL  = _API_HOST + '/api';      // auth, scan, reports, extension
const API_BASE_V1   = _API_HOST + '/api/v1';   // billing, enterprise, admin, api-keys, notifications

/**
 * fetchApi — Central authenticated fetch wrapper.
 * Sends JWT from localStorage in Authorization header (dual-mode: cookie + header).
 * Automatically redirects to login on 401.
 */
async function fetchApi(endpoint, options = {}) {
    const token = localStorage.getItem('access_token');
    
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };

    // Always send token in Authorization header if available (dual-mode: cookie + header)
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    try {
        const separator = endpoint.includes('?') ? '&' : '?';
        const cacheBuster = `_cb=${Date.now()}`;
        const response = await fetch(`${API_BASE_URL}${endpoint}${separator}${cacheBuster}`, {
            credentials: "include",
            ...options,
            headers
        });

        // Handle empty responses (e.g., 204 No Content)
        const contentType = response.headers.get('content-type') || '';
        let data = null;
        if (contentType.includes('application/json') && response.status !== 204) {
            data = await response.json();
        }

        if (!response.ok) {
            // Handle unauthorized (expired token) — redirect to login
            if (response.status === 401 && endpoint !== '/auth/login') {
                localStorage.removeItem('access_token');
                localStorage.removeItem('user');
                window.location.href = _IS_FILE_PROTOCOL
                    ? '../login/index.html'
                    : '/login/index.html';
                return new Promise(() => {}); // Never resolves — stops further execution
            }
            const errMsg = (data && (data.error || data.msg)) || `HTTP ${response.status}`;
            throw new Error(errMsg);
        }

        return data;
    } catch (error) {
        // Re-throw network errors (e.g., backend is down)
        if (error instanceof TypeError && error.message.includes('fetch')) {
            throw new Error('Cannot reach the server. Is the backend running on port 5000?');
        }
        console.error('API Error:', error);
        throw error;
    }
}

/**
 * fetchV1 — Same as fetchApi but targets /api/v1 namespace.
 */
async function fetchV1(endpoint, options = {}) {
    const token = localStorage.getItem('access_token');
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    try {
        const separator = endpoint.includes('?') ? '&' : '?';
        const cacheBuster = `_cb=${Date.now()}`;
        const response = await fetch(`${API_BASE_V1}${endpoint}${separator}${cacheBuster}`, {
            credentials: "include",
            ...options,
            headers
        });

        const contentType = response.headers.get('content-type') || '';
        let data = null;
        if (contentType.includes('application/json') && response.status !== 204) {
            data = await response.json();
        }

        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem('access_token');
                localStorage.removeItem('user');
                window.location.href = _IS_FILE_PROTOCOL ? '../login/index.html' : '/login/index.html';
                return new Promise(() => {});
            }
            const errMsg = (data && (data.error || data.msg)) || `HTTP ${response.status}`;
            throw new Error(errMsg);
        }
        return data;
    } catch (error) {
        if (error instanceof TypeError && error.message.includes('fetch')) {
            throw new Error('Cannot reach the server. Is the backend running on port 5000?');
        }
        console.error('API V1 Error:', error);
        throw error;
    }
}

/**
 * pollJob — Submit a scan and poll for the result.
 *
 * When Celery is active the scan API returns HTTP 202 + { job_id } immediately.
 * This helper polls /scan/result/<job_id> every 1.5 s until the scan
 * completes, fails, or exceeds the 60-second hard timeout (40 retries).
 *
 * Falls back transparently if the server returns HTTP 200 with a direct result
 * (Celery unavailable / sync fallback mode — no job_id in response).
 *
 * @param {string} endpoint   '/scan/url' or '/scan/email'
 * @param {object} body       Request body
 */
async function pollJob(endpoint, body) {
    // 1. Submit the scan job
    const submitResp = await fetchApi(endpoint, {
        method: 'POST',
        body: JSON.stringify(body)
    });

    // Synchronous fallback path (Celery unavailable — server ran scan inline).
    // HTTP 200 with full result, no job_id present.
    if (!submitResp || !submitResp.job_id) {
        return submitResp;
    }

    // Async Celery path — poll until complete, fail, or 60-second timeout.
    const jobId = submitResp.job_id;
    const MAX_RETRIES = 40;   // 40 × 1500 ms = 60 s hard ceiling
    let attempts = 0;

    while (attempts < MAX_RETRIES) {
        await new Promise(r => setTimeout(r, 1500));
        attempts++;

        let poll;
        try {
            poll = await fetchApi(`/scan/result/${jobId}`);
        } catch (e) {
            throw new Error('Lost connection while waiting for scan result. Please try again.');
        }

        if (poll.status === 'complete') return poll;
        if (poll.status === 'failed')   throw new Error(poll.error || 'Scan job failed on server.');
        // 'pending' | 'started' → keep polling
    }

    // Exceeded 60 s — surface a clean error rather than hanging forever
    throw new Error('Scan timed out after 60 seconds. The server may be under load — please try again.');
}
