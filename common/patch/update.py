from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from common.base.metadata import TypeMetadata
from common.base.file import FileResponse


class FileUpdateRequest(BaseModel):
    """
    Definiert das flache Schema für das Aktualisieren von Datei-Metadaten.
    Erlaubt das Ändern aller Basis-Metadaten PLUS den Dateinamen auf Root-Ebene.
    """

    file_name: Optional[str] = Field(
        default=None,
        description="The original or modified name of the physical file, including its extension.",
    )

    metadata: Optional[TypeMetadata] = Field(
        default=None,
        description="The structured FileMetadata object containing all user-defined business metadata.",
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
        populate_by_name=True,
    )


class FileUpdateResponse(FileResponse):
    """
    Definiert das flache Schema für das Aktualisieren von Datei-Metadaten.
    Erlaubt das Ändern aller Basis-Metadaten PLUS den Dateinamen auf Root-Ebene.
    """

    pass
