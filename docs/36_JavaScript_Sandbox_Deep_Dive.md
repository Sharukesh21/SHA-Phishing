# 36 — JavaScript Sandbox Deep Dive

## Source: `backend_legacy/app/sandbox/js_sandbox.py`

## Why a JS Sandbox Exists

The ML model and DOM similarity engine work on static HTML. But 60%+ of modern phishing pages use JavaScript to:
- Load the fake login form AFTER the page renders (evading static scrapers)
- Encode the malicious payload using `eval(atob(...))` (base64 obfuscation)
- Redirect users through multiple pages before showing the phishing form
- Fingerprint the visitor's browser before deciding whether to show the attack

The JS Sandbox uses Playwright to open the URL in a real headless Chrome browser, execute all JavaScript, and intercept these behaviors at runtime.

---

## What the Sandbox Detects (Verified from Source)

### 1. JavaScript Obfuscation Patterns
```
eval(atob(...))                    → base64 obfuscation
eval(unescape(...))                → unescape obfuscation
String.fromCharCode(mass decode)   → character code obfuscation
\x41\x42\x43... (10+ hex chars)   → hex-encoded strings
document.write(unescape(...))      → write-time obfuscation
Large integer arrays               → charCode array obfuscation
```

### 2. Anti-Debugging Tricks
```
debugger statement                 → trying to prevent inspection
setInterval + devtools check       → kills page if devtools open
performance.now() timing           → detects slow execution (debugger)
function.toString().length check   → detects modified functions
```

### 3. Browser Fingerprinting
```
canvas.getImageData()              → canvas fingerprinting
navigator.plugins/platform/etc.    → navigator fingerprinting
screen.width/height/colorDepth    → screen fingerprinting
WebGLRenderingContext              → WebGL fingerprinting
AudioContext.createOscillator()    → audio fingerprinting
RTCPeerConnection                  → WebRTC IP leak probe
```

### 4. Credential Harvesting Detection
- Intercepts all form POSTs.
- If form submits to a domain that is NOT a trusted brand domain (`paypal.com`, `google.com`, etc.), it flags credential harvesting.

### 5. Redirect Chains
- Monitors `window.location` mutations.
- Records every URL the page redirects through.
- A chain of 3+ redirects is a strong phishing signal.

---

## Trusted Domains (Brand Allowlist)
```python
'paypal': ['paypal.com'],
'microsoft': ['microsoft.com', 'live.com'],
'google': ['google.com', 'accounts.google.com'],
'amazon': ['amazon.com'],
'apple': ['apple.com', 'icloud.com'],
'facebook': ['facebook.com', 'fb.com'],
'dropbox': ['dropbox.com'],
'linkedin': ['linkedin.com'],
'github': ['github.com']
```

Any form submission to a domain NOT in this list that claims to be from these brands is flagged.

---

## Fallback to Static Analysis

If Playwright is unavailable (not installed, memory limit reached), the sandbox falls back to downloading raw HTML and running the same regex patterns against the static source code. This catches many obfuscated scripts even without full execution.

---

## Hard Timeout: 20 Seconds

All Playwright operations are wrapped in a 20-second hard timeout. If the page takes longer to load (e.g., honeypot that delays responses to evade scanners), the sandbox stops and returns whatever signals it collected up to that point.

---

## Why Playwright Instead of Selenium?
- Playwright is faster to launch.
- Playwright has native network request interception (`page.route()`).
- Playwright can intercept `fetch()` and `XMLHttpRequest` calls natively.
- Playwright is maintained by Microsoft and has better async support.

---

## Interview Answer
> *"The JavaScript Sandbox opens the suspicious URL in a headless Chrome browser using Playwright. While the page loads, we intercept all JavaScript execution and look for 6 categories of malicious behavior: JS obfuscation patterns like eval+atob, anti-debugging tricks, browser fingerprinting, credential form submissions to untrusted domains, redirect chains, and network requests. This catches attacks that completely bypass the ML model because they have no suspicious URL text — the malicious code only reveals itself after JavaScript runs."*
