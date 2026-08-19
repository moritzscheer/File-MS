from typing import Any, List, Optional

from fastapi import Form
from pydantic import BaseModel, Field

from common.base.file import FileBase


class UploadRequest(BaseModel):
    """
    Kapselt die Daten für den Datei-Upload inklusive Metadaten.

    Diese Klasse kombiniert die physische Datei mit ihren zugehörigen Metadaten.
    Achtung.
    """

    file: Any = Field(
        ...,
        description="The active file object directly obtained from st.file_uploader.",
    )

    tags: Optional[List[str]] = Form(
        default_factory=list,
        description="A list of tag strings associated with this file for classification and rapid filtering.",
    )

    title: Optional[str] = Form(
        default=None,
        description="The editable title entered by the user during upload.",
    )

    @property
    def files(self) -> dict:
        filename = getattr(self.file, "name", "file.dat")
        content_type = getattr(self.file, "type", "application/octet-stream")

        return {"file": (filename, self.file, content_type)}

    @property
    def data(self) -> dict:
        data = {"tags": ",".join(self.tags or [])}
        if self.title:
            data["title"] = self.title
        return data


class FileUploadResponse(FileBase):
    """
    .
    """

    file_id: str = Field(description="Die generierte UUID des Dokuments.")
    file_name: str = Field(description="Der Name der Datei.")

    processing_status: str = Field(
        default="pending",
        description="Immer 'pending' nach Upload, da LLM/Embeddings im Hintergrund laufen.",
    )

    detail_url: str = Field(
        description="Der API-Pfad, um in 10 Sekunden den fertigen LLM-Status abzufragen."
    )

    remaining_quota_mb: Optional[float] = Field(
        default=None, description="Verbleibender Speicherplatz des Nutzers."
    )
