# 41 — Frontend UI Source (Tailwind & GSAP)

## Source: `frontend_legacy/dashboard/index.html`

## Overview
The frontend dashboard is a pure HTML file heavily stylized using utility classes from the Tailwind CSS CDN and animated using GSAP (GreenSock Animation Platform).

---

## The "Cyber" Design System

The application uses a custom configured Tailwind theme injected directly into the `<head>` of the document.

```javascript
tailwind.config = {
    darkMode: 'class',
    theme: {
        extend: {
            colors: {
                cyber: {
                    900: '#05070B', // Deep background
                    800: '#0a0d14', // Panels
                    700: '#111520', // Borders
                    600: '#1a1f2e', // Hover states
                    accent: '#00D9FF', // Cyan highlights
                    primary: '#1E90FF', // Blue primary
                    glow: '#57C7FF', // Glow effects
                }
            }
        }
    }
}
```

### Visual Identity
- **Typography:** Inter font family.
- **Iconography:** FontAwesome 6.4.
- **Scrollbars:** Custom webkit scrollbar styled to match the dark `#05070B` background with a semi-transparent blue thumb.
- **Theme:** Forced dark mode (`<html class="dark">`).

---

## Data Visualization Libraries

1. **Chart.js (v4):** Used for rendering the risk meter gauge and historical threat trends (Scans vs Phishing Caught over time).
2. **GSAP (v3.12):** Used for advanced, high-performance UI animations. Instead of relying purely on CSS transitions, GSAP is used to animate elements in on page load (e.g., sliding in the evidence cards sequentially or animating the risk score counting up from 0 to its final value).

---

## Architecture Validation
Reading the raw HTML source perfectly validates the architectural assumptions made in File 05:
- It is a static HTML file.
- It relies entirely on client-side rendering.
- It pulls Tailwind via CDN rather than a Node.js build process.
- It uses Vanilla JS for DOM manipulation.

This confirms the frontend was designed to be lightweight, fast to prototype, and completely decoupled from the Flask backend (which only serves the static files and provides the JSON APIs).
