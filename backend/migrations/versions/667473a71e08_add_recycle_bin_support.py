
"""Add recycle bin support.

Revision ID: recycle_bin_001
Revises: ba05abf7bd99
"""

from alembic import op
import sqlalchemy as sa


revision = "recycle_bin_001"
down_revision = "ba05abf7bd99"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "files",
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True
        )
    )

    op.create_index(
        "ix_files_deleted_at",
        "files",
        ["deleted_at"],
        unique=False
    )


def downgrade() -> None:
    op.drop_index(
        "ix_files_deleted_at",
        table_name="files"
    )

    op.drop_column("files", "deleted_at")
