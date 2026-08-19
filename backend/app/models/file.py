from __future__ import annotations

from typing import Any, Dict

from bson import ObjectId
from fastapi import File, Form, HTTPException, UploadFile, status
from pydantic import (
    ConfigDict,
    Field,
    ValidationError,
)

from common.base.file import FileBase, FileResponse
from common.post.upload import UploadRequest


class DBFile(FileBase):
    """
    Repräsentiert die vollständigen Systeminformationen einer einzelnen Datei.

    Dieses Schema wird verwendet, wenn Details zu einer spezifischen Datei
    abgerufen werden (GET /files/{file_id}) oder als Einzelelement innerhalb von Listen.
    Es nutzt Komposition, um die Kerndaten der Datei von API-spezifischen Relationen zu trennen.
    """

    file_id: ObjectId = Field(
        alias="_id",
        description="The unique internal database identifier.",
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        extra="ignore",
    )


def validate_upload(
        file: UploadFile = File(
            ...,
            description="Die hochzuladende Datei oder das ZIP-Archiv",
        ),
        tags: str = Form(default=""),
        title: str = Form(default=""),
):
    """
    Einheitliche Validation für den /upload Endpunkt.
    Prüft den Dateityp und validiert das jeweils passende Pydantic-Modell.
    """

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Dateiname fehlt."
        )

    try:
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        clean_title = title.strip() or None
        return UploadRequest(file=file, tags=tag_list, title=clean_title)

    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=e.errors()
        )


def validate_id(v: Any) -> ObjectId:
    """
    Validiert die vom Frontend gesendeten File IDs und gibt ein ObjectId zurück, wenn dieser valide ist.
    """

    if isinstance(v, ObjectId):
        return v

    if v is not None and v != "" and ObjectId.is_valid(v):
        return ObjectId(v)

    raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ungültiges ID-Format.")


def respond(file_db: DBFile):
    try:
        file_data = file_db.model_dump(exclude={"file_id"})
        return FileResponse(file_id=str(file_db.file_id), **file_data)
    except ValidationError:
        return None


def respond_with_validation(data: Dict[str, Any]):
    try:
        file_db = DBFile.model_validate(data)
        return respond(file_db)
    except ValidationError:
        return None
