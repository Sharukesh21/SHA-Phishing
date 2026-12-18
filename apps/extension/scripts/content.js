/**
 * SHA Phishing Protector — Content Script
 * Injects an in-page warning banner for SUSPICIOUS (non-phishing) sites.
 * For full phishing blocks, the background.js redirects to warning.html instead.
 */

let bannerInjected = false;

chrome.runtime.onMessage.addListener((message) => {
  if (message.type === 'SHA_SHOW_BANNER' && !bannerInjected) {
    injectBanner(message.score, message.url, message.status);
    bannerInjected = true;
  }
});

// ── Page Content Analysis (Phase 1) ──────────────────────────────────────────

function analyzePage() {
  const signals = {
    hasCredentialForm: false,
    hasHiddenIframes: false,
    hasCrossOriginSubmit: false
  };

  // 1. Check for password fields
  if (document.querySelector('input[type="password"]')) {
    signals.hasCredentialForm = true;
  }

  // 2. Check for hidden iframes
  const iframes = document.querySelectorAll('iframe');
  for (const iframe of iframes) {
    const style = window.getComputedStyle(iframe);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0' || iframe.width === '0' || iframe.height === '0') {
      signals.hasHiddenIframes = true;
      break;
    }
  }

  // 3. Credential exfiltration (cross-origin form submit)
  const forms = document.querySelectorAll('form');
  for (const form of forms) {
    if (form.action) {
      try {
        const actionUrl = new URL(form.action);
        if (actionUrl.hostname !== window.location.hostname && form.querySelector('input[type="password"]')) {
          signals.hasCrossOriginSubmit = true;
          break;
        }
      } catch (e) {
        // invalid URL
      }
    }
  }

  // Send signals back to background for dynamic risk calculation
  if (signals.hasCredentialForm || signals.hasHiddenIframes || signals.hasCrossOriginSubmit) {
    chrome.runtime.sendMessage({
      type: 'SHA_PAGE_SIGNALS',
      url: window.location.href,
      signals
    });
  }
}

// Run analysis on load
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', analyzePage);
} else {
  analyzePage();
}

function injectBanner(score, url, status) {
  const banner = document.createElement('div');
  banner.id = 'sha-warning-banner';

  const container = document.createElement('div');
  
  if (status === 'safe') {
    container.style.cssText = "position: fixed; bottom: 20px; right: 20px; z-index: 2147483647; background: rgba(17, 24, 39, 0.75); backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); color: white; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; font-size: 13px; padding: 8px 16px; border-radius: 12px; border: 1px solid rgba(34, 197, 94, 0.3); display: flex; align-items: center; gap: 8px; box-shadow: 0 8px 32px rgba(0,0,0,0.2); opacity: 0; transform: translateY(10px); transition: all 0.3s ease;";

    const iconSpan = document.createElement('span');
    iconSpan.style.fontSize = '16px';
    iconSpan.textContent = '✅';

    const textSpan = document.createElement('span');
    const strong = document.createElement('strong');
    strong.textContent = 'SHA: ';
    textSpan.appendChild(strong);
    textSpan.appendChild(document.createTextNode('Safe Site '));
    
    const scoreSpan = document.createElement('span');
    scoreSpan.style.color = '#22c55e';
    scoreSpan.textContent = `(${score.toFixed(1)}/100)`;
    textSpan.appendChild(scoreSpan);

    container.appendChild(iconSpan);
    container.appendChild(textSpan);
    banner.appendChild(container);
    
    document.body.appendChild(banner);
    
    requestAnimationFrame(() => {
      container.style.opacity = '1';
      container.style.transform = 'translateY(0)';
    });
    
    setTimeout(() => {
      container.style.opacity = '0';
      container.style.transform = 'translateY(10px)';
      setTimeout(() => banner.remove(), 300);
    }, 3000);
    
  } else {
    // Suspicious Banner
    container.style.cssText = "position: fixed; top: 0; left: 0; right: 0; z-index: 2147483647; background: rgba(26, 17, 16, 0.85); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); border-bottom: 1px solid rgba(245, 158, 11, 0.3); color: white; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; font-size: 14px; padding: 10px 20px; display: flex; align-items: center; justify-content: space-between; box-shadow: 0 4px 20px rgba(0,0,0,0.3); gap: 12px;";

    const leftDiv = document.createElement('div');
    leftDiv.style.cssText = 'display:flex;align-items:center;gap:10px;';
    
    const iconSpan = document.createElement('span');
    iconSpan.style.fontSize = '20px';
    iconSpan.textContent = '⚠️';
    
    const textSpan = document.createElement('span');
    const strongPrefix = document.createElement('strong');
    strongPrefix.textContent = 'SHA Warning: ';
    textSpan.appendChild(strongPrefix);
    textSpan.appendChild(document.createTextNode('This site has a suspicious risk score of '));
    
    const scoreStrong = document.createElement('strong');
    scoreStrong.style.color = '#f59e0b';
    scoreStrong.textContent = `${score.toFixed(1)}/100`;
    textSpan.appendChild(scoreStrong);
    textSpan.appendChild(document.createTextNode('. Proceed with caution.'));
    
    leftDiv.appendChild(iconSpan);
    leftDiv.appendChild(textSpan);

    const rightDiv = document.createElement('div');
    rightDiv.style.cssText = 'display:flex;gap:8px;flex-shrink:0;';
    
    const leaveBtn = document.createElement('button');
    leaveBtn.style.cssText = "padding: 6px 14px; background: rgba(245, 158, 11, 0.2); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.4); border-radius: 8px; font-weight: bold; cursor: pointer; font-size: 13px; transition: all 0.2s;";
    leaveBtn.textContent = '← Leave';
    
    const dismissBtn = document.createElement('button');
    dismissBtn.style.cssText = "padding: 6px 14px; background: transparent; color: #9ca3af; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 8px; cursor: pointer; font-size: 13px; transition: all 0.2s;";
    dismissBtn.textContent = 'Dismiss';

    rightDiv.appendChild(leaveBtn);
    rightDiv.appendChild(dismissBtn);

    container.appendChild(leftDiv);
    container.appendChild(rightDiv);
    banner.appendChild(container);

    document.body.style.marginTop = '52px';
    document.body.insertAdjacentElement('beforebegin', banner);

    leaveBtn.onmouseover = () => { leaveBtn.style.background = 'rgba(245, 158, 11, 0.3)'; };
    leaveBtn.onmouseout = () => { leaveBtn.style.background = 'rgba(245, 158, 11, 0.2)'; };
    leaveBtn.onclick = () => history.back();

    dismissBtn.onmouseover = () => { dismissBtn.style.color = 'white'; dismissBtn.style.borderColor = 'rgba(255,255,255,0.3)'; };
    dismissBtn.onmouseout = () => { dismissBtn.style.color = '#9ca3af'; dismissBtn.style.borderColor = 'rgba(255,255,255,0.1)'; };
    dismissBtn.onclick = () => {
      banner.remove();
      document.body.style.marginTop = '';
    };
  }
}
