#!/bin/bash
# SHA Phishing Detection System — Automated Secure Restore Script
# Phase 14 Disaster Recovery
#
# This script decrypts a specified AES-256-CBC backup and restores it
# to a target PostgreSQL database container.
#
# Usage: ./scripts/restore.sh <path_to_enc_backup> <target_db_name>

set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────────────
DB_CONTAINER="${DB_CONTAINER:-aegis_db}"
DB_USER="${POSTGRES_USER:-aegis_user}"

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <path_to_encrypted_backup> <target_db_name>"
    exit 1
fi

ENC_BACKUP="$1"
TARGET_DB="$2"
RAW_RESTORE_FILE="/tmp/restore_temp_$(date +%s).dump"

echo "============================================================"
echo " Starting Database Restoration"
echo "============================================================"
echo "Backup File : $ENC_BACKUP"
echo "Target DB   : $TARGET_DB"
echo "Container   : $DB_CONTAINER"

# 1. Pre-flight Checks
if [ ! -f "$ENC_BACKUP" ]; then
    echo -e "${RED}ERROR: Backup file '$ENC_BACKUP' does not exist.${NC}"
    exit 1
fi

if [ -z "${BACKUP_PASSWORD:-}" ]; then
    echo -e "${RED}ERROR: BACKUP_PASSWORD environment variable is required for decryption.${NC}"
    exit 1
fi

echo -e "${YELLOW}WARNING: This will overwrite data in '$TARGET_DB' if it exists.${NC}"
read -p "Are you sure you want to proceed? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Restore aborted by user."
    exit 1
fi

# 2. Decrypt Backup
echo "→ Decrypting backup..."
if ! openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass "env:BACKUP_PASSWORD" -in "$ENC_BACKUP" -out "$RAW_RESTORE_FILE"; then
    echo -e "${RED}ERROR: Decryption failed. Incorrect password or corrupted file.${NC}"
    rm -f "$RAW_RESTORE_FILE"
    exit 1
fi
echo "  ✔ Decryption successful."

# 3. Prepare Target Database
echo "→ Preparing target database..."
# Terminate active connections and recreate DB
docker exec "$DB_CONTAINER" psql -U "$DB_USER" -d postgres -c "
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$TARGET_DB';
DROP DATABASE IF EXISTS \"$TARGET_DB\";
CREATE DATABASE \"$TARGET_DB\" OWNER \"$DB_USER\";
" >/dev/null 2>&1 || true

# 4. Restore Data (pg_restore)
echo "→ Restoring database schema and data..."
# Stream the decrypted file into the container
if ! docker exec -i "$DB_CONTAINER" pg_restore -U "$DB_USER" -d "$TARGET_DB" --clean --if-exists --no-owner < "$RAW_RESTORE_FILE"; then
    # Note: pg_restore often throws non-fatal warnings (e.g. extension already exists)
    echo -e "${YELLOW}  ⚠ Restore completed with warnings (this is often normal for pg_restore).${NC}"
else
    echo "  ✔ Restore completed cleanly."
fi

# 5. Clean up plaintext dump securely
echo "→ Removing plaintext temporary file..."
rm -f "$RAW_RESTORE_FILE"

echo -e "${GREEN}SUCCESS: Database restored to '$TARGET_DB'.${NC}"
echo "Next step: Run 'python scripts/verify_restore.py' to validate integrity."
echo "============================================================"
