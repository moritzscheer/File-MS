from typing import Union
from app.logger import get_logger
from app.models.file import validate_upload
from app.services.file_service import FileService, get_file_service
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from logging import Logger
from common.base.file import FileBase
from common.get.list import FileListResponse
from common.post.upload import UploadRequest

router = APIRouter()


@router.post(
    "/files/upload",
    status_code=status.HTTP_201_CREATED,
    response_model=Union[FileBase, FileListResponse],
)
async def upload_file(
    background_tasks: BackgroundTasks,
    logger: Logger = Depends(get_logger),
    service: FileService = Depends(get_file_service),
    request: UploadRequest = Depends(validate_upload),
):
    """
    Einheitlicher Endpoint für den Upload von Dateien oder ZIP-Archiven.
    """

    try:
        result = await service.process_file(
            background_tasks, request.file, request.tags, request.title
        )

        if result is None:
            logger.warning(
                "Upload-Prozess konnte nicht gestartet werden: Service gab None zurück."
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Unable to upload file."
            )

        logger.info(f"{request.file.filename} - Datei erfolgreich hochgeladen.")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Unerwarteter Fehler beim Upload von {request.file.filename}: {e}",
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during file upload.",
        )
