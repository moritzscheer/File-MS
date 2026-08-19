from logging import Logger
from fastapi import APIRouter, Depends, HTTPException, status
from app.logger import get_logger
from common.get.stats import StatsResponse
from app.services.stats_service import StatsService, get_stats_service

router = APIRouter()


@router.get(
    "/files/stats",
    status_code=status.HTTP_200_OK,
    response_model=StatsResponse,
)
async def get_statistics(
    logger: Logger = Depends(get_logger),
    service: StatsService = Depends(get_stats_service),
):
    """
    Liefert aggregierte Statistiken über alle gespeicherten Dokumente.
    Enthält Gesamtanzahl, Speicherverbrauch, Anzahl getaggter und
    ungekategorisierter Dokumente (Inbox).
    """

    try:
        return await service.get_stats()

    except HTTPException:
        pass
    except Exception as e:
        logger.error(f"Statistik Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Es ist ein Fehler bei der Abfrage der Statistiken aufgetreten",
        )
