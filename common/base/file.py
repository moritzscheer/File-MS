from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from common.base.metadata import TypeMetadata


class FileBase(BaseModel):
    """
    Repräsentiert die vollständigen Systeminformationen einer einzelnen Datei.

    Dieses Schema wird verwendet, wenn Details zu einer spezifischen Datei
    abgerufen werden (GET /files/{file_id}) oder als Einzelelement innerhalb von Listen.
    Es nutzt Komposition, um die Kerndaten der Datei von API-spezifischen Relationen zu trennen.
    """

    file_name: str = Field(
        ...,
        description="The original or modified name of the physical file, including its extension.",
    )

    file_size: int = Field(
        ..., description="The physical size of the stored file in bytes."
    )

    content_type: str = Field(
        ...,
        description="The official MIME type of the file (e.g., 'application/pdf', 'image/png').",
    )

    upload_time: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="The exact system timestamp (in UTC) when the file was processed and saved.",
    )

    modify_time: Optional[datetime] = Field(
        default=None, description="File content modification time on the filesystem."
    )

    access_time: Optional[datetime] = Field(
        default=None, description="Last access time of the physical file."
    )

    metadata: Optional[TypeMetadata] = Field(
        default=None,
        description="The structured FileMetadata object containing all user-defined business metadata.",
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
    )


class FileResponse(FileBase):
    """
    Die Einheitliche Response class für eine Datei
    """

    file_id: str = Field(
        ...,
        description="The unique internal database identifier (UUID or Object UID) of the file entry.",
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
    )
