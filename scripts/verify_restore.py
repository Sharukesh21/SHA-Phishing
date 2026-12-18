#!/usr/bin/env python3
"""
SHA Phishing Detection System — Database Recovery Validation Script
Phase 14 Disaster Recovery

This script runs against a restored database to verify:
- Table structures exist.
- Sequences are valid.
- Critical data (Users, Orgs, Scans, Incidents) is present and structurally sound.
- Relationships (Foreign Keys) are intact.

Usage:
    export DATABASE_URL="postgresql://user:pass@localhost:5432/restored_db"
    python scripts/verify_restore.py
"""

import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

GREEN = "\033[92m"
RED = "\033[91m"
RESET = "\033[0m"

def main():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print(f"{RED}ERROR: DATABASE_URL environment variable is required.{RESET}")
        sys.exit(1)

    print("============================================================")
    print(" Validating Restored Database Integrity")
    print("============================================================")
    
    engine = create_engine(db_url)
    errors = 0

    try:
        with engine.connect() as conn:
            # 1. Check Tables Exist
            print("→ Checking critical tables...")
            tables = ['users', 'organizations', 'scans', 'incidents', 'incident_history', 'api_keys']
            
            for table in tables:
                res = conn.execute(text(f"SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = '{table}')")).scalar()
                if not res:
                    print(f"  {RED}✘ Table '{table}' is MISSING!{RESET}")
                    errors += 1
                else:
                    count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
                    print(f"  {GREEN}✔ Table '{table}' found ({count} records){RESET}")

            # 2. Check Sequences (To prevent duplicate key errors after restore)
            print("\n→ Checking sequence alignment...")
            # We assume IDs are sequential integers. We check if the sequence nextval is >= max(id)
            for table in tables:
                try:
                    # Determine sequence name implicitly
                    seq_query = text(f"SELECT pg_get_serial_sequence('{table}', 'id')")
                    seq_name = conn.execute(seq_query).scalar()
                    
                    if seq_name:
                        max_id = conn.execute(text(f"SELECT MAX(id) FROM {table}")).scalar() or 0
                        last_val = conn.execute(text(f"SELECT last_value FROM {seq_name}")).scalar()
                        
                        if last_val < max_id:
                            print(f"  {RED}✘ Sequence '{seq_name}' is out of sync! (last_value={last_val} < max_id={max_id}){RESET}")
                            errors += 1
                        else:
                            print(f"  {GREEN}✔ Sequence '{seq_name}' is synced.{RESET}")
                except Exception as e:
                    # Not all tables use standard serial sequences; skip if not found
                    pass

            # 3. Check Foreign Keys / Orphaned Records
            print("\n→ Checking foreign key integrity...")
            # Check users -> orgs
            orphaned_users = conn.execute(text("SELECT COUNT(*) FROM users WHERE organization_id NOT IN (SELECT id FROM organizations)")).scalar()
            if orphaned_users > 0:
                print(f"  {RED}✘ Found {orphaned_users} orphaned users!{RESET}")
                errors += 1
            else:
                print(f"  {GREEN}✔ User -> Organization relations valid.{RESET}")

            # Check incidents -> orgs
            orphaned_inc = conn.execute(text("SELECT COUNT(*) FROM incidents WHERE organization_id NOT IN (SELECT id FROM organizations)")).scalar()
            if orphaned_inc > 0:
                print(f"  {RED}✘ Found {orphaned_inc} orphaned incidents!{RESET}")
                errors += 1
            else:
                print(f"  {GREEN}✔ Incident -> Organization relations valid.{RESET}")

    except SQLAlchemyError as e:
        print(f"\n{RED}Database connection or execution error:{RESET}")
        print(e)
        sys.exit(1)

    print("============================================================")
    if errors == 0:
        print(f"{GREEN}SUCCESS: Database integrity validated. Ready for production reconnect.{RESET}")
        sys.exit(0)
    else:
        print(f"{RED}FAILURE: {errors} integrity errors found in restored database.{RESET}")
        sys.exit(1)

if __name__ == "__main__":
    main()
