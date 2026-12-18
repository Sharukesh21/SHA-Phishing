# 34 — Frontend Complete Page-by-Page Walkthrough

## Overview
Every frontend page in `frontend_legacy/` verified from the filesystem. The frontend is built with HTML, Tailwind CSS, and Vanilla JavaScript. It communicates with the Flask API using standard `fetch()` calls with JWT Bearer tokens stored in `localStorage`.

---

## Page 1: Login (`login/index.html`)

### What It Does
- Login form with email and password fields.
- On submit: `POST /api/auth/login` → receives `access_token` and `refresh_token`.
- Stores tokens in `localStorage`.
- Redirects to `dashboard/index.html`.
- Contains "Login with Google" button that initiates Google OAuth flow.

### Interview Q: Where is the JWT stored?
> *"In `localStorage`. This is a deliberate design choice for simplicity in a demo/college project. In production, HTTP-only cookies are more secure because they cannot be accessed by JavaScript, protecting against XSS token theft."*

---

## Page 2: Dashboard (`dashboard/index.html`)

### What It Does
- **Main scan input:** URL submission box → calls `POST /api/scan/url`.
- **Risk meter:** Animated gauge showing 0–100 risk score.
- **Evidence cards:** Displays the explainability output — each detection signal as a colour-coded card (RED=HIGH, ORANGE=MEDIUM, YELLOW=LOW).
- **Statistics widgets:** Total scans today, phishing caught, false positives, threat trends.
- **Live scan feed:** Auto-refreshing list of recent scans across the org.
- **Auth guard:** On load, checks `localStorage` for token. If missing or expired → redirect to login.

### Interview Q: How does the dashboard get its data?
> *"On page load, the dashboard makes multiple `fetch()` calls to the backend API using the JWT token stored in localStorage. The scan history widget polls `GET /api/scan/history?org=true`. The statistics widgets call separate aggregation endpoints. All data comes from PostgreSQL via the Flask API."*

---

## Page 3: Email Scanner (`email/index.html`)

### What It Does
- Text area for pasting raw email content.
- File upload button for `.eml` files → calls `POST /api/scan/email/eml`.
- Shows same risk score and evidence cards as the URL dashboard.
- Specific to email detections: shows DKIM validation result, SPF check, sender mismatch alerts.

---

## Page 4: History (`history/index.html`)

### What It Does
- Paginated table of all past scans for the user/org.
- Filter by: date range, scan type (url/email), status (safe/suspicious/phishing).
- Clicking a row shows the full `details` JSON — all engine outputs.
- Export button for downloading CSV reports.

---

## Page 5: Reports (`reports/index.html`)

### What It Does
- Detailed explainability report for a specific scan.
- Shows full evidence breakdown with technical source labels.
- Shows raw ML feature values used for the prediction.
- Shows VirusTotal and GSB verdict details.
- Printable/shareable format for SOC analysts.

---

## Page 6: Settings (`settings/index.html`)

### What It Does
- **Profile settings:** Change username, email, password.
- **Organization settings** (org_admin+): Org name, domain, SIEM webhook URL, scan limits.
- **API keys management:** List, create, and revoke programmatic API keys.
- **Notification preferences:** Toggle email alerts, webhook notifications.
- **Allowlist management:** Add trusted URLs/domains that should never be flagged.

---

## Page 7: Enterprise Admin (`enterprise/index.html`)

### What It Does
- Available only to `org_owner` and `org_admin` roles.
- **User management:** List all org members, change roles, deactivate accounts.
- **Usage statistics:** Scans per day, API calls, storage used.
- **Subscription management:** Current plan, usage limits, upgrade/cancel.
- **Phishing simulation:** Create and manage training campaigns.
- **Audit logs:** Who scanned what and when.

---

## Page 8: Phishing Simulation Landing (`training/phished.html`)

### What It Does
- This is NOT a user-navigated page — users land here after clicking a simulated phishing link.
- Shows a large warning: *"This was a phishing simulation test."*
- Displays exactly what clues they missed (urgency language, suspicious sender).
- Links to security awareness training resources.
- Records the click event to the simulation campaign analytics.

---

## Frontend Architecture Summary

```
localStorage
  ├── access_token (JWT, 15 min)
  └── refresh_token (JWT, 30 days)

Every page on load:
  1. Read access_token from localStorage
  2. If missing → redirect to login/index.html
  3. If present → attach as Authorization: Bearer <token>
  4. fetch() to Flask API endpoints
  5. On 401 response → try refresh → if fail → redirect to login

API Communication Pattern:
  fetch('/api/scan/url', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer ' + localStorage.getItem('access_token')
    },
    body: JSON.stringify({ url: inputValue })
  })
```

---

## Interview Answer
> *"The frontend is a multi-page application built with HTML, Tailwind CSS, and Vanilla JavaScript. Each page independently reads the JWT token from localStorage and attaches it to every API call. There is no central router or framework like React — each HTML file is a standalone page. This kept the frontend simple and fast to build while I focused engineering effort on the backend detection engines and ML pipeline."*
