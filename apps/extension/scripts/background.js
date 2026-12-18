/**
 * SHA Phishing Protector — Background Service Worker v5.0
 *
 * All improvements implemented:
 *  1. Dynamic config pulled from backend (no hardcoded thresholds)
 *  2. Persistent cache in chrome.storage (survives service worker restarts)
 *  3. Per-tab scan queue / debounce (one scan per tab at a time)
 *  4. False positive reporting direct to backend API
 *  5. Persistent allow-list synced to backend (when logged in)
 *  6. Extension icon badge counter (threats blocked today)
 *  7. Scheduled re-scan of open tabs every N minutes
 *  8. HTTPS downgrade detection
 *  9. Enhanced multi-signal local heuristic (brand, entropy, page signals)
 * 10. Real-time popup sync via chrome.storage.onChanged
 * 11. Response normalization (old + new explainable AI backend formats)
 * 12. Page content analysis signals via content.js (SHA_PAGE_SIGNALS)
 * 13. Redirect chain analysis (cross-domain hops add risk)
 * 14. Scanned today counter + smart threat intelligence updates
 */

import { initConfig, BACKEND_URL } from './config.js';

// API endpoints — computed after initConfig() resolves at startup
function getApiScan()      { return `${BACKEND_URL}/api/scan/url`; }
function getApiConfig()    { return `${BACKEND_URL}/api/extension/config`; }
function getApiStats()     { return `${BACKEND_URL}/api/extension/stats`; }
function getApiFP()        { return `${BACKEND_URL}/api/extension/false-positive`; }
function getApiAllowlist() { return `${BACKEND_URL}/api/extension/allowlist`; }
function getApiBlocklist() { return `${BACKEND_URL}/api/reports/blocklist`; }

const BLOCKLIST_RULE_OFFSET = 10000;
const DYNAMIC_RULE_OFFSET   = 20000;

// CONFIG is always pulled from backend. dev_mock_enabled is removed — never fake results.
let CONFIG = {
  phishing_threshold:       75,
  suspicious_threshold:     50,
  cache_ttl_minutes:        10,
  rescan_interval_minutes:  10,
};

// Per-tab scan queue: tabId → Promise (ensures one scan per tab at a time)
const tabScanQueue = new Map();

// ── Redirect Chain Tracker ────────────────────────────────────────────────────
// tabId → { hops: number, domains: Set<string>, firstUrl: string }
const redirectChains = new Map();

// ── Startup ──────────────────────────────────────────────────────────────────

chrome.runtime.onInstalled.addListener(async () => {
  await initConfig();
  await chrome.storage.local.set({
    sha_autoblock_enabled: true,
    sha_blocked_today: 0,
    sha_scanned_today: 0,
  });
  await loadConfig();
  await syncBlocklistRules();
  await loadPersistedAllowlist();
  scheduleAlarms();
});

chrome.runtime.onStartup.addListener(async () => {
  await initConfig();
  await loadConfig();
  await syncBlocklistRules();
  await loadPersistedAllowlist();
  await refreshBadge();
  scheduleAlarms();
});

// ── Dynamic Config (no hardcoded thresholds) ─────────────────────────────────

async function loadConfig() {
  try {
    const res = await fetch(getApiConfig());
    if (res.ok) {
      const data = await res.json();
      CONFIG = { ...CONFIG, ...data };
      await chrome.storage.local.set({ sha_config: CONFIG });
    }
  } catch {
    // Backend offline — use cached config if available, else defaults
    const { sha_config } = await chrome.storage.local.get(['sha_config']);
    if (sha_config) CONFIG = sha_config;
  }
}

// ── Alarm Scheduling ─────────────────────────────────────────────────────────

