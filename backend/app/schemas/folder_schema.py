
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.file_schema import FileResponse


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    parent_id: int | None = None


class FolderRename(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class FolderMove(BaseModel):
    parent_id: int | None = None


class FolderResponse(BaseModel):
    id: int
    name: str
    parent_id: int | None
    owner_id: int
    system_key: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FolderListResponse(BaseModel):
    total: int
    folders: list[FolderResponse]


class FolderContentsResponse(BaseModel):
    folder: FolderResponse
    folders: list[FolderResponse]
    files: list[FileResponse]
