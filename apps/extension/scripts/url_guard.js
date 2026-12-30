// Pre-navigation URL guard with TTL cache and trusted-site allowlist
const SCAN_CACHE_TTL_MS = 5 * 60 * 1000;
const _scanCache = new Map();

function isTrustedDomain(hostname, trustedList = []) {
  const host = (hostname || '').toLowerCase();
  return trustedList.some((d) => host === d.toLowerCase() || host.endsWith('.' + d.toLowerCase()));
}

function getCachedScan(url) {
  const entry = _scanCache.get(url);
  if (!entry) return null;
  if (Date.now() > entry.expiresAt) {
    _scanCache.delete(url);
    return null;
  }
  return entry.result;
}

function setCachedScan(url, result) {
  _scanCache.set(url, { result, expiresAt: Date.now() + SCAN_CACHE_TTL_MS });
}

if (typeof module !== 'undefined') {
  module.exports = { isTrustedDomain, getCachedScan, setCachedScan };
}