function scheduleAlarms() {
  chrome.alarms.clearAll(() => {
    chrome.alarms.create('sha_sync_blocklist',   { periodInMinutes: 60 });       // Threat intel update
    chrome.alarms.create('sha_rescan_tabs',      { periodInMinutes: CONFIG.rescan_interval_minutes });
    chrome.alarms.create('sha_reload_config',    { periodInMinutes: 30 });
    chrome.alarms.create('sha_reset_daily',      { periodInMinutes: 1440 });     // Daily stats reset
    chrome.alarms.create('sha_threat_intel',     { periodInMinutes: 240 });      // Threat intel every 4 hours
  });
}

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === 'sha_sync_blocklist')   await syncBlocklistRules();
  if (alarm.name === 'sha_rescan_tabs')      await rescanOpenTabs();
  if (alarm.name === 'sha_reload_config')    await loadConfig();
  if (alarm.name === 'sha_threat_intel')     await syncBlocklistRules(); // Also pulls domain reputation updates
  if (alarm.name === 'sha_reset_daily') {
    await chrome.storage.local.set({ sha_blocked_today: 0, sha_scanned_today: 0 });
    updateBadge(0);
    console.log('[SHA] Daily stats reset.');
  }
});

// ── Persistent Cache (chrome.storage.local) ───────────────────────────────────

async function getCached(url) {
  const key = `cache_${btoa(url).replace(/=/g, '')}`;
  const data = await chrome.storage.local.get([key]);
  const entry = data[key];
  if (!entry) return null;
  const ageMs = Date.now() - entry.ts;
  if (ageMs > CONFIG.cache_ttl_minutes * 60 * 1000) {
    chrome.storage.local.remove([key]); // Expired — evict silently
    return null;
  }
  return entry.result;
}

async function setCache(url, result) {
  const key = `cache_${btoa(url).replace(/=/g, '')}`;
  await chrome.storage.local.set({ [key]: { result, ts: Date.now() } });
}

// ── Persistent Allow-list ─────────────────────────────────────────────────────

let allowedHosts = new Set(); // In-memory copy of the persisted allow-list

async function loadPersistedAllowlist() {
  const { sha_allowlist } = await chrome.storage.local.get(['sha_allowlist']);
  allowedHosts = new Set(sha_allowlist || []);
}

async function addToAllowlist(hostname) {
  allowedHosts.add(hostname);
  await chrome.storage.local.set({ sha_allowlist: [...allowedHosts] });

  const token = await getToken();
  if (token) {
    fetch(getApiAllowlist(), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ domain: hostname }),
    }).catch(() => {});
  }
}

async function removeFromAllowlist(hostname) {
  allowedHosts.delete(hostname);
  await chrome.storage.local.set({ sha_allowlist: [...allowedHosts] });

  const token = await getToken();
  if (token) {
    fetch(getApiAllowlist(), {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ domain: hostname }),
    }).catch(() => {});
  }
}

async function syncAllowlistFromBackend() {
  const token = await getToken();
  if (!token) return;
  try {
    const res = await fetch(getApiAllowlist(), { headers: { Authorization: `Bearer ${token}` } });
    if (res.ok) {
      const data = await res.json();
      allowedHosts = new Set(data.allowlist || []);
      await chrome.storage.local.set({ sha_allowlist: [...allowedHosts] });
    }
  } catch {}
}

// ── Badge Counter ─────────────────────────────────────────────────────────────

async function incrementBlockedToday() {
  const { sha_blocked_today = 0 } = await chrome.storage.local.get(['sha_blocked_today']);
  const newCount = sha_blocked_today + 1;
  await chrome.storage.local.set({ sha_blocked_today: newCount });
  updateBadge(newCount);
}

async function incrementScannedToday() {
  const { sha_scanned_today = 0 } = await chrome.storage.local.get(['sha_scanned_today']);
  await chrome.storage.local.set({ sha_scanned_today: sha_scanned_today + 1 });
}

function updateBadge(count) {
  // Global badge update (fallback)
  const text = count > 0 ? (count > 99 ? '99+' : String(count)) : '';
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color: count > 0 ? '#ef4444' : '#10b981' });
}

