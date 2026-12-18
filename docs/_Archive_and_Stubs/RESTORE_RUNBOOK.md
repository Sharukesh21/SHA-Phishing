# Restore Runbook (Disaster Recovery)

## ⚠️ WARNING: DESTRUCTIVE OPERATION
Restoring a database will overwrite the target database. **Never** restore directly into `aegis_db` (production) unless you have explicitly declared a Disaster Recovery scenario and halted the application.

If you are testing a backup, restore it into an isolated temporary database.

## 1. Preparation Checklist

- [ ] Major incident declared (if restoring production).
- [ ] Backup file located (`aegis_db_YYYYMMDD_HHMMSS.dump.enc`).
- [ ] `BACKUP_PASSWORD` obtained from the secret vault.
- [ ] Target database name defined (e.g., `aegis_db` for prod, `aegis_db_test` for validation).
- [ ] Application containers stopped (if restoring production) to prevent concurrent writes:
      `docker compose stop backend celery`

## 2. Executing the Restore

1. Securely set the encryption password:
   ```bash
   read -s BACKUP_PASSWORD
   export BACKUP_PASSWORD
   ```

2. Run the restore script:
   ```bash
   ./scripts/restore.sh /path/to/archive/aegis_db_20260930_102030.dump.enc aegis_db
   ```

3. Expected Output:
   ```text
   ============================================================
    Starting Database Restoration
   ============================================================
   Backup File : /path/to/archive/aegis_db_20260930_102030.dump.enc
   Target DB   : aegis_db
   Container   : aegis_db
   WARNING: This will overwrite data in 'aegis_db' if it exists.
   Are you sure you want to proceed? (y/N) y
   
   → Decrypting backup...
     ✔ Decryption successful.
   → Preparing target database...
   → Restoring database schema and data...
     ✔ Restore completed cleanly.
   → Removing plaintext temporary file...
   SUCCESS: Database restored to 'aegis_db'.
   ```
   *(Note: `pg_restore` occasionally throws warnings about extensions existing. This is normal.)*

## 3. Validating the Restore

Before bringing the application back online, validate the data integrity:

1. Setup the connection string pointing to the newly restored DB:
   ```bash
   export DATABASE_URL="postgresql://aegis_user:aegis_password@localhost:5432/aegis_db"
   ```
2. Run the validation script:
   ```bash
   python scripts/verify_restore.py
   ```
3. Ensure the script outputs `SUCCESS: Database integrity validated.` and reports no missing sequences or orphaned foreign keys.

## 4. Reconnecting the Application

1. Start the application containers:
   ```bash
   docker compose start backend celery
   ```
2. Monitor the logs for crashes:
   ```bash
   docker compose logs -f backend
   ```
3. Perform a manual Smoke Test:
   - Log in to the dashboard.
   - Verify historical incidents are visible.
   - Submit a new scan to ensure sequences are correct (no duplicate key SQL errors).
   - Verify Threat Intel and ML results populate.

## 5. Post-Recovery Cleanup
- Log the recovery operation in the incident management system.
- Securely delete any temporary DBs used for testing.
- If credentials were leaked causing the restore, rotate `SECRET_KEY` and `JWT_SECRET_KEY` immediately.
