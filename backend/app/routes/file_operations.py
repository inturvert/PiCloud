
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import StoredFile, Folder
from app.schemas.file_schema import FileRename, FileMove, FileResponse


router = APIRouter(
    prefix="/api/files",
    tags=["File Operations"],
)

DEV_USER_ID = 1


def get_active_file(db: Session, file_id: int) -> StoredFile:
    db_file = db.query(StoredFile).filter(
        StoredFile.id == file_id,
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.deleted_at.is_(None),
    ).first()

    if not db_file:
        raise HTTPException(
            status_code=404,
            detail="File not found",
        )

    return db_file


def validate_file_name(name: str) -> str:
    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Filename cannot be empty",
        )

    if name in (".", "..") or "/" in name or "\\" in name:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename",
        )

    if "\x00" in name:
        raise HTTPException(
            status_code=400,
            detail="Filename contains invalid characters",
        )

    return name


def validate_destination(
    db: Session,
    folder_id: int | None,
):
    if folder_id is None:
        return

    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.owner_id == DEV_USER_ID,
        Folder.deleted_at.is_(None),
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Destination folder not found",
        )


@router.patch(
    "/{file_id}/rename",
    response_model=FileResponse,
)
def rename_file(
    file_id: int,
    payload: FileRename,
    db: Session = Depends(get_db),
):
    db_file = get_active_file(db, file_id)

    name = validate_file_name(payload.name)

    if db_file.name == name:
        return db_file

    db_file.name = name

    try:
        db.commit()
        db.refresh(db_file)
        return db_file

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to rename file",
        )


@router.patch(
    "/{file_id}/move",
    response_model=FileResponse,
)
def move_file(
    file_id: int,
    payload: FileMove,
    db: Session = Depends(get_db),
):
    db_file = get_active_file(db, file_id)

    validate_destination(db, payload.folder_id)

    if db_file.folder_id == payload.folder_id:
        return db_file

    # Only update the database folder reference.
    # The physical storage object remains unchanged.
    db_file.folder_id = payload.folder_id

    try:
        db.commit()
        db.refresh(db_file)
        return db_file

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to move file",
        )
