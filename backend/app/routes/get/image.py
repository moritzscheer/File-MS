from logging import Logger

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import StreamingResponse

from app.logger import get_logger
from app.services.file_service import FileService, get_file_service

router = APIRouter()


@router.get(
    "/images/{file_id}/download",
    status_code=status.HTTP_200_OK,
    response_class=StreamingResponse,
)
async def download_image(
        file_id: str = Path(...),
        service: FileService = Depends(get_file_service),
        logger: Logger = Depends(get_logger),
):
    """
    Lädt den eigentlichen Inhalt einer Datei herunter.

    Dieser Endpunkt streamt die physischen Binärdaten des gesuchten Bildes in kleinen
    Häppchen (Chunks) direkt aus der Datenbank zum Client. Der korrekte Dateiname
    und der Content-Type werden automatisch in den HTTP-Headern gesetzt, sodass
    Browser den Download direkt erkennen und starten können.
    """

    try:
        result = await service.download_image(file_id)

        if not result:
            logger.warning(
                f"Download-Anfrage fehlgeschlagen: Datei {file_id} nicht gefunden."
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"File with id {file_id} not found.",
            )

        logger.info(f"Download für Datei {file_id} erfolgreich gestartet.")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Unerwarteter Fehler beim Download von {file_id}: {e}", exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during download.",
        )