function setTabBadge(tabId, status) {
  if (status === 'phishing') {
    chrome.action.setBadgeText({ text: 'RISK', tabId });
    chrome.action.setBadgeBackgroundColor({ color: '#ef4444', tabId }); // Red
  } else if (status === 'suspicious') {
    chrome.action.setBadgeText({ text: 'WARN', tabId });
    chrome.action.setBadgeBackgroundColor({ color: '#f59e0b', tabId }); // Amber
  } else {
    chrome.action.setBadgeText({ text: 'SAFE', tabId });
    chrome.action.setBadgeBackgroundColor({ color: '#10b981', tabId }); // Green
  }
}

async function refreshBadge() {
  // Prefer backend stats if logged in
  try {
    const token = await getToken();
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const res = await fetch(getApiStats(), { headers });
    if (res.ok) {
      const data = await res.json();
      if (data.blocked_today > 0) {
        await chrome.storage.local.set({ sha_blocked_today: data.blocked_today });
        updateBadge(data.blocked_today);
        return;
      }
    }
  } catch {}

  // Fallback to local count
  const { sha_blocked_today = 0 } = await chrome.storage.local.get(['sha_blocked_today']);
  updateBadge(sha_blocked_today);
}

// ── Auth Helper ───────────────────────────────────────────────────────────────

async function getToken() {
  const { access_token } = await chrome.storage.local.get(['access_token']);
  return access_token || null;
}

// ── Local Heuristic (Enhanced Multi-Signal Risk Engine) ───────────────────────

function calculateLocalRisk(url, pageSignals = {}) {
  let score = 0;
  const lower = url.toLowerCase();
  let reasons = [];

  // URL Signals
  if (/\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/.test(lower)) {
    score += 35;
    reasons.push("IP address in URL");
  }
  
  // Brand Impersonation (Simple keyword substitute for now)
  const brands = ['paypal', 'apple', 'amazon', 'microsoft', 'google', 'bank', 'netflix', 'facebook'];
  for (const brand of brands) {
    if (lower.includes(brand) && !lower.includes(`.${brand}.com`)) {
        score += 40;
        reasons.push(`Brand impersonation detected: ${brand}`);
        break; // Only count once
    }
  }
  
  if (/secure.*login|login.*secure|verify.*account|account.*verify/i.test(lower)) {
    score += 20;
    reasons.push("Suspicious keyword pattern");
  }
  if ((lower.match(/\./g) || []).length > 5) {
    score += 15;
    reasons.push("High URL entropy (many subdomains)");
  }
  if (url.length > 100) {
    score += 10;
    reasons.push("Suspiciously long URL");
  }

  // Page Signals (from content.js)
  if (pageSignals.hasCredentialForm) {
    score += 30;
    reasons.push("Credential harvesting form detected");
  }
  if (pageSignals.hasHiddenIframes) {
    score += 20;
    reasons.push("Hidden iframes detected");
  }
  if (pageSignals.hasCrossOriginSubmit) {
    score += 40;
    reasons.push("Form submits credentials to unrelated domain");
  }

  return { 
    risk: Math.min(score, 99), 
    reasons,
    threat_category: score >= 75 ? "credential_phishing" : "suspicious_activity",
    confidence: score > 0 ? 80 : 100
  };
}

// ── Response Normalizer ───────────────────────────────────────────────────────

