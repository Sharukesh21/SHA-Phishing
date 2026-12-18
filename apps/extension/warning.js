/**
 * warning.js — SHA Phishing Block Page (v4)
 * - Populates all threat details from URL params
 * - Reports false positives directly to backend via background message
 * - Handles Leave / Ignore / Report buttons
 */
document.addEventListener('DOMContentLoaded', () => {
    const params    = new URLSearchParams(window.location.search);
    const blockedUrl = decodeURIComponent(params.get('url')   || '');
    const score      = parseFloat(params.get('score') || '100');
    const source     = params.get('source') || 'ml_model';
    const scanId     = params.get('scan_id') || null;

    // Populate threat details
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };

    set('blockedUrl',       blockedUrl || 'Unknown URL');
    set('riskScore',        score.toFixed(1));
    set('threatLevel',      score >= 90 ? 'CRITICAL PHISHING' : 'HIGH RISK PHISHING');
    set('detectionSource',  source === 'local_heuristic' ? 'Local Heuristic (Offline Mode)' : 'SHA Unified Engine');

    // Fetch rich data from storage
    chrome.tabs.getCurrent((tab) => {
        if (!tab) return;
        chrome.storage.local.get([`scan_${tab.id}`], (data) => {
            const result = data[`scan_${tab.id}`];
            if (result) {
                if (result.threat_category && result.threat_category !== 'unknown') {
                    set('threatLevel', result.threat_category.replace(/_/g, ' ').toUpperCase());
                }
                if (result.reasons && result.reasons.length > 0) {
                    const reasonsBox = document.getElementById('reasonsBox');
                    const reasonsList = document.getElementById('reasonsList');
                    if (reasonsBox && reasonsList) {
                        reasonsBox.style.display = 'block';
                        reasonsList.textContent = '';
                        result.reasons.forEach(reason => {
                            const li = document.createElement('li');
                            li.textContent = reason;
                            reasonsList.appendChild(li);
                        });
                    }
                }
            }
        });
    });

    // ── Leave — safest option ─────────────────────────────────────────────────
    document.getElementById('btnLeave').addEventListener('click', () => {
        if (history.length > 1) history.back();
        else window.close();
    });

    // ── Ignore — user accepts risk ────────────────────────────────────────────
    document.getElementById('btnIgnore').addEventListener('click', () => {
        const btn = document.getElementById('btnIgnore');
        btn.textContent = 'Proceeding...';
        btn.disabled    = true;

        chrome.runtime.sendMessage({ type: 'SHA_ALLOW_URL', url: blockedUrl }, () => {
            window.location.href = blockedUrl;
        });
    });

    // ── Report False Positive — directly to backend API ───────────────────────
    document.getElementById('btnReport').addEventListener('click', () => {
        const btn = document.getElementById('btnReport');
        btn.textContent = 'Submitting...';
        btn.disabled    = true;

        chrome.runtime.sendMessage({
            type:    'SHA_REPORT_FP',
            url:     blockedUrl,
            scan_id: scanId,
            reason:  'User reported as false positive from extension warning page',
        }, (response) => {
            if (response && response.success) {
                btn.textContent = '✓ Reported — Thank You!';
                btn.style.background = '#166534';
            } else {
                btn.textContent = 'Report Failed';
                btn.disabled    = false;
            }
        });
    });
});
