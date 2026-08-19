import asyncio
import json
import time
import uuid
from logging import Logger
from typing import AsyncGenerator, Tuple, Any

import httpx
import regex
import tiktoken
from aiolimiter import AsyncLimiter
from fastapi import Request
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.utils import Input
from langchain_openai import ChatOpenAI
from pydantic import SecretStr, ValidationError

from app.models.context import Context
from app.models.file import DBFile, respond
from app.services.tag_service import TagService
from common.base.metadata import DocxMetadata, ImageMetadata, PDFMetadata, TypeMetadata
from common.post.chat import ChatRequest


class LLMService:

    def __init__(
            self,
            logger: Logger,
            tag_service: TagService,
            api_limiter: AsyncLimiter,
            api_key: str,
            base_url: str,
            model_name: str,
            model_token_limit: int,
    ):
        """
        Initialisiert den LLMService mit der Chat-Modell-Konfiguration und dem System-Prompt.

        Konfiguriert die Verbindung zum LLM (via ChatOpenAI-Schnittstelle) und definiert
        den systemweiten Prompt für das RAG-System. Der Prompt erzwingt
        strikte Antwortregeln, Quellenangaben und eine deutschsprachige Kommunikation.
        """

        self.logger = logger
        self.tag_service = tag_service
        self.model_name = model_name
        self.model_token_limit = model_token_limit
        self.encoder = tiktoken.get_encoding("cl100k_base")
        self.safety_tokens = 500
        self.api_limiter = api_limiter

        # used to recognize images and file references from a chat response e.g. [REF_IMG <id>] or [FILE <id>]
        self.chat_pattern = regex.compile(r"\[FILE:\s*([a-fA-F0-9]+)\]")

        self.model = ChatOpenAI(
            model=model_name,
            api_key=SecretStr(api_key),
            base_url=base_url,
            temperature=0.2,
            max_retries=0,
            timeout=120,
            max_tokens=model_token_limit,
            http_async_client=httpx.AsyncClient(
                verify=True,
                http2=False,
                timeout=180.0,
                limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
            ),
        )

        self.chat_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
                    Du bist ein präziser Analyse-Assistent. Deine Aufgabe ist es, Fragen basierend auf dem Kontext zu beantworten.
                    
                    ### ANWEISUNGEN
                    1. ANTWORT: Beginne mit einem direkten Einleitungssatz, der inhaltlich auf die Frage eingeht.
                    2. FORMATIERUNG: 
                        - Nutze Standard-Markdown.
                        - Fettgedruckte Begriffe am Anfang von Aufzählungspunkten.
                        - Keine Code-Blöcke (keine Backticks) für Zahlen oder Währungen.
                        - Keine HTML-Tags.
                    3. ZITIERPFLICHT (Zwingend): 
                        - Jede Aussage MUSS mit dem exakten [FILE: <id>] Tag beendet werden, das im Kontext für den jeweiligen Abschnitt angegeben ist.
                        - Suche im KONTEXT nach dem Tag, das am nächsten zu deiner verwendeten Information steht, und kopiere es in deine Antwort.
                        - Nutze [FILE: <id>] für alle Dokumentenquellen.
                        - Diese Tags sind keine Metadaten, sondern verpflichtender Teil der Antwort. Entferne sie NIEMALS.
                    4. PRÄZISION: 
                        - Zahlen IMMER mit Einheiten nennen.
                        - Keine technischen Details oder Zusammenfassungen der Dokumentenliste.
                    
                    ### KONTEXT
                    {context}                 
                    """
                    ,
                ),
                MessagesPlaceholder(variable_name="history"),
                ("user", "Frage: {question}\n\nAntwort:"),
            ]
        )

        self.analyse_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
                    Du bist ein präziser Daten-Analyse-Assistent. Deine Aufgabe ist es, lückenhafte Metadaten anhand eines vorliegenden Textes zu vervollständigen und den Text zusätzlich zu analysieren.
                    
                    ### BEREITS VORHANDENE METADATEN
                    {metadata}
                    ### TEXTINHALT
                    {text}
                    ### ANWEISUNGEN
                    1. LÜCKEN FÜLLEN: Prüfe die 'BEREITS VORHANDENEN METADATEN'. Suche im 'TEXTINHALT' gezielt nach Informationen für Felder, die aktuell leer, 'null' oder 'None' sind.
                    2. NICHTS ERFINDEN: Wenn eine Information nicht eindeutig im Text steht, belasse das Feld leer oder 'null'. Trage keine Platzhalter oder Vermutungen ein.
                    3. DATENSCHUTZ: Ändere keine Metadaten, die bereits korrekt ausgefüllt sind, es sei denn, der Wert ist offensichtlich fehlerhaft.
                    4. ZUSÄTZLICHE ANALYSE: Analysiere den Text (z. B. Zusammenfassung der Kernpunkte, Stimmung, Risiken) und füge diese Erkenntnisse unter einem Feld namens 'analysis' hinzu.
                    5. TAG-ZUWEISUNG: Es muss mindestens EIN Tag aus der folgenden Liste zugeordnet werden: {allowed_tags}
                    6. FORMAT: Antworte AUSSCHLIESSLICH im JSON-Format. Sende keinen einleitenden Text, keine Erklärungen außerhalb des JSON-Objekts und keine Markdown-Code-Blöcke. Dein gesamter Output muss direkt als valides JSON geparst werden können.
                    """,
                ),
                (
                    "user",
                    "Bitte analysiere den Text, fülle die fehlenden Metadaten aus und erstelle die zusätzliche Analyse.",
                ),
            ]
        )

    async def invoke_llm(
            self,
            transaction_id: Any,
            chain,
            prompt,
            stream: bool = False
    ):
        """
        Zentrale Ausführungsfunktion für LLM-Aufrufe mit automatischem
        Rate-Limiting und Exponential-Backoff-Retry.
        """
        last_exception = None
        max_retries = 3
        initial_delay = 2

        for attempt in range(max_retries):
            try:
                async with self.api_limiter:
                    if stream:
                        return chain.astream(prompt)
                    else:
                        return await chain.ainvoke(prompt)

            except Exception as e:
                last_exception = e
                delay = initial_delay * (2 ** attempt)

                self.logger.warning(
                    f"{transaction_id} - [LLM] Versuch {attempt + 1}/{max_retries} fehlgeschlagen. "
                    f"Warte {delay}s. Fehler: {type(e).__name__}: {str(e)}"
                )

                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)

        self.logger.error(f"{transaction_id} - [LLM] Endgültig gescheitert nach {max_retries} Versuchen.")
        raise last_exception

    def format_metadata(self, content_type: str, metadata: TypeMetadata) -> str:
        """
        Extrahiert relevante Informationen aus dem Metadata-Objekt.
        """

        parts = []

        match metadata:
            case ImageMetadata() as img:
                parts.append(f"Format: {img.format} ({img.color_mode})")
                parts.append(f"Auflösung: {img.width}x{img.height}px")
                if img.camera_make or img.camera_model:
                    parts.append(
                        f"Kamera: {img.camera_make or ''} {img.camera_model or ''}".strip()
                    )
                if img.author or img.creator:
                    parts.append(f"Autor: {img.author or img.creator}")

            case DocxMetadata() as docx:
                if docx.author:
                    parts.append(f"Autor: {docx.author}")
                if docx.document_date:
                    parts.append(f"Datum: {docx.document_date}")
                if docx.page_count:
                    parts.append(f"Seiten: {docx.page_count}")
                if docx.table_count is not None:
                    parts.append(f"Tabellen_Anzahl: {docx.table_count}")
                if docx.image_count is not None:
                    parts.append(f"Bilder_Anzahl: {docx.image_count}")

            case PDFMetadata() as pdf:
                if pdf.author:
                    parts.append(f"Autor: {pdf.author}")
                if pdf.document_date:
                    parts.append(f"Datum: {pdf.document_date}")
                if pdf.page_count:
                    parts.append(f"Seiten: {pdf.page_count}")
                if pdf.producer:
                    parts.append(f"Erstellt_mit: {pdf.producer}")
                if pdf.description:
                    parts.append(f"Beschreibung: {pdf.description}")

        if metadata.tags:
            tags_str = ", ".join(metadata.tags) if isinstance(metadata.tags, list) else metadata.tags
            parts.append(f"Tags: {tags_str}")

        parts.append(f"Inhaltstyp: {content_type}")
        return " | ".join(parts)

    def _process_token_buffer(self, token: str, buffer: str, reference_ids: set[str]):
        """
        Verarbeitet ein neues Token, aktualisiert den Puffer und gibt
        (bereinigter_text, neuer_buffer) zurück.
        """

        buffer += token

        match = self.chat_pattern.search(buffer)

        if match:
            tag_id = match.group(1)
            reference_ids.add(tag_id)

            clean_text = self.chat_pattern.sub("", buffer)
            return clean_text, ""

        if len(buffer) > 20:
            if "[" not in buffer:
                return buffer, ""
            else:
                return "", buffer

        return "", buffer

    def _create_chat_input(self, request: ChatRequest, context: Context, output_tokens: int) -> Tuple[Input, int]:
        """
        """

        context_list = [f"[FILE:{c.file.file_id}] RRF_Score:{c.score:.2f} | {c.content}" for c in context.items]

        history_list = [
            (msg.role if msg.role == "user" else "assistant", msg.content)
            for msg in request.chat_history or []
        ]

        while history_list or context_list:
            prompt = self.chat_prompt.format_prompt(
                question=request.query,
                total_files=context.total_files,
                relevant_files=context.relevant_files,
                relevant_chunks=context.relevant_chunks,
                context=context_list,
                history=history_list,
            ).to_string()

            prompt_tokens = len(self.encoder.encode(prompt))
            available_tokens = self.model_token_limit - output_tokens - self.safety_tokens

            if prompt_tokens <= available_tokens:
                prompt_input = {
                    "question": request.query,
                    "total_files": context.total_files,
                    "relevant_files": context.relevant_files,
                    "relevant_chunks": context.relevant_chunks,
                    "context": "\n\n".join(context_list),
                    "history": history_list,
                }
                return prompt_input, prompt_tokens

            if history_list:
                self.logger.warning("Chat-Historie gekürzt.")
                history_list.pop(0)
            elif context_list:
                self.logger.warning("Kontext-Block entfernt.")
                context_list.pop()

            if not history_list and not context_list:
                self.logger.error("FATAL: Alle Listen sind leer, Prompt ist trotzdem noch zu groß!")
                break

        raise RuntimeError("Analyse-Input konnte nicht unter das Token-Limit gebracht werden.")

    async def process_chat_message(
            self, transaction_id: uuid.UUID, request: ChatRequest, context: Context
    ) -> AsyncGenerator[str | dict, None]:
        """
        Verarbeitet die Benutzeranfrage im Kontext der Chat-Historie und des RAG-Retrievals.

        Die Funktion führt folgende Schritte aus:
        1. Normalisierung der Chat-Historie in das für LangChain erforderliche Format.
        2. Aggregation der relevanten Suchergebnisse (Chunks) zu einem strukturierten Kontext-String.
        3. Ausführung der LLM-Kette unter Verwendung von Prompt-Templating zur Injektion
           von System-Instruktionen, Historie und Kontext.
        """

        start_time = time.perf_counter()

        self.logger.info(
            f"{transaction_id} - [CHAT] Anfrage empfangen "
            f"query: {request.query} "
            f"context: {context.relevant_chunks}"
        )

        output_tokens = min(int(self.model_token_limit * 0.2), 8000)
        prompt, tokens = self._create_chat_input(request, context, output_tokens)
        chain = self.chat_prompt | self.model.bind(max_tokens=output_tokens)

        reference_ids = set()
        buffer = ""

        async for token in await self.invoke_llm(transaction_id, chain, prompt, True):
            if token_text := getattr(token, "content", ""):
                clean_token, buffer = self._process_token_buffer(token_text, buffer, reference_ids)
                if clean_token:
                    yield clean_token

        images = []
        sources = []

        for item in context.items:
            file_id = str(item.file.file_id)
            image_id = str(item.image_id)

            if file_id in reference_ids and (file := respond(item.file)):
                sources.append(file.model_dump(mode='json'))
                reference_ids.remove(file_id)

            if image_id and len(images) < 3 and image_id not in images:
                images.append(image_id)

        separator = "\f"  # Trennzeichen um Text Inhalte mit Metadaten zu unterscheiden

        yield separator + json.dumps({"sources": sources, "images": images}) + separator

        duration = time.perf_counter() - start_time
        self.logger.info(
            f"{transaction_id} - [CHAT] Streaming erfolgreich abgeschlossen "
            f"duration={duration:.2f}s "
            f"tokens={tokens} "
        )

    async def _create_analyse_document_input(self, text: str, file: DBFile, output_tokens: int) -> Tuple[Input, int]:
        """
        """

        tags = await self.tag_service.get_all_tags()
        metadata = file.metadata.model_dump_json(exclude_none=True, exclude_unset=True) if file.metadata else "{}"

        text_tokens = self.encoder.encode(text)
        tries = 0

        while tries < 3:
            prompt = self.analyse_prompt.format_prompt(
                text="PLACEHOLDER",
                metadata=metadata,
                allowed_tags=tags
            ).to_string().replace("PLACEHOLDER", "")

            prompt_tokens = len(self.encoder.encode(prompt))
            available_tokens = self.model_token_limit - output_tokens - self.safety_tokens
            
            if (len(text_tokens) + prompt_tokens) <= available_tokens:
                prompt_input = {
                    "text": text,
                    "metadata": metadata,
                    "allowed_tags": tags,
                }
                return prompt_input, prompt_tokens

            if tries == 0:
                self.logger.warning("Overhead zu groß, Metadaten werden verworfen.")
                metadata = "{}"
            elif tries == 1:
                self.logger.warning(f"Kürze Text auf {max(0, available_tokens)} Tokens.")

                max_text_tokens = self.model_token_limit - output_tokens - self.safety_tokens - prompt_tokens
                text = self.encoder.decode(text_tokens[:max(0, max_text_tokens)])
                text_tokens = self.encoder.encode(text)

            tries += 1

        raise RuntimeError("Analyse-Input konnte nicht unter das Token-Limit gebracht werden.")

    async def analyse_document(self, text: str, file: DBFile) -> TypeMetadata:
        """
        """

        start_time = time.perf_counter()

        self.logger.info(
            f"{file.file_name} - [LLM] Starte die Analyse der Metadaten."
        )

        tags = set(file.metadata.tags) if (file.metadata and file.metadata.tags) else set()

        output_tokens = 2000
        prompt, tokens = await self._create_analyse_document_input(text, file, output_tokens)
        chain = (
                self.analyse_prompt
                | self.model.bind(max_tokens=output_tokens).with_structured_output(type(file.metadata))
        )

        try:
            result = await self.invoke_llm(file.file_name, chain, prompt, False)

            processed_metadata = type(file.metadata).model_validate(result)
            processed_tags = set(getattr(processed_metadata, 'tags', []) or [])

            if not processed_metadata:
                raise ValueError("Keine Antwort von der LLM.")

            tags.update(processed_tags)

            processed_metadata.tags = list(tags)
            await self.tag_service.add_tags(list(processed_tags))

            duration = time.perf_counter() - start_time
            self.logger.info(
                f"{file.file_name} - [LLM] Metadaten-Analyse erfolgreich. "
                f"duration={duration:.2f}s "
                f"tags={processed_tags}"
                f"tokens={tokens}"
            )

            return processed_metadata

        except ValidationError as e:
            self.logger.error(f"{file.file_name} - [ERROR] LLM hat ungültiges Format geantwortet: {e}")
            raise ValueError("LLM-Ausgabe passte nicht zum Metadaten-Schema.")
        except Exception as e:
            self.logger.error(f"{file.file_name} - [ERROR] Fehler bei der Analyse der Metadaten. {e}")
            raise


def get_llm_service(request: Request) -> LLMService:
    return request.app.state.llm_service