function normalizeResponse(apiResponse, localScoreObj, url) {
  // Normalize API Response
  if (apiResponse) {
    const risk = apiResponse.risk || apiResponse.risk_score || 0;
    return {
      risk_score: risk,
      status: apiResponse.status || (risk >= CONFIG.phishing_threshold ? 'phishing' : risk >= CONFIG.suspicious_threshold ? 'suspicious' : 'safe'),
      confidence: apiResponse.confidence || 85,
      reasons: Array.isArray(apiResponse.reasons) ? apiResponse.reasons : [],
      explanation: apiResponse.explanation || null,
      model_version: apiResponse.model_version || null,
      threat_category: typeof apiResponse.threat_category === 'string' ? apiResponse.threat_category : 'unknown',
      source: 'backend_api',
      scan_id: apiResponse.scan_id || null,
      incident_id: apiResponse.incident_id || null,
    };
  }

  // Fallback to local lightweight heuristic — clearly marked as estimate, NOT authoritative
  return {
    risk_score: localScoreObj.risk,
    status: localScoreObj.risk >= CONFIG.phishing_threshold ? 'phishing' : localScoreObj.risk >= CONFIG.suspicious_threshold ? 'suspicious' : 'safe',
    confidence: localScoreObj.confidence,
    reasons: localScoreObj.reasons,
    explanation: null,
    model_version: null,
    threat_category: localScoreObj.threat_category,
    source: 'local_heuristic',
    scan_id: null,
    incident_id: null,
  };
}

// ── Scan URL (with queue, cache, offline fallback) ───────────────────────────

