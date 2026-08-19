import asyncio
import zipfile
from datetime import datetime, timezone
from logging import Logger
from pathlib import Path
from typing import Any, List, Optional

from bson import ObjectId
from fastapi import BackgroundTasks, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from gridfs import errors
from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorGridFSBucket
from pymongo import ReturnDocument

from app.models.file import DBFile, respond, respond_with_validation, validate_id
from app.services.metadata_service import MetadataService
from app.services.ocr_service import OcrService
from app.services.search_service import SearchService
from app.services.tag_service import TagService
from common.base.file import FileResponse
from common.base.types import get_content_type, is_zip, SUPPORTED_FILE_EXTENSIONS
from common.get.list import FileListResponse
from common.patch.update import FileUpdateRequest


class FileService:

    def __init__(
            self,
            logger: Logger,
            gridfs: AsyncIOMotorGridFSBucket,
            file_collection: AsyncIOMotorCollection,
            context_collection: AsyncIOMotorCollection,
            metadata_service: MetadataService,
            search_service: SearchService,
            ocr_service: OcrService,
            tag_service: TagService,
    ):
        """
        Initialisiert den Service mit Datenbank-Verbindungen und Kern-Komponenten.
        """

        self.logger = logger
        self.gridfs = gridfs
        self.file_collection = file_collection
        self.context_collection = context_collection
        self.metadata_service = metadata_service
        self.search_service = search_service
        self.ocr_service = ocr_service
        self.tag_service = tag_service

    async def process_file(
            self,
            background_tasks: BackgroundTasks,
            file: UploadFile,
            tags: Optional[List[str]] = None,
            title: Optional[str] = None,
    ) -> Optional[FileResponse | FileListResponse]:
        """
        Verarbeitet eine einzelne Datei aus einem HTTP-Upload.

        Ermittelt, falls nötig den Kontent-Type und übergibt den zugrundeliegenden
        Dateistrom an die zentrale Verarbeitungs-Pipeline.
        """

        if not file.filename:
            self.logger.error("Upload Fehler: Dateiname ist nicht vorhanden.")
            return None

        content_type = get_content_type(file.filename)

        if content_type is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Kontent Typ wird nicht Supported",
            )

        self.logger.info(f"{file.filename} - Datei Upload gestartet.")

        if is_zip(content_type):
            return await self.process_zip(
                background_tasks,
                file,
                tags,
            )
        else:
            return await self.process_file_stream(
                background_tasks,
                file.file,
                file.filename,
                content_type,
                tags,
                title,
            )

    async def process_file_stream(
            self,
            background_tasks: BackgroundTasks,
            file_stream: Any,
            filename: str,
            content_type: str,
            tags: Optional[List[str]] = None,
            title: Optional[str] = None,
    ) -> Optional[FileResponse]:
        """
        Zentrale Core-Pipeline zur Verarbeitung von Dateien.

        Streamt die Daten nach GridFS, extrahiert technische
        Metadaten und registriert das Dokument im MongoDB.
        """

        file_id = ObjectId()
        timestamp = datetime.now(timezone.utc)

        # Datei in Chunks lesen

        CHUNK_SIZE = 64 * 1024  # 64 KB
        MAX_SIZE = 200 * 1024 * 1024  # 200 MB

        file_content = bytearray()

        async with self.gridfs.open_upload_stream_with_id(file_id, filename) as grid_in:
            while chunk := file_stream.read(CHUNK_SIZE):
                file_content.extend(chunk)

                if len(file_content) > MAX_SIZE:
                    await self.gridfs.delete(file_id)

                    self.logger.error(f"{filename} - Upload Limit überschritten.")
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Datei '{filename}' überschreitet das Limit von 200 MB.",
                    )

                await grid_in.write(chunk)

        file_size = len(file_content)
        file_bytes = bytes(file_content)

        # Metadaten extrahieren und zusammenfügen

        metadata = await self.metadata_service.extract_metadata(
            file_bytes,
            content_type,
        )

        if not metadata:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={
                    "error": "Unsupported Media Type",
                    "message": f"Der Dateityp '{content_type}' wird nicht unterstützt.",
                    "supported_types": list(SUPPORTED_FILE_EXTENSIONS)
                }
            )

        if tags:
            metadata.tags = await self.tag_service.add_tags(tags)

        # Datei in Collection abspeichern

        file_db = DBFile(
            _id=file_id,
            file_name=filename,
            file_size=file_size,
            content_type=content_type,
            modify_time=timestamp,
            access_time=timestamp,
            upload_time=timestamp,
            metadata=metadata,
        )

        result = await self.file_collection.insert_one(
            file_db.model_dump(by_alias=True)
        )

        if not result.acknowledged:
            await self.gridfs.delete(file_id)
            return None

        # Vector Embeddings erstellen

        background_tasks.add_task(
            self.search_service.create_search_parameter, file_db, file_bytes
        )

        return respond(file_db)

    async def process_zip(
            self,
            background_tasks: BackgroundTasks,
            file: UploadFile,
            tags: Optional[List[str]] = None,
    ) -> FileListResponse:
        """
        Verarbeitet eine ZIP-Datei: Entpackt sie und speichert jede Datei einzeln.
        """

        try:
            files = []

            with zipfile.ZipFile(file.file, "r") as zip_ref:
                for file_info in zip_ref.infolist():
                    if result := await self.process_zip_item(
                            zip_ref, file_info, background_tasks, tags
                    ):
                        files.append(result)

            if not files:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Das ZIP-Archiv enthält keine gültigen Dateien.",
                )

            return FileListResponse(total=len(files), files=files)

        except HTTPException:
            raise
        except zipfile.BadZipFile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ungültiges oder beschädigtes ZIP-Archiv.",
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Fehler beim Entpacken des ZIPs: {str(e)}",
            )

    async def process_zip_item(
            self,
            zip_ref: zipfile.ZipFile,
            file_info: zipfile.ZipInfo,
            background_tasks: BackgroundTasks,
            tags: Optional[List[str]],
    ) -> Optional[FileResponse]:
        """
        Hilfsfunktion für die Verarbeitung eines einzelnen Elements aus einem ZIP-Archiv.
        """

        file_name = Path(file_info.filename).name

        if file_info.is_dir() or file_name.startswith("."):
            return None

        content_type = get_content_type(file_name)

        if not content_type:
            return None

        with zip_ref.open(file_info.filename) as file_stream:
            return await self.process_file_stream(
                background_tasks,
                file_stream,
                file_name,
                content_type,
                tags,
            )

    async def find_file(self, file_id: str) -> Optional[FileResponse]:
        """
        Sucht eine spezifische Datei anhand ihrer file_id.
        """

        file = await self.file_collection.find_one(
            {"_id": validate_id(file_id)},
        )

        if file is None:
            return None

        return respond_with_validation(file)

    async def update_file(
            self,
            file_id: str,
            request: FileUpdateRequest,
    ) -> Optional[FileResponse]:
        """
        Aktualisiert die Metadaten einer Datei.
        """

        data = request.model_dump(exclude_unset=True)

        if not data:
            raise HTTPException(
                status_code=400, detail="Keine Daten zum Aktualisieren übergeben"
            )

        if meta := data.pop("metadata", None):
            data.update({f"metadata.{k}": v for k, v in meta.items()})

        file = await self.file_collection.find_one_and_update(
            {"_id": validate_id(file_id)},
            {"$set": data},
            return_document=ReturnDocument.AFTER,
        )

        if not file:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
            )

        return respond_with_validation(file)

    async def download_file(self, file_id: str) -> Optional[StreamingResponse]:
        """
        Öffnet einen Download-Stream für eine Datei aus GridFS.

        Sucht die Datei anhand ihrer Anwendungs-ID, lädt die Binärdaten
        häppchenweise aus GridFS und gibt sie als StreamingResponse zurück.
        """

        obj_id = validate_id(file_id)

        file_meta = await self.file_collection.find_one(
            {"_id": obj_id}, {"filename": 1, "content_type": 1}
        )

        if not file_meta:
            self.logger.warning(f"Datei-Metadaten nicht gefunden für ID: {file_id}")
            return None

        try:
            grid_file = await self.gridfs.open_download_stream(obj_id)

            content_type = file_meta.get("content_type", "application/octet-stream")
            filename = file_meta.get("file_name", "download")

            return StreamingResponse(
                grid_file,
                media_type=content_type,
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )

        except errors.NoFile:
            self.logger.error(f"GridFS-Datei nicht gefunden für ID: {file_id}")
            return None
        except Exception as e:
            self.logger.error(
                f"Unerwarteter Fehler bei GridFS-Initialisierung für {file_id}: {e}",
                exc_info=True,
            )
            raise

    async def download_image(self, file_id: str) -> Optional[StreamingResponse]:
        """
        Öffnet einen Download-Stream für eine Datei aus GridFS.

        Sucht die Datei anhand ihrer Anwendungs-ID, lädt die Binärdaten
        häppchenweise aus GridFS und gibt sie als StreamingResponse zurück.
        """

        obj_id = validate_id(file_id)

        file_meta = self.gridfs.find_one(
            {"_id": obj_id}, {"filename": 1, "content_type": 1}
        )

        if not file_meta:
            self.logger.warning(f"Datei-Metadaten nicht gefunden für ID: {file_id}")
            return None

        try:
            grid_file = await self.gridfs.open_download_stream(obj_id)

            return StreamingResponse(
                grid_file,
                media_type=file_meta.get("content_type", "application/octet-stream"),
                headers={
                    "Content-Disposition": f"inline; filename={file_meta.get('filename', 'file')}"
                },
            )

        except errors.NoFile:
            self.logger.error(f"GridFS-Datei nicht gefunden für ID: {file_id}")
            return None
        except Exception as e:
            self.logger.error(
                f"Unerwarteter Fehler bei GridFS-Initialisierung für {file_id}: {e}",
                exc_info=True,
            )
            raise

    async def delete_file(self, file_id: str) -> bool:
        """
        Löscht eine Datei vollständig aus GridFS und dem Metadaten-Katalog.
        """

        obj_id = validate_id(file_id)

        file = await self.file_collection.find_one(
            {"_id": validate_id(file_id)},
        )
        self.logger.info(f"file: {file}")

        if file is None:
            return False

        tasks = [self.file_collection.delete_one({"_id": obj_id}), self.gridfs.delete(obj_id)]

        processing = file.get("processing", {})
        metadata = file.get("metadata", {})

        image_ids = processing.get("image_ids", [])
        for image_id in image_ids:
            tasks.append(self.gridfs.delete(image_id))

        context_ids = processing.get("context_ids", [])
        if context_ids:
            tasks.append(self.context_collection.delete_many({"file_id": obj_id}))

        tags = metadata.get("tags", [])
        if tags:
            tasks.append(self.tag_service.remove_tags(tags))

        await asyncio.gather(*tasks, return_exceptions=True)
        return True


def get_file_service(request: Request) -> FileService:
    return request.app.state.file_service
