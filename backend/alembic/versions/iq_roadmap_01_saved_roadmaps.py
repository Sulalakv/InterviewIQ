"""Add saved preparation roadmaps and study progress.

Revision ID: iq_roadmap_01
Revises: 85a3025ee5ce
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "iq_roadmap_01"
down_revision = '85a3025ee5ce'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "preparation_roadmaps",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("match_id", sa.Integer(), nullable=False),
        sa.Column("interview_id", sa.Integer(), nullable=True),
        sa.Column("include_ai_activities", sa.Boolean(), nullable=False),
        sa.Column("plan_data", postgresql.JSONB(), nullable=False),
        sa.Column("completed_session_ids", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["match_id"], ["job_matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["interview_id"], ["interview_sessions.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_preparation_roadmaps_match_id", "preparation_roadmaps", ["match_id"])
    op.create_index("ix_preparation_roadmaps_interview_id", "preparation_roadmaps", ["interview_id"])


def downgrade():
    # Downgrading intentionally drops saved plans and their progress.
    op.drop_index("ix_preparation_roadmaps_interview_id", table_name="preparation_roadmaps")
    op.drop_index("ix_preparation_roadmaps_match_id", table_name="preparation_roadmaps")
    op.drop_table("preparation_roadmaps")
