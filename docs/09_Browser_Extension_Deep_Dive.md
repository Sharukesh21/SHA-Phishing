# SHA Browser Extension Security & Operations

## Architecture Overview
The SHA Browser Extension serves as a lightweight, secure client connecting users to the primary SHA Phishing Detection System. It is intentionally designed as a **dumb client** — the authoritative detection logic lives on the backend, and the extension merely relays signals and displays determinations.

### Core Components
1. **Background Service Worker (`background.js`)**
   - The heart of the extension. Runs statelessly and manages all authenticated communication with the SHA API.
   - Handles the scan queue, enforcing a debounce mechanism (one scan per tab at a time) to prevent API rate limiting.
   - Synchronizes threat intelligence blocklists and allowlists directly into `chrome.declarativeNetRequest` for high-performance, native URL blocking before a page even loads.

2. **Content Script (`content.js`)**
   - Injected into all web pages. It is restricted to extracting page signals (e.g., hidden iframes, password fields) and sending them to the background worker.
   - Renders visual warning banners securely using strictly safe DOM APIs (`document.createElement`, `textContent`).

3. **Popup Interface (`popup.js`)**
   - Provides user controls, session management (login/logout), manual rescanning capabilities, and displays current domain status.

## Security Posture

### 1. Zero-Trust Message Passing
The background script operates under a zero-trust model for incoming messages:
- **Origin Validation:** All internal messages are strictly validated to ensure they originate from the extension itself (`chrome-extension://[ID]`). External pages cannot trigger internal actions.
- **Token Protection:** The JWT access token is stored securely in `chrome.storage.local`. Content scripts **never** possess or view the token. The `SHA_GET_TOKEN` event only returns a boolean to indicate session state.
- **Type Validation:** All incoming message types and payload parameters are heavily typed and bounds-checked.

### 2. Defensive API Integration
- **Timeouts:** All API calls use an `AbortController` to prevent hanging threads.
- **Dynamic Configuration:** The extension does not ship with hardcoded production backend URLs. The URL is resolved dynamically via `getBackendUrl()` from extension storage.
- **Fallback Heuristics:** If the SHA backend is unreachable, the extension defaults to a lightweight local heuristic engine. This local engine is strictly treated as an *estimate* and will not override the central engine if the central engine is reachable.

### 3. XSS Prevention (DOM Safety)
- The extension strictly adheres to Manifest V3's Content Security Policy.
- The use of `innerHTML`, `outerHTML`, and `eval()` is entirely prohibited across all scripts (`content.js`, `popup.js`, `warning.js`).
- All dynamic UI changes are executed via safe DOM traversal and text injection.

### 4. Data Purging
- When a user initiates a logout, the extension forcefully purges all sensitive context from storage, including the JWT access token, cached URL scans, and the user's email.

## Configuration Deployment (Enterprise)
For enterprise deployments, the backend URL can be seeded directly into the extension's storage layer upon installation via managed Chrome policies or enterprise onboarding scripts by setting the `sha_backend_url` key in `chrome.storage.local`.
