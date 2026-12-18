# Backup Runbook

## Overview
This runbook describes how to manually execute, monitor, and verify database backups for the SHA Phishing Detection System. 

Backups are normally scheduled via cron on the host machine to run nightly at `02:00 AM UTC`.

## Prerequisites
- Shell access to the production host.
- The `BACKUP_PASSWORD` environment variable must be set (do not type it into command history).

## 1. Manually Triggering a Backup

1. Securely set the encryption password:
   ```bash
   read -s BACKUP_PASSWORD
   export BACKUP_PASSWORD
   ```
2. Execute the backup script:
   ```bash
   ./scripts/backup.sh
   ```
3. Expected Output:
   ```text
   ============================================================
    Starting Database Backup — 20260930_102030
   ============================================================
   → Creating database dump from container: aegis_db...
     ✔ Dump successful (Size: 1542010 bytes)
   → Encrypting backup...
     ✔ Encryption successful (Size: 1542032 bytes)
   → Verifying integrity & creating manifest...
     ✔ Manifest created: /opt/aegis/backups/archive/aegis_db_20260930_102030.manifest.json
   → Removing plaintext temporary dump...
   → Enforcing retention policy (30 days)...
   SUCCESS: Backup completed securely.
   ```

## 2. Verifying a Backup Manually

If you need to verify that a backup is valid without actually restoring it:

1. Decrypt it to a temporary file:
   ```bash
   openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass "env:BACKUP_PASSWORD" \
     -in archive/aegis_db_20260930_102030.dump.enc \
     -out /tmp/test.dump
   ```
2. Use `pg_restore` to list the contents (this does not restore data, it just reads the table of contents):
   ```bash
   pg_restore -l /tmp/test.dump | head -n 20
   ```
3. Ensure you see tables like `users`, `organizations`, `scans`, etc.
4. **CRITICAL**: Delete the plaintext dump immediately.
   ```bash
   rm /tmp/test.dump
   ```

## 3. Investigating Backup Failures

If the backup script fails, check the following:
- **Disk Space**: `df -h /opt/aegis/backups`. The dump will fail if the disk is full.
- **Container Health**: `docker ps | grep aegis_db`. Ensure the database container is actually running.
- **Password Missing**: If `BACKUP_PASSWORD` is not set, the script will abort immediately.
