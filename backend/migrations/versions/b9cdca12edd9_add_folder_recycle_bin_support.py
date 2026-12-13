"""Add folder recycle bin support.

Revision ID: b9cdca12edd9
Revises: recycle_bin_001
"""

from alembic import op
import sqlalchemy as sa


revision = "b9cdca12edd9"
down_revision = "recycle_bin_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Folder recycle bin support
    op.add_column(
        "folders",
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True
        )
    )

    op.add_column(
        "folders",
        sa.Column(
            "trash_batch_id",
            sa.String(36),
            nullable=True
        )
    )

    # File deletion batch tracking
    op.add_column(
        "files",
        sa.Column(
            "trash_batch_id",
            sa.String(36),
            nullable=True
        )
    )

    # Identify protected default folders
    op.add_column(
        "folders",
        sa.Column(
            "system_key",
            sa.String(50),
            nullable=True
        )
    )

    # Indexes
    op.create_index(
        "ix_folders_deleted_at",
        "folders",
        ["deleted_at"]
    )

    op.create_index(
        "ix_folders_trash_batch_id",
        "folders",
        ["trash_batch_id"]
    )

    op.create_index(
        "ix_files_trash_batch_id",
        "files",
        ["trash_batch_id"]
    )

    op.create_index(
        "ix_folders_system_key",
        "folders",
        ["owner_id", "system_key"],
        unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_folders_system_key", table_name="folders")
    op.drop_index("ix_files_trash_batch_id", table_name="files")
    op.drop_index("ix_folders_trash_batch_id", table_name="folders")
    op.drop_index("ix_folders_deleted_at", table_name="folders")

    op.drop_column("folders", "system_key")
    op.drop_column("files", "trash_batch_id")
    op.drop_column("folders", "trash_batch_id")
    op.drop_column("folders", "deleted_at")
