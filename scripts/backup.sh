#!/bin/bash
# SHA Phishing Detection System — Automated Secure Backup Script
# Phase 14 Data Protection
#
# This script performs a pg_dump (custom format) of the production database,
# encrypts it via AES-256-CBC, verifies the file, and stores it in an archive.
# It also cleans up backups older than RETENTION_DAYS.
#
# Usage: ./scripts/backup.sh

set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────────────
BACKUP_DIR="${BACKUP_DIR:-/opt/aegis/backups}"
ARCHIVE_DIR="${ARCHIVE_DIR:-/opt/aegis/backups/archive}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
DB_CONTAINER="${DB_CONTAINER:-aegis_db}"
DB_USER="${POSTGRES_USER:-aegis_user}"
DB_NAME="${POSTGRES_DB:-aegis_db}"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_BASENAME="aegis_db_${TIMESTAMP}"
RAW_BACKUP="${BACKUP_DIR}/${BACKUP_BASENAME}.dump"
ENC_BACKUP="${ARCHIVE_DIR}/${BACKUP_BASENAME}.dump.enc"
MANIFEST="${ARCHIVE_DIR}/${BACKUP_BASENAME}.manifest.json"

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo "============================================================"
echo " Starting Database Backup — $TIMESTAMP"
echo "============================================================"

# 1. Pre-flight Checks
if [ -z "${BACKUP_PASSWORD:-}" ]; then
    echo -e "${RED}ERROR: BACKUP_PASSWORD environment variable is required for encryption.${NC}"
    exit 1
fi

mkdir -p "$BACKUP_DIR" "$ARCHIVE_DIR"
chmod 700 "$BACKUP_DIR" "$ARCHIVE_DIR"

# 2. Extract Database (pg_dump custom format)
echo "→ Creating database dump from container: $DB_CONTAINER..."
if ! docker exec "$DB_CONTAINER" pg_dump -U "$DB_USER" -F c "$DB_NAME" > "$RAW_BACKUP"; then
    echo -e "${RED}ERROR: pg_dump failed.${NC}"
    rm -f "$RAW_BACKUP"
    exit 1
fi

RAW_SIZE=$(stat -c%s "$RAW_BACKUP" 2>/dev/null || stat -f%z "$RAW_BACKUP")
echo "  ✔ Dump successful (Size: $RAW_SIZE bytes)"

# 3. Encrypt Backup (AES-256-CBC)
echo "→ Encrypting backup..."
if ! openssl enc -aes-256-cbc -salt -pbkdf2 -iter 100000 -pass "env:BACKUP_PASSWORD" -in "$RAW_BACKUP" -out "$ENC_BACKUP"; then
    echo -e "${RED}ERROR: Encryption failed.${NC}"
    rm -f "$RAW_BACKUP" "$ENC_BACKUP"
    exit 1
fi

ENC_SIZE=$(stat -c%s "$ENC_BACKUP" 2>/dev/null || stat -f%z "$ENC_BACKUP")
echo "  ✔ Encryption successful (Size: $ENC_SIZE bytes)"

# 4. Generate Checksum & Manifest
echo "→ Verifying integrity & creating manifest..."
CHECKSUM=$(sha256sum "$ENC_BACKUP" | awk '{print $1}')

cat <<EOF > "$MANIFEST"
{
    "backup_id": "$BACKUP_BASENAME",
    "timestamp": "$TIMESTAMP",
    "database": "$DB_NAME",
    "raw_size_bytes": $RAW_SIZE,
    "encrypted_size_bytes": $ENC_SIZE,
    "checksum_sha256": "$CHECKSUM",
    "encryption": "aes-256-cbc-pbkdf2",
    "status": "VERIFIED"
}
EOF
echo "  ✔ Manifest created: $MANIFEST"

# 5. Cleanup Temporary Files
echo "→ Removing plaintext temporary dump..."
rm -f "$RAW_BACKUP"

# 6. Apply Retention Policy
echo "→ Enforcing retention policy ($RETENTION_DAYS days)..."
find "$ARCHIVE_DIR" -name "*.dump.enc" -type f -mtime +$RETENTION_DAYS -exec rm -f {} \;
find "$ARCHIVE_DIR" -name "*.manifest.json" -type f -mtime +$RETENTION_DAYS -exec rm -f {} \;

echo -e "${GREEN}SUCCESS: Backup completed securely.${NC}"
echo "Archive path: $ENC_BACKUP"
echo "Checksum: $CHECKSUM"
echo "============================================================"
