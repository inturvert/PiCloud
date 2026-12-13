
import logging
from datetime import datetime, timezone, timedelta

from app.database.connection import SessionLocal
from app.database.models import StoredFile, Folder

from app.services.storage_service import (
    get_file_path,
    stage_stored_file_deletion,
    restore_staged_file,
    finalize_staged_file,
)


RETENTION_DAYS = 30

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger("picloud.trash_cleanup")


def stage_files(files):
    """Move physical files into temporary deletion storage."""
    staged_files = []

    for db_file in files:
        file_path = get_file_path(db_file.storage_key)

        if not file_path.is_file():
            logger.warning(
                "Physical file missing: %s",
                db_file.storage_key,
            )
            continue

        staged_path = stage_stored_file_deletion(
            db_file.storage_key
        )

        staged_files.append(
            (db_file.storage_key, staged_path)
        )

    return staged_files


def restore_staged_files(staged_files):
    """Restore staged files after a failed database transaction."""
    restoration_failed = False

    for storage_key, staged_path in reversed(staged_files):
        try:
            restore_staged_file(
                storage_key,
                staged_path,
            )
        except OSError:
            restoration_failed = True
            logger.exception(
                "Could not restore file: %s",
                storage_key,
            )

    if restoration_failed:
        logger.error(
            "Manual storage recovery is required."
        )


def finalize_staged_files(staged_files):
    """Permanently remove staged physical files."""
    cleanup_pending = 0

    for _, staged_path in staged_files:
        try:
            finalize_staged_file(staged_path)
        except OSError:
            cleanup_pending += 1
            logger.exception(
                "Physical cleanup pending: %s",
                staged_path,
            )

    return cleanup_pending


def cleanup_folder_batch(db, batch_id):
    """
    Permanently delete an expired folder batch.

    Independently trashed records are preserved. Their references
    to folders being deleted are detached before those folders
    are removed.
    """
    batch_folders = db.query(Folder).filter(
        Folder.trash_batch_id == batch_id,
        Folder.deleted_at.isnot(None),
    ).all()

    if not batch_folders:
        return 0, 0, 0

    folder_ids = [
        folder.id for folder in batch_folders
    ]

    batch_files = db.query(StoredFile).filter(
        StoredFile.trash_batch_id == batch_id,
        StoredFile.deleted_at.isnot(None),
    ).all()

    staged_files = []

    try:
        staged_files = stage_files(batch_files)

        # Preserve independently trashed folders whose parent
        # belongs to this expired batch.
        external_children = db.query(Folder).filter(
            Folder.parent_id.in_(folder_ids),
            ~Folder.id.in_(folder_ids),
        ).all()

        for child in external_children:
            child.parent_id = None

        # Preserve independently trashed files whose folder
        # belongs to this expired batch.
        external_files = db.query(StoredFile).filter(
            StoredFile.folder_id.in_(folder_ids),
            ~StoredFile.id.in_(
                [item.id for item in batch_files]
            ),
        ).all()

        for db_file in external_files:
            db_file.folder_id = None

        # Break internal folder references before deleting
        # the folder hierarchy.
        for folder in batch_folders:
            folder.parent_id = None

        for db_file in batch_files:
            db.delete(db_file)

        for folder in batch_folders:
            db.delete(folder)

        db.commit()

    except Exception:
        db.rollback()
        restore_staged_files(staged_files)
        raise

    cleanup_pending = finalize_staged_files(staged_files)

    return (
        len(batch_folders),
        len(batch_files),
        cleanup_pending,
    )


def cleanup_expired_file_batch(db, batch_id):
    """Delete an expired file-only deletion batch."""
    files = db.query(StoredFile).filter(
        StoredFile.trash_batch_id == batch_id,
        StoredFile.deleted_at.isnot(None),
    ).all()

    if not files:
        return 0, 0

    staged_files = []

    try:
        staged_files = stage_files(files)

        for db_file in files:
            db.delete(db_file)

        db.commit()

    except Exception:
        db.rollback()
        restore_staged_files(staged_files)
        raise

    cleanup_pending = finalize_staged_files(staged_files)

    return len(files), cleanup_pending


def cleanup_expired_individual_files(db, cutoff_time):
    """Delete legacy individually trashed files without batch IDs."""
    files = db.query(StoredFile).filter(
        StoredFile.deleted_at.isnot(None),
        StoredFile.deleted_at <= cutoff_time,
        StoredFile.trash_batch_id.is_(None),
    ).all()

    if not files:
        return 0, 0

    staged_files = []

    try:
        staged_files = stage_files(files)

        for db_file in files:
            db.delete(db_file)

        db.commit()

    except Exception:
        db.rollback()
        restore_staged_files(staged_files)
        raise

    cleanup_pending = finalize_staged_files(staged_files)

    return len(files), cleanup_pending


def cleanup_expired_items():
    db = SessionLocal()

    total_folders = 0
    total_files = 0
    cleanup_pending = 0

    try:
        cutoff_time = (
            datetime.now(timezone.utc)
            - timedelta(days=RETENTION_DAYS)
        )

        # Find expired folder deletion batches.
        expired_folder_batches = db.query(
            Folder.trash_batch_id
        ).filter(
            Folder.deleted_at.isnot(None),
            Folder.deleted_at <= cutoff_time,
            Folder.trash_batch_id.isnot(None),
        ).distinct().all()

        folder_batch_ids = {
            batch_id for (batch_id,) in expired_folder_batches
        }

        for batch_id in folder_batch_ids:
            folder_count, file_count, pending = (
                cleanup_folder_batch(db, batch_id)
            )

            total_folders += folder_count
            total_files += file_count
            cleanup_pending += pending

            logger.info(
                "Folder batch %s cleaned: %s folders, %s files.",
                batch_id,
                folder_count,
                file_count,
            )

        # Find expired file-only batches.
        expired_file_batches = db.query(
            StoredFile.trash_batch_id
        ).filter(
            StoredFile.deleted_at.isnot(None),
            StoredFile.deleted_at <= cutoff_time,
            StoredFile.trash_batch_id.isnot(None),
        ).distinct().all()

        file_batch_ids = {
            batch_id
            for (batch_id,) in expired_file_batches
            if batch_id not in folder_batch_ids
        }

        for batch_id in file_batch_ids:
            file_count, pending = cleanup_expired_file_batch(
                db,
                batch_id,
            )

            total_files += file_count
            cleanup_pending += pending

        # Handle older individually trashed files.
        individual_count, pending = (
            cleanup_expired_individual_files(
                db,
                cutoff_time,
            )
        )

        total_files += individual_count
        cleanup_pending += pending

        if total_folders == 0 and total_files == 0:
            logger.info("No expired Recycle Bin items found.")
        else:
            logger.info(
                "Cleanup completed: %s folders, %s files deleted. "
                "Physical cleanup pending: %s.",
                total_folders,
                total_files,
                cleanup_pending,
            )

    except Exception:
        logger.exception("Recycle Bin cleanup failed.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    cleanup_expired_items()
