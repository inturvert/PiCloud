
from datetime import datetime, timezone, timedelta
from math import ceil
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Folder, StoredFile

from app.services.storage_service import (
    get_file_path,
    stage_stored_file_deletion,
    restore_staged_file,
    finalize_staged_file,
)


router = APIRouter(
    prefix="/api/folders",
    tags=["Folder Recycle Bin"],
)

DEV_USER_ID = 1
RETENTION_DAYS = 30


def collect_active_subtree(
    db: Session,
    root_id: int,
):
    """
    Collect the root folder and all active descendants.

    Independently trashed folders are deliberately skipped.
    """
    folders = []
    pending = [root_id]
    visited = set()

    while pending:
        current_id = pending.pop()

        if current_id in visited:
            continue

        visited.add(current_id)

        folder = db.query(Folder).filter(
            Folder.id == current_id,
            Folder.owner_id == DEV_USER_ID,
            Folder.deleted_at.is_(None),
        ).first()

        if not folder:
            continue

        folders.append(folder)

        child_ids = db.query(Folder.id).filter(
            Folder.parent_id == current_id,
            Folder.owner_id == DEV_USER_ID,
            Folder.deleted_at.is_(None),
        ).all()

        pending.extend(
            child_id for (child_id,) in child_ids
        )

    return folders


def get_batch_root(
    db: Session,
    folder_id: int,
):
    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.owner_id == DEV_USER_ID,
        Folder.deleted_at.isnot(None),
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Trashed folder not found",
        )

    if not folder.trash_batch_id:
        raise HTTPException(
            status_code=409,
            detail="Folder has no valid deletion batch",
        )

    batch_folders = db.query(Folder).filter(
        Folder.owner_id == DEV_USER_ID,
        Folder.trash_batch_id == folder.trash_batch_id,
    ).all()

    batch_ids = {item.id for item in batch_folders}

    roots = [
        item for item in batch_folders
        if item.parent_id not in batch_ids
    ]

    if len(roots) != 1:
        raise HTTPException(
            status_code=409,
            detail="Folder deletion batch is inconsistent",
        )

    root = roots[0]

    if root.id != folder_id:
        raise HTTPException(
            status_code=400,
            detail="Operate on the root folder of this deletion batch",
        )

    return root, batch_folders


@router.post("/{folder_id}/trash")
def move_folder_to_trash(
    folder_id: int,
    db: Session = Depends(get_db),
):
    root = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.owner_id == DEV_USER_ID,
        Folder.deleted_at.is_(None),
    ).first()

    if not root:
        raise HTTPException(
            status_code=404,
            detail="Folder not found",
        )

    if root.system_key is not None:
        raise HTTPException(
            status_code=403,
            detail="Default system folders cannot be deleted",
        )

    folders = collect_active_subtree(db, root.id)
    folder_ids = [folder.id for folder in folders]

    if not folder_ids:
        raise HTTPException(
            status_code=404,
            detail="No active folder contents found",
        )

    files = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.folder_id.in_(folder_ids),
        StoredFile.deleted_at.is_(None),
    ).all()

    batch_id = str(uuid4())
    deleted_at = datetime.now(timezone.utc)

    try:
        for folder in folders:
            folder.deleted_at = deleted_at
            folder.trash_batch_id = batch_id

        for db_file in files:
            db_file.deleted_at = deleted_at
            db_file.trash_batch_id = batch_id

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to move folder to Recycle Bin",
        )

    return {
        "status": "success",
        "message": "Folder and its active contents moved to Recycle Bin",
        "folder_id": root.id,
        "batch_id": batch_id,
        "folders_moved": len(folders),
        "files_moved": len(files),
        "retention_days": RETENTION_DAYS,
    }


