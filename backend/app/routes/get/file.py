from fastapi import APIRouter, Depends, HTTPException, Path, status
from logging import Logger
from app.routes.patch.update import FileService, get_file_service
from app.logger import get_logger
from common.base.file import FileResponse

router = APIRouter()


@router.get(
    "/{file_id}",
    status_code=status.HTTP_200_OK,
    response_model=FileResponse,
)
async def get_file(
    file_id: str = Path(...),
    service: FileService = Depends(get_file_service),
    logger: Logger = Depends(get_logger),
):
    try:
        result = await service.find_file(file_id)

        if not result:
            logger.warning(
                f"Metadaten-Anfrage fehlgeschlagen: Datei {file_id} nicht gefunden."
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"File with id {file_id} not found.",
            )

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Unerwarteter Fehler beim Abrufen der Metadaten für {file_id}: {e}",
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while fetching metadata.",
        )
