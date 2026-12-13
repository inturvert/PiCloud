
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.database.models import Folder, StoredFile, User
from app.schemas.folder_schema import (
    FolderCreate,
    FolderRename,
    FolderMove,
    FolderResponse,
    FolderListResponse,
    FolderContentsResponse,
)
from app.schemas.file_schema import FileResponse


router = APIRouter(
    prefix="/api/folders",
    tags=["Folders"],
)

DEV_USER_ID = 1


def validate_folder_name(name: str) -> str:
    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Folder name cannot be empty",
        )

    if name in (".", "..") or "/" in name or "\\" in name:
        raise HTTPException(
            status_code=400,
            detail="Invalid folder name",
        )

    if "\x00" in name:
        raise HTTPException(
            status_code=400,
            detail="Folder name contains invalid characters",
        )

    return name


def get_active_folder(db: Session, folder_id: int) -> Folder:
    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.owner_id == DEV_USER_ID,
        Folder.deleted_at.is_(None),
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Folder not found",
        )

    return folder


def check_duplicate_name(
    db: Session,
    name: str,
    parent_id: int | None,
    exclude_folder_id: int | None = None,
):
    query = db.query(Folder).filter(
        Folder.owner_id == DEV_USER_ID,
        Folder.name == name,
        Folder.deleted_at.is_(None),
    )

    if parent_id is None:
        query = query.filter(Folder.parent_id.is_(None))
    else:
        query = query.filter(Folder.parent_id == parent_id)

    if exclude_folder_id is not None:
        query = query.filter(Folder.id != exclude_folder_id)

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="A folder with this name already exists here",
        )


def get_descendant_ids(db: Session, folder_id: int) -> set[int]:
    """Return all descendant folder IDs, including the supplied folder."""
    descendants = {folder_id}
    pending = [folder_id]

    while pending:
        current_id = pending.pop()

        children = db.query(Folder.id).filter(
            Folder.parent_id == current_id,
            Folder.owner_id == DEV_USER_ID,
            Folder.deleted_at.is_(None),
        ).all()

        for (child_id,) in children:
            if child_id not in descendants:
                descendants.add(child_id)
                pending.append(child_id)

    return descendants


@router.get("/", response_model=FolderListResponse)
def list_folders(
    parent_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Folder).filter(
        Folder.owner_id == DEV_USER_ID,
        Folder.deleted_at.is_(None),
    )

    if parent_id is None:
        query = query.filter(Folder.parent_id.is_(None))
    else:
        get_active_folder(db, parent_id)
        query = query.filter(Folder.parent_id == parent_id)

    folders = query.order_by(Folder.name.asc()).all()

    return {
        "total": len(folders),
        "folders": folders,
    }


@router.post(
    "/",
    response_model=FolderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_folder(
    payload: FolderCreate,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(
        User.id == DEV_USER_ID
    ).first()

    if not user:
        raise HTTPException(
            status_code=500,
            detail="Development user not configured",
        )

    name = validate_folder_name(payload.name)

    if payload.parent_id is not None:
        get_active_folder(db, payload.parent_id)

    check_duplicate_name(
        db,
        name,
        payload.parent_id,
    )

    folder = Folder(
        name=name,
        parent_id=payload.parent_id,
        owner_id=DEV_USER_ID,
    )

    try:
        db.add(folder)
        db.commit()
        db.refresh(folder)
        return folder

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A folder with this name already exists here",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create folder",
        )


@router.get(
    "/{folder_id}",
    response_model=FolderContentsResponse,
)
def open_folder(
    folder_id: int,
    db: Session = Depends(get_db),
):
    folder = get_active_folder(db, folder_id)

    child_folders = db.query(Folder).filter(
        Folder.owner_id == DEV_USER_ID,
        Folder.parent_id == folder_id,
        Folder.deleted_at.is_(None),
    ).order_by(Folder.name.asc()).all()

    files = db.query(StoredFile).filter(
        StoredFile.owner_id == DEV_USER_ID,
        StoredFile.folder_id == folder_id,
        StoredFile.deleted_at.is_(None),
    ).order_by(StoredFile.name.asc()).all()

    return {
        "folder": folder,
        "folders": child_folders,
        "files": files,
    }


@router.patch(
    "/{folder_id}/rename",
    response_model=FolderResponse,
)
def rename_folder(
    folder_id: int,
    payload: FolderRename,
    db: Session = Depends(get_db),
):
    folder = get_active_folder(db, folder_id)

    if folder.system_key is not None:
        raise HTTPException(
            status_code=403,
            detail="Default system folders cannot be renamed",
        )

    name = validate_folder_name(payload.name)

    check_duplicate_name(
        db,
        name,
        folder.parent_id,
        exclude_folder_id=folder.id,
    )

    folder.name = name

    try:
        db.commit()
        db.refresh(folder)
        return folder

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A folder with this name already exists here",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to rename folder",
        )


@router.patch(
    "/{folder_id}/move",
    response_model=FolderResponse,
)
def move_folder(
    folder_id: int,
    payload: FolderMove,
    db: Session = Depends(get_db),
):
    folder = get_active_folder(db, folder_id)

    if folder.system_key is not None:
        raise HTTPException(
            status_code=403,
            detail="Default system folders cannot be moved",
        )

    new_parent_id = payload.parent_id

    if new_parent_id == folder.id:
        raise HTTPException(
            status_code=400,
            detail="A folder cannot be moved inside itself",
        )

    if new_parent_id is not None:
        get_active_folder(db, new_parent_id)

        descendants = get_descendant_ids(db, folder.id)

        if new_parent_id in descendants:
            raise HTTPException(
                status_code=400,
                detail="A folder cannot be moved inside its descendant",
            )

    if new_parent_id == folder.parent_id:
        return folder

    check_duplicate_name(
        db,
        folder.name,
        new_parent_id,
        exclude_folder_id=folder.id,
    )

    folder.parent_id = new_parent_id

    try:
        db.commit()
        db.refresh(folder)
        return folder

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A folder with this name already exists at the destination",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to move folder",
        )