async function scanUrl(url, tabId, pageSignals = null) {
  // 0. Validate URL before touching the network — never trust raw input
  try {
    const parsed = new URL(url);
    if (!['http:', 'https:'].includes(parsed.protocol)) return null;
    if (parsed.hostname.length > 253) return null;
  } catch { return null; }

  // 1. Persistent cache hit
  const cached = await getCached(url);
  if (cached && !pageSignals) return cached;

  // 2. Queue: if this tab already has an in-flight scan, wait for it
  if (tabScanQueue.has(tabId)) {
    await tabScanQueue.get(tabId);
    const afterQueue = await getCached(url);
    if (afterQueue && !pageSignals) return afterQueue;
  }

  // 3. Fire the actual scan
  let resolve;
  const scanPromise = new Promise(r => (resolve = r));
  tabScanQueue.set(tabId, scanPromise);

  let apiResult = null;
  try {
    const token = await getToken();
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);

    const res = await fetch(getApiScan(), {
      method: 'POST',
      headers,
      body: JSON.stringify({ url }),
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    if (res.status === 401) {
      // Token expired — clear it, do not retry with stale creds
      await chrome.storage.local.remove(['access_token']);
    }

    if (res.ok) {
      const data = await res.json();
      // Validate expected response shape before using
      if (data && (data.result || data.status || data.risk_score !== undefined)) {
        apiResult = data.result || data;
      }
    }
  } catch { /* backend offline or timeout — fall through to local heuristic */ }

  // 4. Calculate local risk (only lightweight heuristic, not authoritative)
  const localRiskObj = calculateLocalRisk(url, pageSignals || {});

  // 5. Normalize — if no API result, source will be 'local_heuristic'
  let finalResult = normalizeResponse(apiResult, localRiskObj, url);

  // If page signals add risk beyond what backend knew, note it (but don't override backend status)
  if (pageSignals && apiResult && localRiskObj.risk > finalResult.risk_score) {
    const merged = Array.from(new Set([...finalResult.reasons, ...localRiskObj.reasons]));
    finalResult = {
      ...finalResult,
      risk_score: localRiskObj.risk,
      reasons: merged,
      status: localRiskObj.risk >= CONFIG.phishing_threshold ? 'phishing' : localRiskObj.risk >= CONFIG.suspicious_threshold ? 'suspicious' : 'safe',
    };
  }

  await setCache(url, finalResult);
  resolve();
  tabScanQueue.delete(tabId);
  return finalResult;
}

// ── HTTPS Downgrade Detection ─────────────────────────────────────────────────
// Track what scheme a domain was last seen on
const domainSchemeCache = new Map(); // hostname → 'https' | 'http'

function checkHttpsDowngrade(url, hostname) {
  const scheme = url.startsWith('https://') ? 'https' : 'http';
  const previous = domainSchemeCache.get(hostname);

  if (previous === 'https' && scheme === 'http') {
    return true; // Downgrade detected!
  }

  domainSchemeCache.set(hostname, scheme);
  return false;
}

// ── Redirect Chain Analysis ───────────────────────────────────────────────────
// Uses webNavigation.onBeforeNavigate which fires on every hop including redirects.
// We track hops per tab, then factor the chain length into the final risk score.
//
// Risk multipliers:
//   ≥ 3 cross-domain hops  → +15 risk
//   ≥ 5 hops               → +30 risk (long chain = suspicious)
//   HTTP → HTTPS transition → no extra penalty (legitimate CDN pattern)

function trackRedirectChain(tabId, url) {
  try {
    const hostname = new URL(url).hostname;
    if (!redirectChains.has(tabId)) {
      redirectChains.set(tabId, { hops: 0, domains: new Set(), firstUrl: url });
    }
    const chain = redirectChains.get(tabId);
    chain.hops += 1;
    chain.domains.add(hostname);
    return chain;
  } catch {
    return null;
  }
}

function getRedirectRiskPenalty(tabId) {
  const chain = redirectChains.get(tabId);
  if (!chain) return { penalty: 0, hops: 0, crossDomain: false };
  const crossDomainCount = chain.domains.size;
  let penalty = 0;
  if (crossDomainCount >= 3) penalty += 15;
  if (chain.hops >= 5)       penalty += 30;
  return { penalty, hops: chain.hops, crossDomain: crossDomainCount > 1 };
}

// Clean up redirect chain when tab navigates to a final destination
chrome.webNavigation.onCompleted.addListener((details) => {
  if (details.frameId === 0) {
    // Keep for this session in case of re-scan but limit memory
    setTimeout(() => redirectChains.delete(details.tabId), 30000);
  }
});

chrome.tabs.onRemoved.addListener((tabId) => {
  redirectChains.delete(tabId);
});

// ── Core Navigation Intercept ─────────────────────────────────────────────────

chrome.webNavigation.onBeforeNavigate.addListener(async (details) => {
  if (details.frameId !== 0) return;
  if (!details.url.startsWith('http')) return;

  let hostname;
  try {
    hostname = new URL(details.url).hostname;
  } catch { return; }

  if (['localhost', '127.0.0.1', '::1'].some(h => hostname.includes(h))) return;
  if (allowedHosts.has(hostname)) return;

  const { sha_autoblock_enabled } = await chrome.storage.local.get(['sha_autoblock_enabled']);
  if (sha_autoblock_enabled === false) return;

  // Track redirect chain for this tab
  trackRedirectChain(details.tabId, details.url);

  // Check HTTPS downgrade
  const isDowngrade = checkHttpsDowngrade(details.url, hostname);

  const result = await scanUrl(details.url, details.tabId);
  if (!result) return;

  // ── Apply redirect chain risk penalty (additive on top of scan result) ──────
  const { penalty: redirectPenalty, hops, crossDomain } = getRedirectRiskPenalty(details.tabId);
  let adjustedScore = result.risk_score;
  if (redirectPenalty > 0) {
    adjustedScore = Math.min(adjustedScore + redirectPenalty, 100);
    const updatedReasons = [...(result.reasons || []), `Suspicious redirect chain: ${hops} hops across ${crossDomain ? 'multiple domains' : 'same domain'}`];
    result.risk_score = adjustedScore;
    result.reasons = updatedReasons;
    if (adjustedScore >= CONFIG.phishing_threshold) result.status = 'phishing';
    else if (adjustedScore >= CONFIG.suspicious_threshold) result.status = 'suspicious';
  }

  // Increment scanned today counter
  await incrementScannedToday();

  // Store result for popup display and storage.onChanged sync
  await chrome.storage.local.set({ [`scan_${details.tabId}`]: result });

  const score = result.risk_score;
  const isPhishing = score >= CONFIG.phishing_threshold || result.status === 'phishing';
  const isSuspicious = !isPhishing && (score >= CONFIG.suspicious_threshold || result.status === 'suspicious' || isDowngrade);

  if (isPhishing) {
    setTabBadge(details.tabId, 'phishing');
    // Hard block
    await addDynamicBlock(hostname);
    await incrementBlockedToday();

    const warningUrl = chrome.runtime.getURL(
      `warning.html?url=${encodeURIComponent(details.url)}&score=${score.toFixed(1)}&status=phishing&source=${result.source || 'ml_model'}&scan_id=${result.scan_id || ''}`
    );
    chrome.tabs.update(details.tabId, { url: warningUrl });

    chrome.notifications.create(`sha_block_${details.tabId}_${Date.now()}`, {
      type: 'basic',
      iconUrl: 'icons/icon.png',
      title: '🛡️ SHA: Phishing Blocked!',
      message: `Blocked: ${hostname}\nRisk: ${score.toFixed(1)}/100`,
      priority: 2,
    });

  } else if (isSuspicious) {
    setTabBadge(details.tabId, 'suspicious');
    // Soft warning banner via content script
    const reason = isDowngrade ? 'https_downgrade' : (redirectPenalty > 0 ? 'redirect_chain' : 'suspicious_score');
    chrome.tabs.sendMessage(details.tabId, {
      type: 'SHA_SHOW_BANNER',
      score,
      url: details.url,
      status: 'suspicious',
      reason,
    }).catch(() => {
      chrome.notifications.create(`sha_warn_${details.tabId}_${Date.now()}`, {
        type: 'basic',
        iconUrl: 'icons/icon.png',
        title: isDowngrade ? '⚠️ SHA: HTTPS Downgrade!' : '⚠️ SHA: Suspicious Site',
        message: isDowngrade
          ? `${hostname} switched from HTTPS to HTTP — possible attack!`
          : `Caution: ${hostname}\nRisk: ${score.toFixed(1)}/100`,
        priority: 1,
      });
    });
  } else {
    // Safe
    setTabBadge(details.tabId, 'safe');
    chrome.tabs.sendMessage(details.tabId, {
      type: 'SHA_SHOW_BANNER',
      score,
      url: details.url,
      status: 'safe',
      reason: 'safe_score',
    }).catch(() => {});
  }
});

// ── Scheduled Re-scan of Open Tabs ───────────────────────────────────────────

async function rescanOpenTabs() {
  const { sha_autoblock_enabled } = await chrome.storage.local.get(['sha_autoblock_enabled']);
  if (!sha_autoblock_enabled) return;

  const tabs = await chrome.tabs.query({ url: ['http://*/*', 'https://*/*'] });
  for (const tab of tabs) {
    if (!tab.url || !tab.url.startsWith('http')) continue;
    let hostname;
    try { hostname = new URL(tab.url).hostname; } catch { continue; }
    if (['localhost', '127.0.0.1'].some(h => hostname.includes(h))) continue;
    if (allowedHosts.has(hostname)) continue;

    // Only re-scan if the cached entry is expired
    const cached = await getCached(tab.url);
    if (cached) continue; // Still fresh

    const result = await scanUrl(tab.url, tab.id);
    if (!result) continue;

    await chrome.storage.local.set({ [`scan_${tab.id}`]: result });

    const score = result.risk_score;
    if (score >= CONFIG.phishing_threshold || result.status === 'phishing') {
      await addDynamicBlock(hostname);
      await incrementBlockedToday();
      const warningUrl = chrome.runtime.getURL(
        `warning.html?url=${encodeURIComponent(tab.url)}&score=${score.toFixed(1)}&status=phishing&source=${result.source || 'ml_model'}&scan_id=${result.scan_id || ''}`
      );
      chrome.tabs.update(tab.id, { url: warningUrl });
    }
  }
}

// ── Blocklist Sync (from server blocklist API) ────────────────────────────────

async function syncBlocklistRules() {
  try {
    const token = await getToken();
    if (!token) return;

    const res = await fetch(getApiBlocklist(), {
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    });
    if (!res.ok) return;

    const data = await res.json();
    const domains = data.domains || [];

    const existing = await chrome.declarativeNetRequest.getDynamicRules();
    const existingIds = existing
      .filter(r => r.id >= BLOCKLIST_RULE_OFFSET && r.id < DYNAMIC_RULE_OFFSET)
      .map(r => r.id);

    const newRules = domains.map((domain, idx) => ({
      id: BLOCKLIST_RULE_OFFSET + idx + 1,
      priority: 2,
      action: { type: 'block' },
      condition: { urlFilter: `||${domain}`, resourceTypes: ['main_frame', 'sub_frame'] },
    }));

    await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: existingIds, addRules: newRules });
    await chrome.storage.local.set({
      sha_blocklist_count: domains.length,
      sha_blocklist_updated: new Date().toISOString(),
    });

    console.log(`[SHA] Blocklist synced: ${domains.length} domains`);
  } catch (err) {
    console.warn('[SHA] Blocklist sync failed:', err.message);
  }
}

