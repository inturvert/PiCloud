
from datetime import datetime, timezone, timedelta
from math import ceil

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    Depends,
    HTTPException,
    status
)

from fastapi.responses import FileResponse as DownloadResponse
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import StoredFile, Folder, User

from app.schemas.file_schema import (
    FileResponse,
    FileListResponse,
    TrashFileResponse,
    TrashListResponse
)

from app.services.storage_service import (
    store_file,
    delete_stored_file,
    get_file_path,
    stage_stored_file_deletion,
    restore_staged_file,
    finalize_staged_file
)

from app.services.scanner import scan_storage


router = APIRouter(
    prefix="/api/files",
    tags=["Files"]
)


DEV_USER_ID = 1
TRASH_RETENTION_DAYS = 30


def get_owned_file(db: Session, file_id: int):
    return db.query(StoredFile).filter(
        StoredFile.id == file_id,
        StoredFile.owner_id == DEV_USER_ID
    ).first()


def permanently_delete_records(db: Session, files: list[StoredFile]):
    """
    Stage physical files, delete database records, then
    permanently remove staged files after the DB commit.
    """

    staged_files = []
    cleanup_pending = 0

    try:
        for db_file in files:
            file_path = get_file_path(db_file.storage_key)

            if file_path.is_file():
                staged_path = stage_stored_file_deletion(
                    db_file.storage_key
                )

                staged_files.append(
                    (db_file.storage_key, staged_path)
                )

            db.delete(db_file)

        db.commit()

    except Exception:
        db.rollback()

        restoration_failed = False

        for storage_key, staged_path in reversed(staged_files):
            try:
                restore_staged_file(storage_key, staged_path)
            except OSError:
                restoration_failed = True

        if restoration_failed:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Database deletion failed and at least one "
                    "file could not be restored. Check storage."
                )
            )

        raise HTTPException(
            status_code=500,
            detail="Permanent deletion failed"
        )

    for _, staged_path in staged_files:
        try:
            finalize_staged_file(staged_path)
        except OSError:
            cleanup_pending += 1

    return cleanup_pending


@router.post(
    "/upload",
    response_model=FileResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_file(
    file: UploadFile = File(...),
    folder_id: int | None = Form(None),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.id == DEV_USER_ID
    ).first()

    if not user:
        await file.close()

        raise HTTPException(
            status_code=500,
            detail="Development user not configured"
        )

    if folder_id is not None:
        folder = db.query(Folder).filter(
            Folder.id == folder_id,
            Folder.owner_id == DEV_USER_ID
        ).first()

        if not folder:
            await file.close()

            raise HTTPException(
                status_code=404,
                detail="Folder not found"
            )

    stored = None

    try:
        stored = await store_file(file)

        db_file = StoredFile(
            name=stored["name"],
            storage_key=stored["storage_key"],
            size=stored["size"],
            mime_type=stored["mime_type"],
            checksum=stored["checksum"],
            folder_id=folder_id,
            owner_id=DEV_USER_ID
        )

        db.add(db_file)
        db.commit()
        db.refresh(db_file)

        return db_file

    except ValueError as error:
        db.rollback()

        if stored:
            delete_stored_file(stored["storage_key"])

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        db.rollback()

        if stored:
            try:
                delete_stored_file(stored["storage_key"])
            except OSError:
                pass

        raise HTTPException(
            status_code=500,
            detail="File upload failed"
        )


@router.get("/", response_model=FileListResponse)
def list_files(
    folder_id: int | None = None,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.id == DEV_USER_ID
    ).first()

    if not user:
        raise HTTPException(
            status_code=500,
            detail="Development user not configured"
        )

    query = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.deleted_at.is_(None)
    )

    if folder_id is None:
        query = query.filter(
            StoredFile.folder_id.is_(None)
        )

    else:
        folder = db.query(Folder).filter(
            Folder.id == folder_id,
            Folder.owner_id == DEV_USER_ID
        ).first()

        if not folder:
            raise HTTPException(
                status_code=404,
                detail="Folder not found"
            )

        query = query.filter(
            StoredFile.folder_id == folder_id
        )

    files = query.order_by(
        StoredFile.created_at.desc()
    ).all()

    return {
        "total": len(files),
        "files": files
    }


