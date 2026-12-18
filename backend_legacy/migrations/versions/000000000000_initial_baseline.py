\"\"\"initial_baseline

Revision ID: 000000000000
Revises: 
Create Date: 2024-01-01 00:00:00.000000

\"\"\"
from alembic import op
import sqlalchemy as sa

revision = '000000000000'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # This migration acts as a historical baseline for the original 6 tables.
    # It assumes db.create_all() was originally used.
    pass

def downgrade():
    pass
