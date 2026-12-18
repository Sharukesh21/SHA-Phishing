# 14 — Interview Pitches by Interviewer Type

## HR / Non-Technical Interviewer

> *"I built a cybersecurity tool that protects people from phishing scams — the fake websites that steal your passwords and banking information. When you get an email with a suspicious link, you can paste it into my system and it will tell you within seconds whether the website is dangerous. It uses artificial intelligence to analyze the website structure, checks it against global security databases, and even opens the website in an invisible browser to watch what it actually does. I also built a Chrome browser extension so people get automatic warnings while browsing the internet."*

---

## Technical Interviewer (General SWE)

> *"SHA is a phishing detection platform with a distributed microservices backend. The API is Flask with 11 Blueprint modules. Heavy scanning work — specifically Playwright headless browser sessions — is offloaded to Celery workers via Redis message queuing to prevent API server memory exhaustion. The ML service is a separate FastAPI microservice using a Scikit-Learn Voting Classifier. Multi-tenancy is enforced at the database query level through organization_id filtering on every SQLAlchemy query. The auth system supports both local bcrypt-hashed passwords and Google OAuth, with Flask-JWT-Extended for stateless API authentication and Flask-Limiter for rate limiting backed by Redis."*

---

## Cybersecurity Interviewer

> *"The system has three notable security engineering decisions. First, SSRF mitigation: before fetching any URL, we resolve its DNS and validate the IP against RFC 1918 private address ranges and the AWS metadata IP 169.254.169.254. We use two custom exceptions — UnsafeURLError and SSRFBlockedError — raised by a safe_get() wrapper that all detection modules call instead of requests.get() directly.*
>
> *Second, model integrity: the ML model .pkl file is verified against a SHA-256 checksum stored in ml_registry.json before loading. Path traversal is blocked by checking that the resolved model path starts with the expected models directory.*
>
> *Third, credential security: passwords are hashed with Flask-Bcrypt. API keys are stored as hashed prefixes — the full key is shown only once at creation and never stored in plaintext. Secrets are loaded from .env files via python-dotenv and gitleaks scans every commit to prevent accidental secret commits. In production, HSTS is enforced via the Strict-Transport-Security header added in the after_request hook."*

---

## ML / Data Science Interviewer

> *"The URL classifier is a Scikit-Learn Random Forest trained on 35,000 samples from PhiUSIIL, PhishTank, and OpenPhish datasets. It uses 20 lexical features including URL length, subdomain count, brand impersonation detection via difflib.SequenceMatcher, suspicious keyword counting, and IP-as-hostname detection.*
>
> *The model is version-controlled via ml_registry.json which stores the artifact reference, SHA-256 checksum, feature schema, and performance metrics. The auto_retrain.py pipeline runs nightly via Celery Beat, fetching fresh data from threat feeds, retraining the model, and only promoting it to production if it beats the current model's accuracy on a held-out test set.*
>
> *For email classification, there is no traditional ML model — we use DistilBERT zero-shot classification via HuggingFace Transformers, which requires no labeled email training data. The analyst feedback loop allows security analysts to flag false positives and confirmed threats through the API, storing corrected labels in SQLite that feed into the next retraining cycle."*

---

## Backend / System Design Interviewer

> *"The system has three interesting design decisions.*
>
> *First, graceful degradation: every external dependency — Redis, VirusTotal, Google Safe Browsing, the ML model, Celery — has an explicit fallback. If Redis is unavailable, Flask-Limiter falls back to in-memory storage. If VirusTotal times out, its risk modifier becomes zero and the scan continues. If the ML model fails to load, heuristic rules take over. The system never crashes on external dependency failure.*
>
> *Second, concurrent threat intelligence: VirusTotal and Google Safe Browsing originally ran sequentially — worst case 15 seconds. I refactored to concurrent.futures.ThreadPoolExecutor(max_workers=2), reducing worst-case to 10 seconds.*
>
> *Third, multi-tenancy isolation: every database model has an organization_id foreign key. Every API query filters by the requesting user's organization_id. Even if you know a scan_id from another organization, the API returns 404 because the organization_id doesn't match. This is enforced at the service layer, not just the route layer."*

---

## Full-Stack Interviewer

> *"The frontend is a Multi-Page Application — 8 separate HTML files using Tailwind CSS and Vanilla JavaScript. Each page independently reads a JWT access token from localStorage and attaches it to every fetch() call as an Authorization Bearer header. On a 401 response, the page attempts a token refresh via /api/auth/refresh before redirecting to login.*
>
> *The backend serves the frontend as static files from Flask's static folder, with a catch-all route returning index.html for client-side routing. In production, gunicorn runs 4 workers, and Flask-SocketIO uses Redis as a message queue so real-time dashboard events broadcast across all worker processes, not just the one that processed the original scan."*
