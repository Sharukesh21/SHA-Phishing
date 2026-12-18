# 19 — Interview Q&A: Scenarios & Problem Solving

## Scenario 1: "Design the URL scanning system from scratch"

> **Answer:**
> "I'd start with the problem: we need to classify a URL as phishing or safe. No single signal is reliable enough, so I'd build layered detection.
>
> Layer 1: ML model. Extract structural features from the URL string — no network call needed. Fast, cheap, runs in milliseconds. Catches the majority of phishing through URL patterns.
>
> Layer 2: Threat Intelligence. Query VirusTotal and Google Safe Browsing concurrently using a ThreadPoolExecutor. These check global reputation databases. Results are cached in Redis with a 1-hour TTL to avoid repeat API costs.
>
> Layer 3: Visual/DOM analysis. Fetch the page and compare its HTML structure, title, and input fields against known brand templates. This catches visual clones.
>
> Layer 4: JavaScript execution. Open in headless Chrome for URLs that pass the other layers. Intercept JS behavior — form submissions, redirect chains, obfuscation patterns.
>
> Architecture: The first three layers run synchronously and complete in 2-5 seconds. Layer 4 runs as an async Celery task with a Semaphore to limit concurrent browsers. All results are aggregated into a 0-100 risk score with an explainability evidence list."

---

## Scenario 2: "Your ML model is producing too many false positives. What do you do?"

> **Answer:**
> "First, I check what the false positives have in common. Are they all from the same domain pattern? A specific TLD? Long URLs from legitimate services like Google Forms or SharePoint?
>
> Second, I add those patterns to the allowlist for the affected organization through the settings page, which is stored in the user's `preferences` JSON column.
>
> Third — the sustainable fix — I use the Analyst Feedback Loop. Analysts mark each false positive via `POST /api/feedback/false-positive`. Each correction stores the URL with label 0 (safe) in the training database. The next nightly retraining cycle incorporates these corrections, making the model less likely to flag similar URLs in the future.
>
> If false positives are widespread, I also tune the decision threshold. Instead of classifying everything above 50% probability as phishing, I might raise the threshold to 65% for the ML engine specifically, with human review triggered for the 50-65% range."

---

## Scenario 3: "Your API server starts crashing under load. What happened and how do you fix it?"

> **Answer:**
> "This happened in V1. Playwright headless browsers were running on the Flask API thread. Each Chromium instance uses 200-400 MB of RAM. With concurrent requests, total RAM exceeded the server limit and the process was killed by the OS.
>
> Fix: Two-part solution. First, move Playwright to dedicated Celery workers via a separate queue (`sha.visual`) — completely isolating browser memory from the API server. Second, add `threading.Semaphore(3)` inside the worker to limit concurrent Playwright instances to 3 maximum, regardless of how many tasks are queued. This guarantees RAM stays bounded. The queue absorbs burst traffic — tasks queue rather than crash."

---

## Scenario 4: "How would you scale this system to 10x the current load?"

> **Answer:**
> "Current bottlenecks in order of impact:
>
> 1. Playwright workers — horizontally scale Celery workers. Each worker node runs independently. Kubernetes handles this with HPA (Horizontal Pod Autoscaler).
>
> 2. VirusTotal/GSB API rate limits — add Redis result caching with longer TTL. Same URL submitted 100 times in an hour only calls the API once.
>
> 3. Database reads — add read replicas for the PostgreSQL cluster. All SELECT queries route to replicas, only writes go to the primary.
>
> 4. ML inference — the FastAPI ML microservice is stateless. Add 3-5 replicas behind a load balancer. Each replica loads the same .pkl model.
>
> 5. API Gateway — Gunicorn workers scale horizontally. Flask-Limiter with Redis backend already handles distributed rate limiting.
>
> The Terraform and Kubernetes configs in the repo already define this topology — it just needs cloud provisioning."

---

## Scenario 5: "A user reports that a phishing URL got a 'safe' result. How do you investigate?"

> **Answer:**
> "Step 1: Retrieve the scan record from PostgreSQL using the scan_id. Check the `details` JSON column — it contains every engine's output: ML score, feature values, VT result, GSB result, DOM similarity score.
>
> Step 2: Check if VirusTotal had the URL in its database at the time of scanning. If it returned 'no matches' but the URL was reported as phishing later, it was a zero-day attack — not in VT's database yet.
>
> Step 3: Check the ML score. Were the URL's features below the detection threshold? If so, check which specific features were low. Was it a legitimate-looking domain that just happened to contain suspicious keywords?
>
> Step 4: If the URL is confirmed phishing, an analyst submits it via `POST /api/feedback/confirm-threat`. This stores it with label 1 in the training database. The next nightly retraining will incorporate this miss and hopefully detect similar patterns in the future.
>
> Step 5: If it's a systemic miss — multiple similar URLs getting through — I adjust the feature weights or add a new feature to catch this pattern class."

---

## Scenario 6: "How do you explain to a non-technical manager what this system does?"

> **Answer:**
> "Think of phishing like counterfeit currency. A blacklist is like a list of known fake serial numbers — it only catches fakes that have been spotted before. Our system is like a trained expert who examines the paper quality, printing technique, and watermarks — detecting fakes based on what they ARE, not whether they've been seen before.
>
> When someone submits a URL, our system asks four questions simultaneously: Does the URL structure look suspicious? Has any security company seen this URL before? Does the actual webpage look like a copy of a real brand? Does the code on the page behave like malware? If enough of these questions raise red flags, we alert the user immediately with plain-English explanations of exactly what we found suspicious."

---

## Scenario 7: "What would you add if you had 3 more months?"

> **Answer:**
> "Three specific things, in priority order.
>
> First: Bloom filter for URL deduplication. Before running any detection engine, check a Redis Bloom filter. If the URL was scanned in the last hour with the same result, return the cached result immediately. Zero compute cost for repeat submissions.
>
> Second: Active SIEM bidirectionality. Currently we push alerts TO the SIEM. I'd add a webhook receiver that accepts confirmed threat intelligence FROM the SIEM back into our system, automatically adding confirmed threats to the training database.
>
> Third: Per-domain behavioral baselining. Build a moving average of how often a domain gets flagged. Sudden spikes in scan requests for a domain that has never been seen before indicate a live phishing campaign in progress. This would enable proactive alerting before users even submit the URL."
