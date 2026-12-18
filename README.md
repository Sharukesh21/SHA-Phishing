# SHA Defend — Enterprise Phishing Intelligence Platform

A production-ready, enterprise-grade phishing detection SaaS platform with a modern layered architecture. 
Featuring real-time URL scanning, Email NLP analysis, a dedicated Browser Extension, and a comprehensive SOC Dashboard powered by advanced Threat Intelligence.

---

## 🏗️ Architecture Overview

The system has been upgraded to a modern decoupled architecture:

```
Internet
   │
   ▼
┌─────────────────────────────────────────────────────┐
│  Docker Network: sha_enterprise_network             │
│                                                     │
│  ┌──────────────────┐    ┌───────────────────────┐  │
│  │ Vite React SPA   │    │  Flask API Backend    │  │
│  │ Port :5173       │◄──►│  Port :5000           │  │
│  └──────────────────┘    └──────────┬────────────┘  │
│                                     │               │
│                                     ▼               │
│  ┌────────────────┐    ┌────────────────────────┐   │
│  │ PostgreSQL 15  │    │ Redis 7 (Cache, Task   │   │
│  │ (Enterprise DB)│    │ Queue, SocketIO)       │   │
│  └────────────────┘    └────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

### Components
1. **Frontend (`apps/web`)**: A premium React + Vite Single Page Application styled with TailwindCSS v4 and Framer Motion. Features a SOC Dashboard, Risk Meters, API Key Management, and Real-Time Notifications.
2. **Browser Extension (`apps/extension`)**: A lightweight HTML/CSS/JS extension injected directly into Chrome/Edge to provide point-of-click defense, synced with the centralized API.
3. **Backend (`backend_legacy`)**: The robust Python/Flask ML engine. Features a layered architecture (Controllers → Services → Repositories), JWT Auth, SocketIO real-time push events, and fallback support for legacy APIs.

---

## 🚀 Quick Start — Enterprise Docker Compose

### Prerequisites
- [Docker Desktop](https://docs.docker.com/desktop/) installed and running
- Node.js 20+ (for local frontend dev)

### 1. Start the Infrastructure
```bash
docker-compose -f docker-compose.enterprise.yml up -d
```
This boots PostgreSQL, Redis, the Flask API backend, and the Celery worker queue in detached mode.

### 2. Start the Frontend Dashboard
```bash
cd apps/web
npm install
npm run dev
```
Open `http://localhost:5173` to access the SHA Defend platform.

---

## 🛠️ Local Development (No Docker)

### Backend Setup
```bash
cd backend_legacy
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt

# Run migrations to build the SaaS tables
flask db upgrade

# Start the API and SocketIO server
python run.py
```

### Frontend Setup
```bash
cd apps/web
npm install
npm run dev
```

---

## 📚 API Reference (Enterprise v1)

### Dashboard & Analytics
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/v1/dashboard/stats` | ✅ JWT | Core telemetry for SOC dashboard |
| GET | `/api/v1/dashboard/timeline` | ✅ JWT | Time-series risk data |
| GET | `/api/v1/dashboard/activity` | ✅ JWT | Recent system activity |

### User Management & Extensions
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/v1/api-keys` | ✅ JWT | List user API keys |
| POST | `/api/v1/api-keys` | ✅ JWT | Generate new API key |
| GET | `/api/v1/notifications`| ✅ JWT | Retrieve SocketIO notifications |
| GET | `/api/extension/config` | ❌ None | Pull real-time extension config thresholds |

### Legacy ML Scanner APIs (Fully Supported)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/scan/url` | ✅ JWT | Submit URL scan |
| POST | `/api/scan/email` | ✅ JWT | Submit email scan |
| GET | `/api/scan/result/<job_id>`| ✅ JWT | Poll for asynchronous scan result |

---

## ⚙️ Environment Variables

### Backend (`backend_legacy/.env`)
| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Enterprise Postgres URL |
| `REDIS_URL` | Redis URL for Caching and SocketIO |
| `SECRET_KEY` | Flask session secret |
| `JWT_SECRET_KEY` | JWT signing key |
| `FRONTEND_URLS` | CORS origins (e.g., `http://localhost:5173`) |
| `VIRUSTOTAL_API_KEY` | Threat Intel Source (optional) |
| `GOOGLE_SAFE_BROWSING_API_KEY`| Threat Intel Source (optional) |

### Frontend (`apps/web/.env`)
| Variable | Description |
|----------|-------------|
| `VITE_API_URL` | Points to the backend (default: `http://localhost:5000`) |

---

## 🧪 Testing

The backend includes a full pytest suite guaranteeing data isolation across tenants and legacy fallback stability.
```bash
cd backend_legacy
python -m pytest ../tests/test_stack.py -v
```