async function addDynamicBlock(hostname) {
  const rules = await chrome.declarativeNetRequest.getDynamicRules();
  if (rules.some(r => r.condition?.urlFilter === `||${hostname}`)) return;

  const ruleId = DYNAMIC_RULE_OFFSET + (Math.abs(hashCode(hostname)) % 8000) + 1;
  try {
    await chrome.declarativeNetRequest.updateDynamicRules({
      addRules: [{
        id: ruleId,
        priority: 3,
        action: { type: 'block' },
        condition: { urlFilter: `||${hostname}`, resourceTypes: ['main_frame', 'sub_frame'] },
      }],
    });
  } catch {}
}

function hashCode(str) {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (Math.imul(31, h) + str.charCodeAt(i)) | 0;
  return h;
}

// ── Message Listener ──────────────────────────────────────────────────────────
// SECURITY: Only accept messages from the extension's own pages or content scripts.
// Messages from arbitrary web pages are rejected.

const ALLOWED_TYPES = new Set([
  'SHA_PAGE_SIGNALS', 'SHA_GET_TOKEN', 'SHA_ALLOW_URL', 'SHA_REMOVE_ALLOW',
  'SHA_TOGGLE_AUTOBLOCK', 'SHA_REPORT_FP', 'SHA_LOGIN', 'SHA_LOGOUT', 'SHA_GET_STATS',
]);

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  // Reject messages not from the extension itself
  if (sender.origin && sender.origin !== `chrome-extension://${chrome.runtime.id}`) {
    sendResponse({ success: false, error: 'Unauthorized sender' });
    return;
  }

  // Validate message has a known type string
  if (!message || typeof message.type !== 'string' || !ALLOWED_TYPES.has(message.type)) {
    sendResponse({ success: false, error: 'Unknown message type' });
    return;
  }

  if (message.type === 'SHA_PAGE_SIGNALS') {
    if (!sender.tab || !sender.tab.id) { sendResponse({ success: false }); return; }
    // Validate URL from content script — treat as untrusted
    let validUrl;
    try {
      const parsed = new URL(message.url);
      if (!['http:', 'https:'].includes(parsed.protocol)) { sendResponse({ success: false }); return; }
      validUrl = parsed.href;
    } catch { sendResponse({ success: false }); return; }

    scanUrl(validUrl, sender.tab.id, message.signals || {}).then(async (result) => {
      if (!result) return;
      const score = result.risk_score;
      if (score >= CONFIG.phishing_threshold || result.status === 'phishing') {
        let hostname;
        try { hostname = new URL(validUrl).hostname; } catch { return; }
        await addDynamicBlock(hostname);
        await incrementBlockedToday();
        const warningUrl = chrome.runtime.getURL(
          `warning.html?url=${encodeURIComponent(validUrl)}&score=${score.toFixed(1)}&status=phishing&source=${encodeURIComponent(result.source || 'backend_api')}&scan_id=${encodeURIComponent(result.scan_id || '')}`
        );
        chrome.tabs.update(sender.tab.id, { url: warningUrl });
      }
    });
    sendResponse({ success: true });
    return true;
  }

  if (message.type === 'SHA_GET_TOKEN') {
    // Only return token indicator — never expose raw token to content scripts
    getToken().then(token => sendResponse({ authenticated: !!token }));
    return true;
  }

  if (message.type === 'SHA_ALLOW_URL') {
    let hostname;
    try { hostname = new URL(message.url).hostname; } catch { sendResponse({ success: false }); return; }
    if (!hostname || hostname.length > 253) { sendResponse({ success: false }); return; }

    addToAllowlist(hostname).then(async () => {
      const rules = await chrome.declarativeNetRequest.getDynamicRules();
      const toRemove = rules.filter(r => r.condition?.urlFilter?.includes(hostname)).map(r => r.id);
      if (toRemove.length) await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: toRemove });
      sendResponse({ success: true });
    });
    return true;
  }

  if (message.type === 'SHA_REMOVE_ALLOW') {
    let hostname;
    try { hostname = new URL(message.url).hostname; } catch { sendResponse({ success: false }); return; }
    if (hostname) removeFromAllowlist(hostname);
    sendResponse({ success: true });
    return true;
  }

  if (message.type === 'SHA_TOGGLE_AUTOBLOCK') {
    if (typeof message.enabled !== 'boolean') { sendResponse({ success: false }); return; }
    chrome.storage.local.set({ sha_autoblock_enabled: message.enabled });
    sendResponse({ success: true });
    return true;
  }

  if (message.type === 'SHA_REPORT_FP') {
    // FP reporting always requires authentication
    getToken().then(async (token) => {
      if (!token) { sendResponse({ success: false, error: 'Not authenticated' }); return; }

      // Validate inputs — never blindly forward from content script
      const url = typeof message.url === 'string' ? message.url.substring(0, 2048) : null;
      const scan_id = typeof message.scan_id === 'string' ? message.scan_id.substring(0, 64) : null;
      const reason = typeof message.reason === 'string' ? message.reason.substring(0, 500) : 'User reported false positive';

      if (!url) { sendResponse({ success: false }); return; }

      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 10000);
        const res = await fetch(getApiFP(), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
          },
          body: JSON.stringify({ url, scan_id, reason }),
          signal: controller.signal,
        });
        clearTimeout(timeoutId);
        if (res.ok) {
          const data = await res.json();
          sendResponse({ success: true, message: data.message });
        } else {
          sendResponse({ success: false });
        }
      } catch {
        sendResponse({ success: false });
      }
    });
    return true;
  }

  if (message.type === 'SHA_LOGIN') {
    // Token must be a non-empty string
    if (typeof message.token !== 'string' || !message.token) {
      sendResponse({ success: false }); return;
    }
    chrome.storage.local.set({ access_token: message.token }).then(async () => {
      await syncBlocklistRules();
      await syncAllowlistFromBackend();
      await refreshBadge();
      sendResponse({ success: true });
    });
    return true;
  }

  if (message.type === 'SHA_LOGOUT') {
    // Clear all sensitive state and scan cache on logout
    chrome.storage.local.get(null, (allData) => {
      const keysToRemove = Object.keys(allData).filter(k =>
        k === 'access_token' ||
        k === 'sha_user_email' ||
        k.startsWith('cache_') ||
        k.startsWith('scan_')
      );
      chrome.storage.local.remove(keysToRemove);
    });
    updateBadge(0);
    sendResponse({ success: true });
    return true;
  }

  if (message.type === 'SHA_GET_STATS') {
    refreshBadge().then(async () => {
      const data = await chrome.storage.local.get(['sha_blocked_today', 'sha_scanned_today', 'sha_blocklist_count']);
      sendResponse(data);
    });
    return true;
  }
});
