
from sqlalchemy import (
    Column,
    Integer,
    String,
    BigInteger,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Index,
    func,
)

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    username = Column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )

    password_hash = Column(
        String(255),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Folder(Base):
    __tablename__ = "folders"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(
        String(255),
        nullable=False,
    )

    parent_id = Column(
        Integer,
        ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True,
    )

    owner_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Recycle Bin support
    deleted_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    trash_batch_id = Column(
        String(36),
        nullable=True,
    )

    # Identifies protected default folders
    system_key = Column(
        String(50),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "parent_id",
            "name",
            name="uq_folder_owner_parent_name",
        ),
        Index("ix_folders_deleted_at", "deleted_at"),
        Index("ix_folders_trash_batch_id", "trash_batch_id"),
        Index(
            "ix_folders_system_key",
            "owner_id",
            "system_key",
            unique=True,
        ),
    )


class StoredFile(Base):
    __tablename__ = "files"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(
        String(255),
        nullable=False,
    )

    storage_key = Column(
        String(255),
        unique=True,
        nullable=False,
    )

    size = Column(
        BigInteger,
        nullable=False,
    )

    mime_type = Column(
        String(255),
        nullable=True,
    )

    checksum = Column(
        String(64),
        nullable=False,
    )

    folder_id = Column(
        Integer,
        ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True,
    )

    owner_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Recycle Bin support
    deleted_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    trash_batch_id = Column(
        String(36),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "size >= 0",
            name="ck_file_size_nonnegative",
        ),
        Index("ix_files_owner_id", "owner_id"),
        Index("ix_files_folder_id", "folder_id"),
        Index("ix_files_deleted_at", "deleted_at"),
        Index("ix_files_trash_batch_id", "trash_batch_id"),
    )
