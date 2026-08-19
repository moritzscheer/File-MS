from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from common.base.file import FileResponse


class FileListRequest(BaseModel):
    """
    Fasst alle Such- und Filterparameter für Dateiabfragen zusammen.

    Diese Datenklasse bündelt die Query-Parameter für den Such-Endpunkt,
    um gezielt nach Dateinamen, Typen, Erstellungsdatum oder Tags zu filtern.
    """

    page: int = Field(1, ge=1, description="The page number to retrieve (starts at 1).")

    per_page: int = Field(
        10, ge=1, le=100, description="The number of file entries to return per page."
    )

    file_id: Optional[str] = Field(
        default=None,
        description="The unique internal database identifier (UUID or Object ID) of the file entry.",
    )

    query: Optional[str] = Field(
        default=None,
        description="The User's search text to retrieve information from.",
        json_schema_extra={
            "example": "Show me all related Files to the document.pdf file."
        },
    )

    content_type: Optional[str] = Field(
        default=None,
        description="The output File Format.",
    )

    created_after: Optional[str] = Field(
        default=None, description="Filter for files created after a specific date."
    )

    tags: Optional[str] = Field(default=None, description="Filter by tags.")

    # Property für die Request Bibliothek

    @property
    def params(self) -> dict:
        """Maps exactly to requests.get(..., params=...)"""
        return self.model_dump(exclude_none=True)

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        populate_by_name=True,
        alias_generator=None,
    )


class FileListResponse(BaseModel):
    """
    Kapselt die Ergebnisse einer gezielten Dateisuche.

    Dieses Schema wird vom Such-Endpunkt zurückgegeben und enthält alle
    Dateien, die auf die übergebenen Suchkriterien (Vektorsuche, Tags, Metadaten) zutreffen.
    """

    page: Optional[int] = Field(
        default=1, ge=1, description="The currently processed and returned page number."
    )

    pages: Optional[int] = Field(
        default=0,
        ge=0,
        description="The total number of available pages (calculated by the server).",
    )

    total: int = Field(
        default=0,
        ge=0,
        description="The absolute total number of files matching the criteria in the database.",
    )

    per_page: Optional[int] = Field(
        default=10,
        ge=1,
        description="The maximum number of results allowed on a single page.",
    )

    files: List[FileResponse] = Field(
        default_factory=list, description="The list of matching file objects."
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(extra="ignore")
