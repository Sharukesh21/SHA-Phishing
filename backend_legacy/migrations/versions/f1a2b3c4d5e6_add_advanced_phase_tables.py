"""Add advanced phase tables (threat_graph, browser, sandbox, training, behaviour)

Revision ID: f1a2b3c4d5e6
Revises: 94d250c8a333
Create Date: 2026-12-30 16:15:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = 'f1a2b3c4d5e6'
down_revision = '94d250c8a333'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'threat_indicators',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=False, index=True),
        sa.Column('organization_id', sa.Integer(), nullable=True, index=True),
        sa.Column('indicator_type', sa.String(length=32), nullable=False, index=True),
        sa.Column('value', sa.String(length=512), nullable=False, index=True),
        sa.Column('source', sa.String(length=128), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('first_seen', sa.DateTime(), nullable=False),
        sa.Column('last_seen', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'threat_relationships',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('organization_id', sa.Integer(), nullable=True, index=True),
        sa.Column('source_id', sa.Integer(), sa.ForeignKey('threat_indicators.id'), nullable=False, index=True),
        sa.Column('target_id', sa.Integer(), sa.ForeignKey('threat_indicators.id'), nullable=False, index=True),
        sa.Column('relation_type', sa.String(length=64), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('provenance', sa.String(length=128), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'browser_settings',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=False, unique=True, index=True),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('block_malicious', sa.Boolean(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'browser_reports',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=False, index=True),
        sa.Column('url', sa.String(length=2048), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'sandbox_jobs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=False, index=True),
        sa.Column('organization_id', sa.Integer(), nullable=True, index=True),
        sa.Column('filename', sa.String(length=256), nullable=False),
        sa.Column('sha256', sa.String(length=64), nullable=False, index=True),
        sa.Column('status', sa.String(length=32), nullable=False),
        sa.Column('verdict', sa.String(length=32), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'training_campaigns',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=False, index=True),
        sa.Column('organization_id', sa.Integer(), nullable=True, index=True),
        sa.Column('title', sa.String(length=256), nullable=False),
        sa.Column('module_name', sa.String(length=128), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_table(
        'training_enrolments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('campaign_id', sa.Integer(), sa.ForeignKey('training_campaigns.id'), nullable=False, index=True),
        sa.Column('user_id', sa.Integer(), nullable=False, index=True),
        sa.Column('organization_id', sa.Integer(), nullable=True, index=True),
        sa.Column('completed', sa.Boolean(), nullable=False),
        sa.Column('passed', sa.Boolean(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
    )
    op.create_table(
        'behaviour_baselines',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=False, index=True),
        sa.Column('organization_id', sa.Integer(), nullable=True, index=True),
        sa.Column('metric_name', sa.String(length=64), nullable=False, index=True),
        sa.Column('mean', sa.Float(), nullable=False),
        sa.Column('std', sa.Float(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table('behaviour_baselines')
    op.drop_table('training_enrolments')
    op.drop_table('training_campaigns')
    op.drop_table('sandbox_jobs')
    op.drop_table('browser_reports')
    op.drop_table('browser_settings')
    op.drop_table('threat_relationships')
    op.drop_table('threat_indicators')
