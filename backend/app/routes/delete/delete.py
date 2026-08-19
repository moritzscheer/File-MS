from app.services.file_service import FileService, get_file_service
from fastapi import APIRouter, Depends, HTTPException, Path, status
from logging import Logger
from app.logger import get_logger

router = APIRouter()


@router.delete(
    "/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_file(
    file_id: str = Path(...),
    service: FileService = Depends(get_file_service),
    logger: Logger = Depends(get_logger),
):
    """
    Löscht eine einzelne Datei unwiderruflich.

    Dieser Endpunkt entfernt das Datei-Metadaten-Dokument aus der Datenbank
    sowie die physischen Binärdaten der Datei aus dem Dateisystem (GridFS).
    """

    try:
        deleted = await service.delete_file(file_id)

        if not deleted:
            logger.warning(
                f"Löschversuch fehlgeschlagen: Datei mit ID {file_id} nicht gefunden."
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="File not found"
            )

        return

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Unerwarteter Fehler beim Löschen von {file_id}: {e}", exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while deleting file",
        )