@router.get("/trash")
def list_folder_trash(
    db: Session = Depends(get_db),
):
    trashed_folders = db.query(Folder).filter(
        Folder.owner_id == DEV_USER_ID,
        Folder.deleted_at.isnot(None),
        Folder.trash_batch_id.isnot(None),
    ).order_by(
        Folder.deleted_at.desc()
    ).all()

    batch_map = {}

    for folder in trashed_folders:
        batch_map.setdefault(
            folder.trash_batch_id,
            [],
        ).append(folder)

    now = datetime.now(timezone.utc)
    entries = []

    for batch_id, batch_folders in batch_map.items():
        batch_ids = {folder.id for folder in batch_folders}

        roots = [
            folder for folder in batch_folders
            if folder.parent_id not in batch_ids
        ]

        if len(roots) != 1:
            continue

        root = roots[0]
        deleted_at = root.deleted_at

        if deleted_at.tzinfo is None:
            deleted_at = deleted_at.replace(
                tzinfo=timezone.utc
            )

        expires_at = deleted_at + timedelta(
            days=RETENTION_DAYS
        )

        days_remaining = max(
            0,
            ceil(
                (expires_at - now).total_seconds() / 86400
            ),
        )

        file_count = db.query(StoredFile).filter(
            StoredFile.owner_id == DEV_USER_ID,
            StoredFile.trash_batch_id == batch_id,
            StoredFile.deleted_at.isnot(None),
        ).count()

        entries.append({
            "id": root.id,
            "name": root.name,
            "parent_id": root.parent_id,
            "deleted_at": root.deleted_at,
            "expires_at": expires_at,
            "days_remaining": days_remaining,
            "batch_id": batch_id,
            "folder_count": len(batch_folders),
            "file_count": file_count,
        })

    return {
        "total": len(entries),
        "folders": entries,
    }


@router.post("/{folder_id}/restore")
def restore_folder(
    folder_id: int,
    db: Session = Depends(get_db),
):
    root, batch_folders = get_batch_root(
        db,
        folder_id,
    )

    batch_id = root.trash_batch_id

    batch_folder_ids = {
        folder.id for folder in batch_folders
    }

    # Do not restore beneath a parent that remains deleted
    # in another deletion batch.
    if root.parent_id is not None:
        parent = db.query(Folder).filter(
            Folder.id == root.parent_id,
            Folder.owner_id == DEV_USER_ID,
        ).first()

        if not parent or parent.deleted_at is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "The original parent folder is still deleted. "
                    "Restore that parent first."
                ),
            )

    # Check that restoring the original names will not
    # conflict with active sibling folders.
    for folder in batch_folders:
        duplicate_query = db.query(Folder).filter(
            Folder.owner_id == DEV_USER_ID,
            Folder.parent_id == folder.parent_id
            if folder.parent_id is not None
            else Folder.parent_id.is_(None),
            Folder.name == folder.name,
            Folder.deleted_at.is_(None),
        )

        if duplicate_query.first():
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Cannot restore: an active folder named "
                    f"'{folder.name}' already exists at its original location."
                ),
            )

    batch_files = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.trash_batch_id == batch_id,
        StoredFile.deleted_at.isnot(None),
    ).all()

    try:
        for folder in batch_folders:
            folder.deleted_at = None
            folder.trash_batch_id = None

        for db_file in batch_files:
            db_file.deleted_at = None
            db_file.trash_batch_id = None

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to restore folder deletion batch",
        )

    return {
        "status": "success",
        "message": "Folder hierarchy restored successfully",
        "folder_id": root.id,
        "folders_restored": len(batch_folders),
        "files_restored": len(batch_files),
    }


@router.delete("/{folder_id}/permanent")
def permanently_delete_folder(
    folder_id: int,
    db: Session = Depends(get_db),
):
    root, batch_folders = get_batch_root(
        db,
        folder_id,
    )

    batch_id = root.trash_batch_id

    batch_files = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.trash_batch_id == batch_id,
        StoredFile.deleted_at.isnot(None),
    ).all()

    staged_files = []

    try:
        # Stage physical deletion before modifying the database.
        for db_file in batch_files:
            file_path = get_file_path(
                db_file.storage_key
            )

            if file_path.is_file():
                staged_path = stage_stored_file_deletion(
                    db_file.storage_key
                )

                staged_files.append((
                    db_file.storage_key,
                    staged_path,
                ))

        for db_file in batch_files:
            db.delete(db_file)

        for folder in batch_folders:
            db.delete(folder)

        db.commit()

    except Exception:
        db.rollback()

        restoration_failed = False

        for storage_key, staged_path in reversed(staged_files):
            try:
                restore_staged_file(
                    storage_key,
                    staged_path,
                )
            except OSError:
                restoration_failed = True

        if restoration_failed:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Deletion failed and some files could not "
                    "be restored. Manual storage recovery is required."
                ),
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to permanently delete folder",
        )

    cleanup_pending = 0

    for _, staged_path in staged_files:
        try:
            finalize_staged_file(staged_path)
        except OSError:
            cleanup_pending += 1

    return {
        "status": "success",
        "message": "Folder deletion batch permanently deleted",
        "folder_id": root.id,
        "folders_deleted": len(batch_folders),
        "files_deleted": len(batch_files),
        "cleanup_pending": cleanup_pending,
    }

