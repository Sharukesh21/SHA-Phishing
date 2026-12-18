# Final Architecture Map

## Conceptual Architecture Flow

```mermaid
graph TD
    User([User / Browser Extension]) --> |HTTPS / JWT| Proxy[NGINX Reverse Proxy]
    
    Proxy --> Frontend[Frontend HTML/JS/CSS]
    Proxy --> Backend[Flask Backend API]

    subgraph "Application Tier"
        Backend --> |Auth/RBAC| SecScan[Secure HTTP Scanner]
        SecScan --> Core[Phishing Detection Core]
        
        Core --> ML[Local RandomForest Model]
        Core --> Heuristics[URL/HTML Heuristics]
        Core --> ThreatIntel[External Threat Intel APIs]
        
        Core --> RiskCalc[Risk & Explanation Engine]
    end

    subgraph "Data Tier"
        Backend --> |SQLAlchemy| Postgres[(PostgreSQL)]
        Backend --> |Broker/Cache| Redis[(Redis)]
        Redis --> Celery[Celery Background Workers]
        Celery --> ThreatIntel
        Celery --> Postgres
    end

    subgraph "Operations Tier"
        Postgres --> Backup[Secure AES-256 Backup Script]
        Backup --> Offsite[Off-site Storage Volume]
        Backend --> Metrics[Prometheus Metrics Endpoint]
    end
```

## Production Boundaries

1.  **Frontend**: Static assets, strictly enforcing CSP.
2.  **API**: Protected by JWT, Rate-limited at the memory/Redis layer, strictly validating JSON inputs.
3.  **Scanner**: The Secure HTTP Client strictly drops SSRF vectors (loopback, private IPs), enforces timeouts, and caps response payload sizes.
4.  **Database**: Strict relational schema with foreign key constraints guaranteeing Tenant Isolation.
5.  **Workers**: Idempotent Celery workers handle background scanning and incident state transitions asynchronously to prevent API blocking.
