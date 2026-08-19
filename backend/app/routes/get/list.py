import uuid
from logging import Logger

from fastapi import APIRouter, Depends, HTTPException, status

from app.logger import get_logger
from app.services.search_service import SearchService, get_search_service
from common.get.list import FileListRequest, FileListResponse

router = APIRouter()


@router.get(
    "/files/list",
    status_code=status.HTTP_200_OK,
    response_model=FileListResponse,
)
async def list_files(
        request: FileListRequest = Depends(),
        service: SearchService = Depends(get_search_service),
        logger: Logger = Depends(get_logger),
):
    """
    Führt eine übergreifende Suche nach Dateien und ZIP-Archiven aus.

    Dieser Endpunkt durchsucht sowohl die Metadaten als auch
    die Inhalte der gespeicherten Dokumente. Er bündelt die Ergebnisse in einer
    einheitlichen Liste.

    Nutze die verfügbaren Query-Parameter, um die Suche gezielt nach Namen,
    Tags oder bestimmten Dateitypen zu filtern.
    """

    transaction_id = uuid.uuid4()

    try:
        return await service.filter(transaction_id, request)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unerwarteter Fehler bei der Suche: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error during search execution.",
        )
