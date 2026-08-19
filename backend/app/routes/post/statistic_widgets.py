from logging import Logger

from fastapi import APIRouter, Body, Depends, HTTPException, status

from app.logger import get_logger
from app.services.statistic_widget_service import (
    StatisticWidgetService,
    get_statistic_widget_service,
)
from common.statistic import (
    StatisticWidget,
    StatisticWidgetDefinition,
    StatisticWidgetGenerateRequest,
    StatisticWidgetSuggestion,
)

router = APIRouter()


@router.post(
    "/statistic/widgets/suggest",
    status_code=status.HTTP_200_OK,
    response_model=StatisticWidgetSuggestion,
)
async def suggest_statistic_widget(
    logger: Logger = Depends(get_logger),
    service: StatisticWidgetService = Depends(get_statistic_widget_service),
    request: StatisticWidgetGenerateRequest = Body(...),
):
    try:
        return await service.suggest_widget(request.prompt, request.widget_type)
    except Exception as error:
        logger.error(f"Statistik-Widget-Vorschlag fehlgeschlagen: {error}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Die Statistik konnte nicht erstellt werden.",
        )


@router.post(
    "/statistic/widgets/render",
    status_code=status.HTTP_200_OK,
    response_model=StatisticWidget,
)
async def render_statistic_widget(
    logger: Logger = Depends(get_logger),
    service: StatisticWidgetService = Depends(get_statistic_widget_service),
    definition: StatisticWidgetDefinition = Body(...),
):
    try:
        return await service.render_widget(definition)
    except Exception as error:
        logger.error(f"Statistik-Widget-Rendern fehlgeschlagen: {error}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Die Statistik konnte nicht aktualisiert werden.",
        )
