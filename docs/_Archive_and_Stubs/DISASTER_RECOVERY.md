# Disaster Recovery & Data Protection Architecture

## 1. Data Inventory & Classification

Data within the SHA Phishing Detection System is classified into three tiers:

### Tier 1 — Critical (Requires Backup & Restore)
- **PostgreSQL Database**: Contains Users, Organizations, Authentication metadata, Scans, Incidents, Audit Logs, API keys, and Explainability records.
- **Secrets & Keys**: Environment configuration containing database credentials, JWT secrets, and external Threat Intel API keys (stored securely in secret managers or `.env` files off-repo).

### Tier 2 — Important (Rebuildable / Versioned)
- **ML Models**: Pickled `RandomForestClassifier` and configurations in `ml_models/`. Since these are tied to specific code versions and can be retrained from historical data, they are version-controlled alongside the application. They do not require nightly dynamic database backups, but are critical to application startup.
- **Application Configuration**: Stored in source control (`docker-compose.yml`, `nginx.conf`).

### Tier 3 — Ephemeral (Do Not Backup)
- **Redis Cache & Broker State**: Used for Celery task queuing and temporary Threat-Intel response caching (e.g., VT, GSB lookups). Rate limiting and session caches are rebuilt dynamically. Backing up Redis would cause unnecessary synchronization issues.

## 2. Recovery Objectives

- **RPO (Recovery Point Objective)**: **24 Hours**. Database backups run nightly. In the event of total loss, up to 24 hours of newly submitted scans and newly modified incidents may be lost.
- **RTO (Recovery Time Objective)**: **4 Hours**. Includes spinning up replacement infrastructure, restoring the PostgreSQL volume, executing validation scripts, and restarting application containers.

## 3. Backup Architecture

Backups are executed securely against the primary PostgreSQL container (`aegis_db`).

1. **Extraction**: Uses `pg_dump -Fc` (custom format) to allow selective restoration and high compression.
2. **Encryption**: Output is piped immediately into `openssl enc -aes-256-cbc`. Plaintext dumps are never persisted on disk.
3. **Storage**: The encrypted dump and a JSON manifest (containing size and SHA256 checksum) are stored in an archive directory intended to be mapped to an off-site volume (e.g., AWS S3, Azure Blob).
4. **Retention**: Nightly backups are kept for **30 Days**. Older backups are automatically pruned by the backup script.

## 4. Disaster Scenarios & Recovery Strategies

### Scenario A: Application Container Crash (Class A/B)
- **Detection**: Healthcheck failure in CI/CD or production metrics.
- **Recovery**: Docker swarm / compose automatically restarts the container.
- **Data Loss**: 0.

### Scenario B: Redis / Worker Failure (Class C/D)
- **Detection**: Tasks queue up; cache hits drop to 0.
- **Recovery**: Restart Redis container. Celery tasks are idempotent and will retry. Cached intel is simply re-fetched from external providers.
- **Data Loss**: 0.

### Scenario C: Database Corruption or Data Deletion (Class E/F)
- **Detection**: Missing records, application SQL errors, or user reports.
- **Recovery**:
  1. Determine the exact time of corruption.
  2. Stop the application to prevent further writes.
  3. Spin up an isolated PostgreSQL container.
  4. Run `restore.sh` to decrypt and inject the most recent good backup.
  5. Run `verify_restore.py` to assert sequence alignment and relational integrity.
  6. Re-point application to the restored database.
- **Data Loss**: Up to 24 hours (RPO limit).

### Scenario D: Total Host/Infrastructure Loss (Class H/I)
- **Detection**: Host unresponsive.
- **Recovery**:
  1. Provision new host.
  2. Clone repository from GitHub (Phase 13 CI/CD guarantees `master` is a known-good deployable state).
  3. Inject secrets securely from vault.
  4. Download the latest encrypted backup from off-site storage.
  5. Execute `restore.sh`.
  6. Launch stack via `docker compose up -d`.
- **Data Loss**: Up to 24 hours.

## 5. Security & Access Control

- **Backup Access**: The `BACKUP_PASSWORD` is known only to the CI/CD platform and Tier 3 infrastructure admins. It is never logged.
- **Restore Authorization**: Restores are highly destructive. They must be executed manually by an authorized DBA or Infrastructure Lead. Restoring directly over an active production database without prior isolation testing is strictly prohibited.
- **Tenant Isolation**: Following a restore, `verify_restore.py` explicitly tests for orphaned users/incidents to guarantee tenant data does not bleed across organizational boundaries due to incomplete schema restoration.

## 6. Testing & Validation

A backup is completely invalid if it cannot be restored.
- The `restore.sh` script executes a clean drop/recreate of the target database, streams the decrypted content via `pg_restore`, and immediately cleans temporary files.
- `verify_restore.py` connects to the restored instance via SQLAlchemy and asserts:
  - Critical tables exist and are populated.
  - PostgreSQL Sequences (`nextval`) are correctly synchronized with the highest `id` in tables (preventing duplicate key errors on new inserts).
  - No foreign key violations (orphaned records) exist.
