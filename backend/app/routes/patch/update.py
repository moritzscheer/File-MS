from app.services.file_service import FileService, get_file_service
from fastapi import APIRouter, Body, Depends, HTTPException, Path, status
from logging import Logger
from app.logger import get_logger
from common.base.file import FileBase
from common.patch.update import FileUpdateRequest

router = APIRouter()


@router.patch(
    "/{file_id}",
    status_code=status.HTTP_200_OK,
    response_model=FileBase,
)
async def update_file(
    file_id: str = Path(
        ..., description="Die ID der Datei, die aktualisiert werden soll"
    ),
    request: FileUpdateRequest = Body(...),
    service: FileService = Depends(get_file_service),
    logger: Logger = Depends(get_logger),
):
    """
    Aktualisiert die Metadaten einer bestimmten Datei.
    """

    try:
        result = await service.update_file(file_id, request)

        if not result:
            logger.warning(
                f"Update-Anfrage fehlgeschlagen: Datei {file_id} nicht gefunden."
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"File with id {file_id} not found.",
            )

        logger.info(f"Metadaten für Datei {file_id} erfolgreich aktualisiert.")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Unerwarteter Fehler beim Update der Datei {file_id}: {e}", exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while updating metadata.",
        )