@router.get("/trash", response_model=TrashListResponse)
def list_trash(db: Session = Depends(get_db)):
    files = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.deleted_at.isnot(None)
    ).order_by(
        StoredFile.deleted_at.desc()
    ).all()

    now = datetime.now(timezone.utc)

    trash_files = []

    for db_file in files:
        deleted_at = db_file.deleted_at

        if deleted_at.tzinfo is None:
            deleted_at = deleted_at.replace(tzinfo=timezone.utc)

        expires_at = deleted_at + timedelta(
            days=TRASH_RETENTION_DAYS
        )

        seconds_remaining = (
            expires_at - now
        ).total_seconds()

        days_remaining = max(
            0,
            ceil(seconds_remaining / 86400)
        )

        trash_files.append({
            "id": db_file.id,
            "name": db_file.name,
            "size": db_file.size,
            "mime_type": db_file.mime_type,
            "checksum": db_file.checksum,
            "folder_id": db_file.folder_id,
            "created_at": db_file.created_at,
            "deleted_at": db_file.deleted_at,
            "expires_at": expires_at,
            "days_remaining": days_remaining
        })

    return {
        "total": len(trash_files),
        "files": trash_files
    }


@router.post("/{file_id}/trash")
def move_to_trash(
    file_id: int,
    db: Session = Depends(get_db)
):
    db_file = get_owned_file(db, file_id)

    if not db_file or db_file.deleted_at is not None:
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    db_file.deleted_at = datetime.now(timezone.utc)

    try:
        db.commit()
    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to move file to Recycle Bin"
        )

    return {
        "status": "success",
        "message": "File moved to Recycle Bin",
        "file_id": file_id
    }


@router.post("/{file_id}/restore")
def restore_file(
    file_id: int,
    db: Session = Depends(get_db)
):
    db_file = get_owned_file(db, file_id)

    if not db_file or db_file.deleted_at is None:
        raise HTTPException(
            status_code=404,
            detail="Trashed file not found"
        )

    db_file.deleted_at = None

    try:
        db.commit()
    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to restore file"
        )

    return {
        "status": "success",
        "message": "File restored successfully",
        "file_id": file_id
    }


@router.delete("/{file_id}/permanent")
def permanently_delete_file(
    file_id: int,
    db: Session = Depends(get_db)
):
    db_file = get_owned_file(db, file_id)

    if not db_file:
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    cleanup_pending = permanently_delete_records(
        db,
        [db_file]
    )

    return {
        "status": "success",
        "message": "File permanently deleted",
        "file_id": file_id,
        "cleanup_pending": cleanup_pending
    }


@router.delete("/trash")
def empty_trash(db: Session = Depends(get_db)):
    trashed_files = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.deleted_at.isnot(None)
    ).all()

    if not trashed_files:
        return {
            "status": "success",
            "message": "Recycle Bin is already empty",
            "deleted_count": 0
        }

    deleted_count = len(trashed_files)

    cleanup_pending = permanently_delete_records(
        db,
        trashed_files
    )

    return {
        "status": "success",
        "message": "Recycle Bin emptied successfully",
        "deleted_count": deleted_count,
        "cleanup_pending": cleanup_pending
    }


@router.post("/scan")
def scan_files(db: Session = Depends(get_db)):
    try:
        result = scan_storage(db)

        return {
            "status": "success",
            "message": "Storage scan completed",
            **result
        }

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Storage scan failed"
        )


@router.get("/{file_id}/download")
def download_file(
    file_id: int,
    db: Session = Depends(get_db)
):
    db_file = db.query(StoredFile).filter(
        StoredFile.id == file_id,
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.deleted_at.is_(None)
    ).first()

    if not db_file:
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )

    try:
        file_path = get_file_path(db_file.storage_key)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid storage location"
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Physical file not found"
        )

    return DownloadResponse(
        path=file_path,
        filename=db_file.name,
        media_type=db_file.mime_type or "application/octet-stream"
    )
