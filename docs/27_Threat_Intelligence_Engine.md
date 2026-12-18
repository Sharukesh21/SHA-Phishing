# 27 — Threat Intelligence Engine (Complete)

## Overview
Verified directly from `backend_legacy/app/threat_intelligence/intel_manager.py`.

---

## What Is Threat Intelligence?

The ML model looks at URL structure. But it cannot know if a specific URL was already caught by other security companies. Threat Intelligence is asking the global security community: *"Have you seen this URL before, and is it evil?"*

---

## The Two Intelligence Sources

### Source 1: VirusTotal API
*   **What it is:** Aggregates results from 70+ antivirus engines worldwide.
*   **How it works:** Submits the URL to VirusTotal's API. Gets back how many of 70+ engines flagged it.
*   **Risk Modifier:** If flagged → adds up to `+80` to the risk score.
*   **Caching:** Results are cached in Redis (TTL configurable). If the same URL is scanned again within the cache window, the API is NOT called again.

### Source 2: Google Safe Browsing API (v4)
*   **What it is:** Google's real-time URL blacklist maintained by crawling billions of pages.
*   **Threat Types Checked:** `MALWARE`, `SOCIAL_ENGINEERING`, `UNWANTED_SOFTWARE`, `POTENTIALLY_HARMFUL_APPLICATION`
*   **Risk Modifier:** If matched → adds `+80` to the risk score.
*   **Caching:** Results cached in Redis separately from VirusTotal.

---

## Concurrent Execution (Key Architecture Decision)

Previously, VirusTotal and Google Safe Browsing were called **sequentially**:
- Worst case: `VT timeout (10s)` + `GSB timeout (5s)` = **15 seconds** of waiting.

Now they run in **parallel** using `concurrent.futures.ThreadPoolExecutor(max_workers=2)`:
- Worst case: `max(10s, 5s)` = **10 seconds** of waiting.
- This is a 33% latency improvement for the worst case scenario.

```python
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
    f_vt  = ex.submit(self.check_virustotal, url)
    f_gsb = ex.submit(self.check_google_safe_browsing, url)
```

---

## Graceful Degradation (Failure Handling)

The system is designed so that Threat Intel failure **never crashes a scan**:

| Failure Scenario | What Happens |
|---|---|
| VirusTotal API times out | `risk_modifier = 0`, scan continues with ML + GSB results |
| Invalid API key (401/403) | VT is disabled for that process lifetime, scan continues |
| GSB API times out | `risk_modifier = 0`, scan continues with ML + VT results |
| Both APIs fail | ML + Visual + NLP engines still produce a result |
| Redis cache is unavailable | APIs are called directly (no caching fallback) |

---

## Redis Caching Architecture

To avoid paying for the same VirusTotal API call twice:
1. Before calling VT: check Redis for a cached result.
2. If found (cache hit): return immediately, no API cost.
3. If not found (cache miss): call API, store result in Redis with TTL.

Two separate TTLs exist:
- `CACHE_TTL_VT` (success): longer TTL (e.g., 1 hour) — safe URL stays safe.
- `CACHE_TTL_API_FAIL` (failure): shorter TTL (e.g., 5 minutes) — retry failed calls sooner.

---

## Interview Answer
> *"The Threat Intelligence engine runs VirusTotal and Google Safe Browsing concurrently using a ThreadPoolExecutor to minimize latency. Results are cached in Redis so we never call the same API twice for the same URL. If either API fails or times out, the system gracefully returns a zero risk modifier and continues with the other detection engines — the scan never crashes."*
