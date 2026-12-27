"""Add sent_at, case_number and cover_name

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("communications", sa.Column("sent_at", sa.DateTime(timezone=True)))
    op.add_column("communications", sa.Column("case_number", sa.String(length=20)))
    op.add_column("image_records", sa.Column("cover_name", sa.String(length=255)))
    # Before this change, every message was sent as soon as it was created.
    op.execute("UPDATE communications SET sent_at = created_at")


def downgrade() -> None:
    op.drop_column("image_records", "cover_name")
    op.drop_column("communications", "case_number")
    op.drop_column("communications", "sent_at")
