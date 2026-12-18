# 18 — Interview Q&A: Project Decisions & Design Choices

## Q1: Why did you build this project?
**Answer:** I wanted to build something that solved a real, measurable problem in cybersecurity — not a tutorial project. Phishing accounts for over 80% of reported security incidents. The existing solutions are all reactive: they maintain blacklists of known-bad URLs. My system is proactive — it analyzes URL structure, behavior, and content to detect attacks that have never been seen before. It also gave me the opportunity to build a genuinely distributed system with ML, which required solving real engineering problems like preventing server crashes, managing async jobs, and keeping a model fresh over time.

---

## Q2: Why use four detection engines instead of just the ML model?
**Answer:** Each engine catches what the others miss. The ML model catches structurally suspicious URLs but fails on URL shorteners (bit.ly hides the real domain) and on legitimate-looking fake domains. Threat Intelligence catches known-bad URLs instantly but fails on brand-new zero-day domains that haven't been reported yet. The Visual/JS Sandbox catches attacks hidden behind JavaScript but is too slow to run on every single request. NLP catches email scams with no URLs at all. Together, they cover each other's blind spots. The risk scores are additive — if two engines agree, the confidence is higher.

---

## Q3: What was the hardest technical problem you solved?
**Answer:** The Out-Of-Memory crashes caused by running Playwright headless browsers on the Flask API thread. When multiple users submitted URLs simultaneously, each spawned a Chromium browser process consuming 200-400 MB of RAM. With 4-5 concurrent requests, the server ran out of memory and the entire API crashed. The solution had two parts: first, I moved browser scanning to a dedicated Celery queue — completely decoupling it from the API server. Second, I added a `threading.Semaphore(3)` inside the Celery worker that limits to 3 concurrent browser instances regardless of how many tasks are queued. This kept RAM usage bounded while maintaining throughput.

---

## Q4: Why did you use the Repository Pattern in auth_service_v2?
**Answer:** auth_service.py V1 made direct SQLAlchemy calls inside the service methods. This meant to test the auth service, I needed a real database. In V2, I separated data access into `UserRepository` and `ApiKeyRepository` classes. The service layer accepts them as dependencies. In tests, I can pass mock repositories that return fake data — no database needed. The refactor also made it easier to add Google OAuth and API key support because the data layer was cleanly separated. The architectural evolution from V1 to V2 is visible in the codebase — both files exist as evidence of intentional refactoring.

---

## Q5: Why store JWT tokens in localStorage instead of HTTP-only cookies?
**Answer:** Honest answer: localStorage was chosen for development simplicity. It makes debugging easy — you can inspect tokens in the browser console. The security trade-off is that localStorage is accessible to JavaScript, making it vulnerable to XSS attacks. HTTP-only cookies cannot be read by JavaScript at all, making them more secure. In a production environment, I would migrate to HTTP-only cookies with SameSite=Strict and CSRF token protection. This is a known security trade-off that I made deliberately for a college project with the intention of documenting the upgrade path.

---

## Q6: Why did you choose Redis as both the message broker AND cache?
**Answer:** Redis serves three roles: Celery message broker (stores task queues), Celery result backend (stores task results), and application cache (stores VT/GSB API results). Using one Redis instance for all three keeps the infrastructure simple. In a high-scale production system, I would separate them — a dedicated Redis cluster for Celery queues and a separate cache cluster — to prevent cache eviction from interfering with task queue performance. For the current scale, one Redis instance is sufficient and operationally simpler.

---

## Q7: Why did you add a Phishing Simulation module?
**Answer:** Detection alone solves half the problem. The weakest link in security is human behavior — people clicking suspicious links. The phishing simulation module lets IT administrators send controlled fake phishing emails to employees. Those who click are redirected to an educational page explaining what they missed. This turns near-misses into learning moments. It also makes the platform more valuable to enterprise customers — it's not just a detection tool, it's a complete security awareness training platform. The simulation click data also feeds back into the analytics dashboard showing which departments are most vulnerable.

---

## Q8: What would you change if you had to rebuild this from scratch?
**Answer:** Three things. First, I would use FastAPI throughout instead of Flask — it's faster, async-native, and auto-generates API documentation. Second, I would use Pydantic models for all request/response validation from day one, rather than adding it later. Third, I would store JWT tokens in HTTP-only cookies instead of localStorage from the beginning. These are all learnable lessons from building the system — each choice made sense at the time given the constraints, and the current architecture documents the real evolution of the thinking.

---

## Q9: How does the feedback loop actually improve the model?
**Answer:** When an analyst marks a scan as a false positive via `POST /api/feedback/false-positive`, the system re-extracts the 20 URL features for that URL, stores them with label `0` (safe) in the SQLite `training_samples.db`, and records the analyst's verdict in the scan's `details` JSON. The next time `auto_retrain.py` runs — nightly via Celery Beat — it picks up all samples where `used_in_training=0`, combines them with the base dataset, and retrains. If the new model accuracy exceeds the current model on the held-out test set, it gets promoted. So analyst corrections directly correct the model's behavior for future similar URLs.

---

## Q10: Is this project production-ready?
**Answer:** Honest answer: it is production-ready architecturally but not production-deployed. The code handles graceful degradation, has proper error handling, structured logging, Prometheus metrics, and SSRF protection. The Docker Compose file starts the full stack with one command. The Terraform and Helm charts would provision and deploy to AWS EKS with real configuration. What's missing for true production readiness: load testing at scale, a CDN for the frontend, proper secret rotation procedures, and an operational runbook. The gap between "architected for production" and "battle-tested in production" is real, and I acknowledge it honestly.
