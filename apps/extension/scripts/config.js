/**
 * SHA Extension Configuration
 *
 * This is the single authoritative configuration point for the extension.
 *
 * ENVIRONMENT SETUP:
 *   - Development: SHA_BACKEND_URL is set to localhost via browser override or left unset.
 *   - Production: Set SHA_BACKEND_URL to your real API domain before packaging.
 *
 * IMPORTANT: No secrets, credentials, or API keys belong here.
 * The BACKEND_URL is not a secret — it is the public API endpoint.
 */

// Read from extension storage (set by admin via options page), fall back to dev default.
// This ensures no hardcoded production URL is baked into the bundle.
export async function getBackendUrl() {
  const { sha_backend_url } = await chrome.storage.local.get(['sha_backend_url']);
  if (sha_backend_url && sha_backend_url.startsWith('https://')) {
    return sha_backend_url;
  }
  // Development fallback (not used in store builds)
  return 'http://localhost:5000';
}

// Synchronous version for module-level API constant construction.
// Background service worker must call initConfig() before any API calls.
export let BACKEND_URL = 'http://localhost:5000';

export async function initConfig() {
  const url = await getBackendUrl();
  BACKEND_URL = url;
}
