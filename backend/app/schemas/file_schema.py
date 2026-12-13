
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FileResponse(BaseModel):
    id: int
    name: str
    size: int
    mime_type: str | None
    checksum: str
    folder_id: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FileListResponse(BaseModel):
    total: int
    files: list[FileResponse]


class TrashFileResponse(FileResponse):
    deleted_at: datetime
    expires_at: datetime
    days_remaining: int


class TrashListResponse(BaseModel):
    total: int
    files: list[TrashFileResponse]


class FileRename(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class FileMove(BaseModel):
    folder_id: int | None = None
