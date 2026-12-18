import os
import glob

# 1. Clean up the STUB files (removing what isn't actually in the project)
docs_dir = r"c:\Users\kesh5\Downloads\projects\phishing\docs"
stubs = glob.glob(os.path.join(docs_dir, "*STUB*.md"))
for stub in stubs:
    try:
        os.remove(stub)
    except Exception as e:
        print(f"Failed to remove {stub}: {e}")

# 2. Generate the SINGLE, EXHAUSTIVE master file
master_file_path = r"c:\Users\kesh5\Downloads\projects\phishing\COMPLETE_SHA_PROJECT_PORTFOLIO.md"

master_content = """# 🛡️ THE COMPLETE SHA PHISHING DETECTION SYSTEM
**Full Lifecycle, Architecture, and Interview Defense Master Document**

This single document contains *only* what was actually built in the SHA Phishing Detection System. It covers the evolution from scratch to V2.0, the complete architecture, the detection engines, and the placement interview defense.

---

## PART 1: THE JOURNEY (FROM SCRATCH TO V2.0)

### How It Started (Version 1.0)
The project began as an initiative to solve the problem of zero-day phishing. Traditional blacklists fail to catch newly registered domains.
*   **The MVP:** We started by building a basic Machine Learning script using Scikit-Learn. It extracted URL features (length, entropy) and classified them using a Random Forest model. 
*   **The First Backend:** This model was wrapped in a simple Flask API connected to a SQLite database. 

### Why It Evolved (Version 1.5)
*   **The Problem:** ML alone had too many false positives. Furthermore, attackers started using visual obfuscation (making a site look like PayPal, but hiding the HTML).
*   **The Solution:** We added "Defense in Depth." We integrated Threat Intelligence (VirusTotal) and built a DOM scraping engine to physically look at the HTML structure of the page.

### Enterprise Hardening (Version 2.0)
*   **The Problem:** Scraping websites and loading headless browsers caused massive memory spikes. If 10 users scanned a URL at once, the Flask API crashed (OOM - Out of Memory).
*   **The Solution:** We decoupled the architecture. We introduced **Celery** and **Redis** to offload heavy scanning (Playwright JS Sandbox and Visual pHash) to background workers. We also added an automated DataOps pipeline to retrain the ML model at night, and we migrated from SQLite to **PostgreSQL** for relational data integrity.

---

## PART 2: COMPLETE SYSTEM ARCHITECTURE

The current system relies on a Flask API Gateway, PostgreSQL for storage, Redis as a message broker, and Celery for asynchronous processing.

### The Request Flow
1.  **User Input:** User submits a URL via the Web Dashboard or Chrome Extension.
2.  **Security Validation (SSRF):** Before fetching the URL, the API resolves the domain's DNS. If the IP points to an internal network (e.g., `127.0.0.1` or AWS `169.254.169.254`), it blocks the request to prevent Server-Side Request Forgery (SSRF).
3.  **Task Delegation:** The API writes a job to Redis. 
4.  **Async Processing:** 
    *   The **Default Celery Worker** handles fast tasks: ML Inference, Threat Intel API calls, and Email NLP.
    *   The **Heavy Celery Worker (`sha.visual`)** handles the Playwright headless browser to take screenshots and execute JavaScript. This worker is restricted by a `Semaphore(3)` to prevent memory crashes.
5.  **Aggregation:** The scores from all engines are weighted, combined into a final Risk Score (0-100), and persisted to PostgreSQL.
6.  **Response:** The user views the result and the "Explainable AI" breakdown.

---

## PART 3: THE 4 CORE DETECTION ENGINES

Instead of relying on one method, the system uses 4 concurrent engines:

### 1. The Machine Learning Engine
*   **How it works:** Extracts 20 lexical features (e.g., `count_dots`, `has_ip`, `brand_impersonation`) and scores them via a Calibrated Voting Classifier (Random Forest + Gradient Boosting).
*   **DataOps:** `auto_retrain.py` periodically fetches new samples from `threat_feed_ingester.py` to retrain the model overnight, promoting it only if accuracy improves.

### 2. The Dynamic JavaScript Sandbox
*   **How it works:** Uses Playwright to load the URL in a real, isolated browser.
*   **Why it exists:** Hackers use obfuscated JS (`eval(atob(...))`) to hide malicious code from simple HTML scrapers. Playwright executes the code and intercepts network requests to catch malware droppers and credential harvesting.

### 3. Visual Brand Spoofing (Computer Vision)
*   **How it works:** Takes a screenshot of the rendered DOM and computes a Perceptual Hash (pHash). It compares this hash to known brand templates (e.g., Microsoft, PayPal). 
*   **Why it exists:** If an attacker hosts a perfect visual replica of PayPal on a completely clean, newly registered domain, ML and Threat Intel will mark it as "Safe". Computer vision catches the visual theft.

### 4. Deep Email Analysis (NLP & Cryptography)
*   **How it works:** Uses `DistilBERT` (Zero-shot NLP) to detect urgency language and wire-transfer requests. It also parses `.eml` headers to validate SPF, DKIM, and DMARC cryptographic signatures.
*   **Why it exists:** To detect Business Email Compromise (BEC) emails that contain no malicious links but ask for money directly.

---

## PART 4: INTERVIEW DEFENSE & Q&A

This section prepares you to defend the actual architectural decisions made in this specific project.

### Q: Why use Celery and Redis instead of standard Python threading?
**Answer:** Python's Global Interpreter Lock (GIL) limits true parallelism, but more importantly, launching Chromium via Playwright takes ~200MB+ of RAM. If I used `ThreadPoolExecutor` on the Flask API, a spike in requests would crash the server (OOM kill). Celery physically decouples this workload to a separate worker machine.

### Q: I see you used a `Semaphore(3)` in `visual_scan_task.py`. Why?
**Answer:** The Celery queue handles asynchronous tasks, but a worker node only has so much RAM. The `threading.Semaphore(3)` ensures that even if Celery pulls 10 jobs from the queue, a maximum of 3 Playwright browser instances will execute simultaneously on that worker, keeping memory usage strictly bounded.

### Q: What is SSRF and how did you prevent it?
**Answer:** Server-Side Request Forgery is when an attacker forces your server to fetch an internal IP. I prevented it in `secure_http.py` by resolving the domain's DNS *before* making the HTTP request. If the resolved IP falls within private IP subnets (e.g., `10.0.0.0/8`), I raise an `SSRFBlockedError`.

### Q: How does the application handle a scenario where Redis is down?
**Answer:** The API implements a graceful fallback. In `api/scanner.py`, it pings Redis (`_celery_available()`). If Redis times out, it bypasses the Celery `delay()` call and runs the scan synchronously. This ensures the user still gets a result, albeit without the decoupled scaling benefits.

### Q: Why did you choose a Random Forest / Gradient Boosting ensemble over a Neural Network?
**Answer:** Deep Learning is great for unstructured data like images. However, for URL analysis, I was extracting tabular, mathematical features (URL length, entropy, counts of special characters). Tree-based ensemble models statistically outperform Neural Networks on tabular data, train exponentially faster, and are much easier to explain to users via feature importance.

### Q: How does your email scanner actually know an email is fake?
**Answer:** It looks at two things. First, the cryptography: it parses the raw `.eml` headers to verify the SPF and DKIM RSA signatures. If those fail, the sender is spoofed. Second, it uses Natural Language Processing to read the body and look for Business Email Compromise patterns, like extreme urgency or requests for wire transfers.
"""

with open(master_file_path, "w", encoding="utf-8") as f:
    f.write(master_content)

print(f"Cleanup complete. Master document generated at: {master_file_path}")
