import json
import uuid
from logging import Logger

from fastapi import APIRouter, Body, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from openai import InternalServerError

from app.logger import get_logger
from app.services.llm_service import LLMService, get_llm_service
from app.services.search_service import SearchService, get_search_service
from common.post.chat import ChatRequest

router = APIRouter()


@router.post(
    "/files/chat",
    status_code=status.HTTP_200_OK,
    response_model=None,
)
async def query_global_chat(
        logger: Logger = Depends(get_logger),
        search_service: SearchService = Depends(get_search_service),
        llm_service: LLMService = Depends(get_llm_service),
        request: ChatRequest = Body(...),
):
    """
    Führt eine semantische Suche durch und generiert eine KI-gestützte Antwort.

    Dieser Endpunkt sucht relevante Text-Chunks basierend auf der Query und den
    File-IDs, aggregiert diese als Kontext und generiert mittels LLM eine Antwort.
    """
    transaction_id = uuid.uuid4()

    try:
        context = await search_service.get_chat_context(transaction_id, request)

        if context is None or not context.items:
            logger.info("Keine relevanten Dokumente für die Anfrage gefunden.")
            raise HTTPException(
                status_code=status.HTTP_204_NO_CONTENT,
                detail="Ich konnte leider keine passenden Informationen zu deiner Frage in den "
                       "ausgewählten Dokumenten finden. Möchtest du deine Suche vielleicht "
                       "anders formulieren oder den Filter für die Dokumente anpassen?",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Unerwarteter Fehler bei der Chat-Verarbeitung: {e}", exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during chat processing.",
        )

    async def stream_response():
        try:
            final_ids = set()

            async for item in llm_service.process_chat_message(transaction_id, request, context):
                if isinstance(item, str):
                    yield item
                elif isinstance(item, set):
                    final_ids = item

            sources = [
                {
                    **item.file.model_dump(mode="json", exclude={"file_id"}),
                    "file_id": str(item.file.file_id),
                }
                for item in context.items
                if str(item.file.file_id) in final_ids
            ]

            yield "\f" + json.dumps(sources) + "\f"


        except InternalServerError as e:
            logger.error(f"OpenAI Server Fehler: {e}")
            yield "data: {\"error\": \"OpenAI Server Fehler. Bitte versuchen Sie es später erneut.\"}\n\n"
        except Exception as llm_err:
            logger.error(f"Fehler während des LLM-Streamings: {llm_err}", exc_info=True)
            raise RuntimeError(f"LLM-Streaming unterbrochen: {llm_err}")

    return StreamingResponse(stream_response(), media_type="text/event-stream")
