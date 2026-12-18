# 05 — Frontend Implementation (Complete)

## Technology Stack
- **HTML5** — Page structure
- **Tailwind CSS** — Utility-first styling (no custom CSS framework needed)
- **Vanilla JavaScript** — No React, Vue, or Angular. Deliberate choice for simplicity.
- **Chrome Extension APIs (Manifest V3)** — Browser extension

## Why Vanilla JS Instead of React?
The frontend is a Multi-Page Application (MPA), not a Single-Page Application (SPA). Each HTML file is a complete, independent page. This was chosen because:
1. Faster to build during development.
2. No build step (no webpack/npm) — just open the HTML file.
3. All engineering effort focused on the backend detection engines.
4. Each page is small enough that component re-use is not necessary.

---

## Authentication Pattern (Consistent Across All Pages)

Every page except `login/index.html` follows the same startup pattern:
```javascript
// 1. Read token
const token = localStorage.getItem('access_token');

// 2. Guard — if no token, redirect to login
if (!token) { window.location.href = '/login'; }

// 3. Attach to every API call
fetch('/api/scan/url', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + token
    },
    body: JSON.stringify({ url: inputValue })
})
// 4. On 401 response — try token refresh, then redirect to login
```

---

## The 8 Pages

### 1. `login/index.html`
- Email + password form → `POST /api/auth/login`
- Google OAuth button → `POST /api/auth/google` with Google ID token
- On success: stores `access_token` + `refresh_token` in localStorage, redirects to dashboard

### 2. `dashboard/index.html`
- **URL scan box** → `POST /api/scan/url`
- **Risk meter** (animated gauge 0–100)
- **Evidence cards** (RED/ORANGE/YELLOW colour coding from explainability output)
- **Live org scan feed** (polls `GET /api/scan/history`)
- **Stats widgets** (total scans, threats caught today)

### 3. `email/index.html`
- Text area for email content → `POST /api/scan/email`
- File upload for `.eml` files → `POST /api/scan/email/eml`
- Shows DKIM validation result, SPF check, sender mismatch alerts

### 4. `history/index.html`
- Paginated scan history table with filters (date, type, status)
- Click row → shows full JSON details (all engine outputs)
- CSV export button

### 5. `reports/index.html`
- Full explainability report for a specific scan
- Raw ML feature values displayed
- VirusTotal + GSB verdict details
- Printable format for SOC analysts

### 6. `settings/index.html`
- Profile management (username, email, password change)
- Organization settings (org_admin+): SIEM webhook URL config
- API key management: create/revoke programmatic access tokens
- URL allowlist management

### 7. `enterprise/index.html` (org_admin+ only)
- Member management (list, role change, deactivate)
- Usage analytics (scans per day, API calls)
- Billing/subscription management
- Phishing simulation campaign creation

### 8. `training/phished.html`
- Reached only via simulated phishing link click
- Shows: "You just clicked a simulated phishing link!"
- Educational content on what to look for
- Records click event to simulation analytics

---

## Chrome Extension (`apps/extension/`)

Built with **Manifest V3** — the current Chrome extension standard.

### How It Works
1. User installs extension from Chrome Web Store (or local dev load).
2. On every URL navigation, the extension's **background service worker** intercepts the URL.
3. Checks against user's personal **allowlist** (cached locally).
4. If not allowlisted: calls `POST /api/extension/scan` with the URL.
5. Shows **browser popup** with risk score result:
   - Green badge = Safe
   - Orange badge = Suspicious
   - Red badge = PHISHING (blocks page with warning overlay)
6. User can add URL to allowlist directly from the popup.

### Why a Separate `/api/extension/scan` Endpoint?
The extension endpoint is optimized for speed — it returns only the minimum data needed to show a badge (status + risk_score). The full dashboard endpoint returns the complete explainability tree which would be slow for real-time browsing.
