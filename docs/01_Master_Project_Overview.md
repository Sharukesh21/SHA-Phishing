# 01 — Master Project Overview

## What Is This Project?

The SHA Phishing Detection System is a full-stack cybersecurity platform built to detect phishing attacks in real time. It combines Machine Learning, Threat Intelligence APIs, Dynamic Browser Analysis, and Email NLP into a single unified detection engine.

The system serves three types of users:
- **End users** who paste URLs or emails into a web dashboard.
- **Security analysts** in organizations who use it as a SOC (Security Operations Centre) tool.
- **Everyday browser users** who install the Chrome Extension and get real-time phishing alerts while browsing.

---

## The Problem It Solves

Phishing is the most common attack vector in cybersecurity. Attackers create fake copies of legitimate websites (PayPal, Microsoft, Google) to steal passwords and financial data. Standard blacklists (like browser warnings) only catch URLs that have already been reported — they miss brand-new, zero-day phishing pages.

This system detects threats that have NEVER been seen before by using structural analysis (Machine Learning), live browser rendering (Playwright), and behavioral pattern matching (NLP).

---

## The Four Detection Engines

| Engine | How It Works | Catches |
|---|---|---|
| **ML Model** (Scikit-Learn Random Forest) | Extracts 20 structural features from the URL text | Structurally suspicious URLs (too many hyphens, IP address, brand keywords) |
| **Threat Intelligence** (VirusTotal + Google Safe Browsing) | Queries global security databases | Known bad URLs reported by 70+ antivirus companies |
| **Visual / JS Sandbox** (Playwright headless Chrome) | Actually opens the page, renders JS, intercepts network | Obfuscated malware, JavaScript droppers, credential harvesting forms |
| **NLP Engine** (DistilBERT) | Reads email text for urgency, tone, sender mismatch | Business Email Compromise (fake boss wire transfer scams) |

---

## Architecture Summary

```
User (Browser / Chrome Extension)
    ↓  HTTP POST
Flask API Gateway (Python)
    ↓  SSRF-safe validation
Scanner Service (Orchestrator)
    ├── ThreadPool → ML Engine + Threat Intel (fast, sync)
    └── Celery → Redis → Visual/JS Sandbox (heavy, async)
    ↓
Risk Aggregator → PostgreSQL → Explainability → Response
```

---

## Scale & Scope

- **Backend:** Python / Flask / SQLAlchemy / Celery / Redis
- **ML:** Scikit-Learn / DistilBERT / HuggingFace Transformers
- **Databases:** PostgreSQL (operational) + ClickHouse (analytics)
- **Frontend:** HTML / Tailwind CSS / Vanilla JS (8 pages) + Chrome Extension
- **Infrastructure:** Docker / Kubernetes / Terraform / Prometheus / Grafana
- **Total source files:** ~98
- **Total technologies used:** 59 (verified from requirements.txt)
- **API endpoints:** ~35

---

## Project Status

The project is fully implemented and locally deployable via `docker-compose up`. Every major feature — scanning, incidents, enterprise multi-tenancy, billing, phishing simulation, analyst feedback loop, MLOps pipeline — has working code in the repository. Infrastructure-as-Code (Terraform + Helm) exists for production cloud deployment on AWS EKS.
