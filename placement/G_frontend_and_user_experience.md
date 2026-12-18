# G. Frontend and User Experience — Architecture & Interaction Design

---

## 1. Pages, Components, and Navigation

The frontend is implemented as a cohesive, responsive web application served directly by Flask from `frontend_legacy/`:

| Page / Route | File Path | User Purpose & Key Widgets |
| :--- | :--- | :--- |
| **Landing Page** | `index.html` | Product introduction, interactive quick-scan demo, security architecture breakdown. |
| **Command Center** | `dashboard/index.html` | Primary SOC dashboard: Real-time URL scan bar, animated GSAP laser scanner, 7-day timeline chart, distribution donut, live intel feeds table. |
| **Email Analyzer** | `email/index.html` | Tabbed raw email text vs `.eml` file upload, SPF/DKIM/DMARC status pills, NLP BEC score gauge. |
| **Scan History** | `history/index.html` | Searchable historical scan audit table, threat type filters, CSV export trigger. |
| **Reports** | `reports/index.html` | Executive PDF and compliance export generator, risk trend summaries. |
| **Enterprise Hub** | `enterprise/index.html` | Pro/Enterprise controls: Phishing simulation builder, O365/Google Workspace OAuth mailbox hooks, SIEM webhook dispatchers. |
| **Billing** | `billing/index.html` | Subscription tier selector (Free vs Pro vs Enterprise) with integrated Razorpay checkout modal. |
| **Admin Panel** | `admin/index.html` | Super-admin console: System health status cards (Flask, ML, Redis, SQLite), platform-wide metrics, global scan stream. |
| **Settings** | `settings/index.html` | Profile management, password reset, API key generation with scope checkboxes. |
| **Login / Register** | `login/index.html`, `register/index.html` | Split-screen cyber aesthetic authentication portals. |

---

## 2. Component Hierarchy and State Management

```mermaid
graph TD
    subgraph HTML Document [Browser DOM]
        Head[Head: guard.js & Tailwind Config]
        Sidebar[Sidebar Navigation Component]
        Header[Sticky Header Bar & Quick Scan Input]
        MainView[Main Dynamic Content Panel]
    end

    subgraph Client State [localStorage & Runtime Memory]
        T[access_token]
        U[user profile: role, tier, is_admin]
        C[Chart.js Instances: timelineChart, distributionChart]
    end

    Head -->|Reads Sync| T
    Head -->|Reads Sync| U
    Sidebar -->|Inspects is_admin & tier| U
    MainView -->|Fetches data via aegis_api.js| C
```

- **State Management**:
  - Leverages HTML5 `localStorage` for cross-page session continuity (`access_token`, `user`).
  - Page-level runtime state is kept in memory (active Chart.js instances, pagination indices, filter strings).
  - Component updates are event-driven: submitting a new scan triggers in-place updates to `timelineChart` and `distributionChart` without full-page reloads.

---

## 3. Form Validation and API Integration (`aegis_api.js`)

- **Central API Client (`aegis_api.js`)**:
  - Automatically identifies whether the page is hosted on `http://localhost:5000` or running directly from disk (`file:///` protocol).
  - Automatically injects `Authorization: Bearer <token>` and `credentials: "include"`.
  - Appends cache-busting timestamps (`_cb=17918...`) to prevent browsers from caching stale statistical endpoints.
  - Automatically redirects the user to `/login/index.html` upon receiving a `401 Unauthorized` response.
- **Client Form Validation**:
  - Checks for non-empty strings and valid email formatting before dispatching HTTP payloads.
  - Enforces client-side file size constraints (max 500KB on `.eml` uploads) to prevent browser freezes.

---

## 4. Loading, Empty, Success, and Error States

| State | UI Representation in the Dashboard |
| :--- | :--- |
| **Loading State** | Scan buttons switch to `Analyzing...` with spinning FontAwesome icons (`fa-circle-notch fa-spin`); table rows show shimmer loading skeletons or pulse animations. |
| **Empty State** | Tables render clean empty placeholders (e.g., `<tr><td colspan="5">No scans yet. Submit a URL above to start.</td></tr>`). |
| **Success State** | Results box expands smoothly with GSAP animations; displays glowing colored borders (Green = `#10b981`, Yellow = `#f59e0b`, Red = `#ef4444`) with animated numerical count-up gauges (`animateCount`). |
| **Error State** | If an API fails or the network drops, buttons reset cleanly, and error cards render with user-friendly descriptions (e.g., `Scan failed: Connection refused`). |

---

## 5. Authentication and Route Protection (`guard.js`)

Route protection is implemented synchronously in the `<head>` of every protected page before the HTML `<body>` renders, completely eliminating visual flash:
1. **Immediate Token Check**: If `!localStorage.getItem('access_token')`, calls `window.location.replace('/login/index.html')` immediately.
2. **Synchronous Style Injection**: If `user.is_admin !== true`, injects `<style>a[href*="/admin/"] { display: none !important; }</style>` into the head, completely removing the Admin Panel link from the DOM for standard users.
3. **Role & Tier Adaptation**:
   - `super_admin`: Displays "System Admin" badge; exposes all navigation elements.
   - `pro` / `enterprise`: Unlocks "Enterprise Hub".
   - `free`: Adds a "Pro" pill to the Enterprise Hub link, redirecting to the billing page upon click.

---

## 6. Charts, Tables, Filtering, and Pagination

- **Threat Timeline Chart (`timelineChart`)**:
  - Rendered using Chart.js with dual gradient line fills (`#3b82f6` for safe, `#ef4444` for threats).
  - Fetches 7-day historical bucket counts from `/api/reports/timeline`.
  - Updated dynamically in-place without chart flickering via `timelineChart.update('none')`.
- **Risk Distribution Donut (`distributionChart`)**:
  - Displays proportional breakdown of Safe, Suspicious, and Phishing scans with a customized center cutout displaying total scan counts.
- **Tables and Filtering**:
  - Live Scan Feed and History tables display target URLs, threat type tags (`url`, `email`), animated risk score progress bars, status icons, and formatted timestamps.
  - History view supports instant client-side filtering by status (`All`, `Phishing`, `Suspicious`, `Safe`).

---

## 7. Responsive Design and Cyber Aesthetic

- **Design System**: Tailored dark-mode cyber interface using Tailwind CSS:
  - Deep obsidian backgrounds (`#05070B`, `#0a0d14`).
  - Subtle glowing border accents (`rgba(30,144,255,0.15)`).
  - Monospace font styling for IP addresses, domain targets, and cryptographic hashes (`font-mono`).
- **Mobile Adaptability**: Fully responsive using Tailwind grid breakpoints (`grid-cols-1 md:grid-cols-2 lg:grid-cols-4`). Sidebars collapse into clean off-canvas or compact drawer layouts on smaller screens.

---

## 8. How Backend Errors Are Presented to Users

- **Graceful Error Translation**: Backend JSON error objects (`{"error": "Invalid URL", "detail": "..."}`) are parsed and displayed as readable warning badges rather than displaying raw HTTP status codes.
- **Degraded Service Indicators**: If Redis or Celery is offline, the Admin Panel displays `Standby (Local)` with an amber indicator rather than declaring an outright failure, reassuring the operator that synchronous scanning remains operational.
