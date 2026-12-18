// Use storage-backed backend URL — same source of truth as background.js
async function getBackendUrl() {
    const { sha_backend_url } = await chrome.storage.local.get(['sha_backend_url']);
    if (sha_backend_url && sha_backend_url.startsWith('https://')) return sha_backend_url;
    return 'http://localhost:5000';
}

document.addEventListener('DOMContentLoaded', async () => {
    const autoblockToggle  = document.getElementById('autoblockToggle');
    const protectionBadge  = document.getElementById('protectionBadge');
    const resultScore      = document.getElementById('resultScore');
    const resultLabel      = document.getElementById('resultLabel');
    const resultSub        = document.getElementById('resultSub');
    const loginSection     = document.getElementById('loginSection');
    const loggedInSection  = document.getElementById('loggedInSection');
    const loginBtn         = document.getElementById('loginBtn');
    const logoutBtn        = document.getElementById('logoutBtn');
    const rescanBtn        = document.getElementById('rescanBtn');
    const errorMsg         = document.getElementById('errorMsg');
    const footerUser       = document.getElementById('footerUser');
    const blockedTodayEl   = document.getElementById('blockedToday');
    const scannedTodayEl   = document.getElementById('scannedToday');
    const allowlistSection = document.getElementById('allowlistSection');
    const allowlistItems   = document.getElementById('allowlistItems');

    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

    // ── Load initial state from storage ────────────────────────────────────────
    const storage = await chrome.storage.local.get([
        'sha_autoblock_enabled',
        'access_token',
        'sha_user_email',
        'sha_blocked_today',
        'sha_scanned_today',
        'sha_allowlist',
        'sha_blocklist_count',
        tab ? `scan_${tab.id}` : '__none__',
    ]);

    autoblockToggle.checked = storage.sha_autoblock_enabled !== false;
    updateBadgeUI(storage.sha_autoblock_enabled !== false);
    updateBlockedCount(storage.sha_blocked_today || 0);
    if (scannedTodayEl) scannedTodayEl.textContent = storage.sha_scanned_today || 0;

    // Total blocked = blocklist count from server
    const totalEl = document.getElementById('blockedTotal');
    if (totalEl && storage.sha_blocklist_count) totalEl.textContent = storage.sha_blocklist_count;

    if (storage.access_token) {
        showLoggedIn(storage.sha_user_email || 'Logged In');
    }

    if (tab) {
        renderResult(storage[`scan_${tab.id}`]);
    }

    renderAllowlist(storage.sha_allowlist || []);

    // ── Real-time sync via storage.onChanged ─────────────────────────────────
    chrome.storage.onChanged.addListener((changes, area) => {
        if (area !== 'local') return;

        if (changes.sha_blocked_today) {
            updateBlockedCount(changes.sha_blocked_today.newValue || 0);
        }
        if (changes.sha_scanned_today) {
            if (scannedTodayEl) scannedTodayEl.textContent = changes.sha_scanned_today.newValue || 0;
        }
        if (changes.sha_blocklist_count) {
            const el = document.getElementById('blockedTotal');
            if (el) el.textContent = changes.sha_blocklist_count.newValue || 0;
        }
        if (tab && changes[`scan_${tab.id}`]) {
            renderResult(changes[`scan_${tab.id}`].newValue);
        }
        if (changes.sha_allowlist) {
            renderAllowlist(changes.sha_allowlist.newValue || []);
        }
        if (changes.sha_autoblock_enabled) {
            const enabled = changes.sha_autoblock_enabled.newValue !== false;
            autoblockToggle.checked = enabled;
            updateBadgeUI(enabled);
        }
    });

    // ── Auto-block toggle ──────────────────────────────────────────────────────
    autoblockToggle.addEventListener('change', () => {
        const enabled = autoblockToggle.checked;
        updateBadgeUI(enabled);
        chrome.runtime.sendMessage({ type: 'SHA_TOGGLE_AUTOBLOCK', enabled });
    });

    // ── Rescan button ──────────────────────────────────────────────────────────
    rescanBtn.addEventListener('click', async () => {
        if (!tab?.url?.startsWith('http')) return;
        rescanBtn.textContent = '⏳ Scanning...';
        rescanBtn.disabled    = true;
        resultLabel.textContent = 'Scanning...';

        try {
            const { access_token } = await chrome.storage.local.get(['access_token']);
            const headers = { 'Content-Type': 'application/json' };
            if (access_token) headers['Authorization'] = `Bearer ${access_token}`;

            const backendUrl = await getBackendUrl();
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 15000);

            const res = await fetch(`${backendUrl}/api/scan/url`, {
                method: 'POST',
                headers,
                body: JSON.stringify({ url: tab.url }),
                signal: controller.signal,
            });
            clearTimeout(timeoutId);

            if (res.ok) {
                const data = await res.json();
                const result = data.result || (data.status ? data : null);
                if (result) {
                    await chrome.storage.local.set({ [`scan_${tab.id}`]: result });
                }
            } else if (res.status === 401) {
                resultLabel.textContent = 'Session expired';
                resultLabel.className   = 'result-label suspicious-color';
            } else {
                resultLabel.textContent = 'Analysis unavailable';
                resultLabel.className   = 'result-label suspicious-color';
            }
        } catch {
            resultLabel.textContent = 'SHA service unavailable';
            resultLabel.className   = 'result-label suspicious-color';
        } finally {
            rescanBtn.textContent = '🔍 Rescan This Page';
            rescanBtn.disabled    = false;
        }
    });

    // ── Login ──────────────────────────────────────────────────────────────────
    loginBtn.addEventListener('click', async () => {
        const email    = document.getElementById('emailInput').value.trim();
        const password = document.getElementById('passwordInput').value;
        if (!email || !password) return;

        loginBtn.textContent = 'Signing in...';
        loginBtn.disabled    = true;
        errorMsg.classList.add('hidden');

        try {
            const backendUrl = await getBackendUrl();
            const res = await fetch(`${backendUrl}/api/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            });
            const data = await res.json();

            if (res.ok) {
                await chrome.storage.local.set({
                    access_token:    data.access_token,
                    sha_user_email:  email,
                });
                chrome.runtime.sendMessage({ type: 'SHA_LOGIN', token: data.access_token });
                showLoggedIn(email);
            } else {
                errorMsg.textContent = data.error || 'Login failed';
                errorMsg.classList.remove('hidden');
            }
        } catch {
            errorMsg.textContent = 'Cannot reach server';
            errorMsg.classList.remove('hidden');
        } finally {
            loginBtn.textContent = 'Sign In to Dashboard';
            loginBtn.disabled    = false;
        }
    });

    // ── Logout ────────────────────────────────────────────────────────────────
    logoutBtn.addEventListener('click', async () => {
        await chrome.storage.local.remove(['access_token', 'sha_user_email']);
        chrome.runtime.sendMessage({ type: 'SHA_LOGOUT' });
        showLoggedOut();
    });

    // ── Allow-list management ──────────────────────────────────────────────────
    document.getElementById('addAllowBtn')?.addEventListener('click', async () => {
        if (!tab?.url) return;
        const hostname = new URL(tab.url).hostname;
        chrome.runtime.sendMessage({ type: 'SHA_ALLOW_URL', url: tab.url });
        // Storage onChanged will update the UI automatically
    });

    // ── Helpers ───────────────────────────────────────────────────────────────

    function renderResult(result) {
        if (!result) {
            resultScore.textContent = '--';
            resultLabel.textContent = 'Not scanned yet';
            resultSub.textContent   = 'Click Rescan to analyze this page';
            resultScore.className   = 'result-score safe-color';
            resultLabel.className   = 'result-label safe-color';
            return;
        }

        const score  = typeof result.risk_score === 'number' ? result.risk_score.toFixed(1) : '--';
        const status = result.status || 'safe';
        resultScore.textContent = score;
        resultSub.textContent   = result.source === 'local_heuristic' ? '(offline estimate)' : '';

        if (status === 'phishing' || result.risk_score >= 75) {
            resultScore.className   = 'result-score phishing-color';
            resultLabel.className   = 'result-label phishing-color';
            resultLabel.textContent = '🚨 Phishing — BLOCKED';
        } else if (status === 'suspicious' || result.risk_score >= 50) {
            resultScore.className   = 'result-score suspicious-color';
            resultLabel.className   = 'result-label suspicious-color';
            resultLabel.textContent = '⚠️ Suspicious';
        } else {
            resultScore.className   = 'result-score safe-color';
            resultLabel.className   = 'result-label safe-color';
            resultLabel.textContent = '✅ Safe';
        }
    }

    function renderAllowlist(allowlist) {
        if (!allowlistItems) return;
        const countEl = document.getElementById('allowlistCount');
        if (countEl) countEl.textContent = allowlist.length;

        // Safely clear children
        while (allowlistItems.firstChild) {
            allowlistItems.removeChild(allowlistItems.firstChild);
        }

        if (!allowlist.length) {
            const emptyDiv = document.createElement('div');
            emptyDiv.style.cssText = 'color:#4b5563;font-size:11px;text-align:center;padding:4px 0;';
            emptyDiv.textContent = 'No allowed domains';
            allowlistItems.appendChild(emptyDiv);
            return;
        }

        allowlist.forEach(domain => {
            const row = document.createElement('div');
            row.style.cssText = 'display:flex;align-items:center;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1c1e2e;';

            const span = document.createElement('span');
            span.style.cssText = 'font-size:12px;color:#d1d5db;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:200px;';
            span.title = domain;
            span.textContent = domain;

            const btn = document.createElement('button');
            btn.className = 'remove-allow-btn';
            btn.style.cssText = 'background:none;border:none;color:#ef4444;cursor:pointer;font-size:13px;padding:0 4px;';
            btn.textContent = '✕';
            btn.dataset.domain = domain;
            btn.addEventListener('click', () => {
                chrome.runtime.sendMessage({ type: 'SHA_REMOVE_ALLOW', url: `https://${domain}` });
            });

            row.appendChild(span);
            row.appendChild(btn);
            allowlistItems.appendChild(row);
        });
    }

    function updateBlockedCount(count) {
        if (blockedTodayEl) blockedTodayEl.textContent = count;
    }

    function updateBadgeUI(enabled) {
        if (enabled) {
            protectionBadge.textContent = '● ACTIVE';
            protectionBadge.className   = 'status-badge badge-active';
        } else {
            protectionBadge.textContent = '○ PAUSED';
            protectionBadge.className   = 'status-badge badge-inactive';
        }
    }

    function showLoggedIn(email) {
        loginSection.classList.add('hidden');
        loggedInSection.classList.remove('hidden');
        if (allowlistSection) allowlistSection.classList.remove('hidden');
        footerUser.textContent = email;
    }

    function showLoggedOut() {
        loginSection.classList.remove('hidden');
        loggedInSection.classList.add('hidden');
        if (allowlistSection) allowlistSection.classList.add('hidden');
        footerUser.textContent = '';
        document.getElementById('emailInput').value    = '';
        document.getElementById('passwordInput').value = '';
    }
});
