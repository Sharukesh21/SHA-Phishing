# 38 — Chrome Extension Source Deep Dive

## Source: `apps/extension/scripts/background.js`

## Overview
The Chrome Extension is built using **Manifest V3**. It doesn't just passively send URLs to the backend — it performs sophisticated local analysis and state tracking before making network calls.

---

## 5 Advanced Local Capabilities (Verified from Source)

The `background.js` file reveals several highly advanced features running directly inside the user's browser:

### 1. Per-Tab Scan Queue (Debouncing)
```javascript
const tabScanQueue = new Map();
```
To prevent overloading the backend when a user opens multiple tabs or a page rapidly redirects, the extension tracks scans per tab ID. It ensures only **one scan per tab executes at a time**.

### 2. Redirect Chain Tracking
```javascript
const redirectChains = new Map();
// Tracks: tabId -> { hops: number, domains: Set<string>, firstUrl: string }
```
Phishing links often redirect through multiple tracking domains before landing on the fake page. The extension tracks every hop a tab makes. Cross-domain hops actively increase the local risk score before the backend is even queried.

### 3. HTTPS Downgrade Detection
The extension actively monitors if a secure HTTPS site suddenly redirects to an unencrypted HTTP page, flagging this as an immediate risk indicator.

### 4. Local Multi-Signal Heuristics
Before calling the backend, the extension runs local checks:
- **Brand checks** (is a brand name in a non-brand domain?)
- **Entropy checks** (does the URL look like random gibberish?)
- **Page signals** (received from `content.js`, e.g., hidden forms)

### 5. Scheduled Re-Scans
The extension doesn't just scan on page load. It has a `rescan_interval_minutes` (default 10 mins). It will quietly re-scan open tabs in the background. Why? Because a legitimate site might be compromised *after* the user opens the tab, or a dormant phishing page might activate its malicious payload on a timer.

---

## API Communication
The extension uses a configuration object pulled from the backend at startup, defining thresholds:
```javascript
let CONFIG = {
  phishing_threshold: 75,
  suspicious_threshold: 50,
  cache_ttl_minutes: 10,
  rescan_interval_minutes: 10,
};
```
Endpoints used:
- `/api/scan/url` — Main scan
- `/api/extension/stats` — Updates the extension icon badge counter (threats blocked today)
- `/api/extension/allowlist` — Syncs the user's personal allowlist
- `/api/extension/false-positive` — Lets the user report false positives directly from the browser popup

---

## Storage & Sync
The extension uses `chrome.storage.local` to track states across sessions:
- `sha_autoblock_enabled` (bool)
- `sha_blocked_today` (integer)
- `sha_scanned_today` (integer)

Updates to these values trigger `chrome.storage.onChanged` listeners to instantly update the popup UI without needing to refresh the popup.
