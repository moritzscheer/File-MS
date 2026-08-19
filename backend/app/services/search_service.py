import asyncio
import math
import time
from collections import defaultdict
from datetime import datetime
from logging import Logger
from typing import Any, DefaultDict, Dict, List, Optional, Tuple
from uuid import UUID

import tiktoken
from aiolimiter import AsyncLimiter
from bson import ObjectId
from fastapi import Request
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from motor.motor_asyncio import AsyncIOMotorCollection
from pydantic import SecretStr

from app.models.context import ContextBase, Context, FileContent, Content
from app.models.file import DBFile, respond_with_validation, validate_id
from app.services.llm_service import LLMService
from app.services.ocr_service import OcrService
from app.services.tag_service import TagService
from common.get.list import FileListRequest, FileListResponse
from common.post.chat import ChatRequest


class SearchService:
    def __init__(
            self,
            logger: Logger,
            file_collection: AsyncIOMotorCollection,
            context_collection: AsyncIOMotorCollection,
            ocr_service: OcrService,
            llm_service: LLMService,
            tag_service: TagService,
            api_limiter: AsyncLimiter,
            api_key: str,
            base_url: str,
            model_name: str,
            model_token_limit: int,
    ):
        """
        Initialisiert den SearchService für Vektor-basierte semantische Suche.

        Konfiguriert die Embedding-Schnittstelle zur Transformation von Text in
        hochdimensionale Vektorrepräsentationen und initialisiert den Text-Splitter
        für die Segmentierung von Dokumenten. Dieser Service dient als zentrale
        Komponente zur Vorbereitung und Durchführung des RAG-Retrievals.
        """

        self.chunk_overlap = 150
        self.chunk_size = 1000
        self.separators = ["\n\n", "\n", ". ", " ", ""]
        self.model_name = model_name
        self.model_token_limit = model_token_limit
        self.base_url = base_url
        self.api_limiter = api_limiter

        self.logger = logger
        self.ocr_service = ocr_service
        self.llm_service = llm_service
        self.tag_service = tag_service
        self.file_collection = file_collection
        self.context_collection = context_collection

        self.client = OpenAIEmbeddings(
            api_key=SecretStr(api_key),
            base_url=base_url,
            model=model_name,
            check_embedding_ctx_length=False,
            max_retries=2,
            timeout=45,
        )

        self.splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            encoding_name="cl100k_base",
            separators=self.separators,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
        )

        self.encoder_str = "cl100k_base"
        self.encoder = tiktoken.get_encoding(self.encoder_str)

    async def _create_embeddings(
            self,
            transaction_id: Any,
            text: str,
            prefix: str = "passage",
    ) -> list[float]:
        """
        Generiert ein flaches 1D-Embedding für den übergebenen Text unter Verwendung
        des nativen AsyncOpenAI-Clients.
        """

        if not text.strip():
            raise ValueError("Der Text für das Embedding darf nicht leer sein.")

        final_text = f"{prefix}: {text}"
        final_text = final_text.encode("utf-8", errors="ignore").decode("utf-8").strip()

        tokens = self.encoder.encode(final_text)

        if len(tokens) > self.model_token_limit:
            self.logger.warning(
                f"  Embedding-Text zu lang ({len(tokens)} Tokens). "
                f"Wird auf das Maximum von {self.model_token_limit} abgeschnitten."
            )
            final_text = self.encoder.decode(tokens[:self.model_token_limit])

        last_exception = None
        max_retries = 3
        initial_delay = 2

        for attempt in range(max_retries):
            try:
                async with self.api_limiter:
                    return await self.client.aembed_query(final_text)

            except Exception as e:
                last_exception = e
                delay = initial_delay * (2 ** attempt)

                self.logger.warning(
                    f"{transaction_id} - [EMBEDDING] Versuch {attempt + 1}/{max_retries} fehlgeschlagen. "
                    f"Warte {delay}s. Fehler: {str(e)}"
                )

                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)

        self.logger.error(f"{transaction_id} - [EMBEDDING] Endgültig gescheitert nach {max_retries} Versuchen.")
        raise last_exception

    def _calculate_rrf(
            self,
            vector_ranking,
            keyword_ranking,
            k=60,
            vector_weight: float = 0.7,
            keyword_weight: float = 0.3,
    ) -> List[Tuple[ObjectId, float]]:
        """
        Berechnet das Ranking mittels Reciprocal Rank Fusion (RRF).

        RRF kombiniert die Ergebnisse verschiedener Suchstrategien (Vektor-Suche und Keyword-Suche),
        indem es die inversen Ränge der Dokumente summiert. Dies verbessert die Suchqualität,
        indem Dokumente bevorzugt werden, die in mehreren Suchkanälen konsistent hoch ranken.

        Formel: Score = Σ (1 / (rank + k))
        """

        rrf_ranking: DefaultDict[ObjectId, float] = defaultdict(float)

        def add_scores(results, weight):
            for rank, doc in enumerate(results):
                chunk_id = doc["_id"]
                rrf_ranking[chunk_id] = rrf_ranking[chunk_id] + weight * (
                        1.0 / (rank + 1 + k)
                )

        add_scores(vector_ranking, vector_weight)
        add_scores(keyword_ranking, keyword_weight)

        return sorted(rrf_ranking.items(), key=lambda x: x[1], reverse=True)

    async def _perform_hybrid_search(
            self,
            transaction_id: Any,
            query: str,
            limit: int,
            query_filter: Dict[str, Any],
            skip: int = 0,
    ) -> List[Tuple[ObjectId, float]]:
        """
        :param query:
        :param limit:
        :param query_filter:
        :param skip:
        :return:
        """

        limit = min(limit, 15)

        vector = await self._create_embeddings(transaction_id, query, "query")

        # Pipeline für die Vector-Suche

        vector_search = [
            {
                "$vectorSearch": {
                    "index": "vector_index",
                    "queryVector": vector,
                    "path": "embedding",
                    "limit": limit * 3,
                    "numCandidates": limit * 10,
                    "filter": query_filter,
                }
            },
            {
                "$project": {
                    "_id": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]

        # Pipeline für die Semantische-Suche. Benutzt BM25-Suche nach Keywords

        keyword_search = [
            {
                "$search": {
                    "index": "default_text_index",
                    "text": {"query": query, "path": "text_content"},
                }
            },
            {"$match": query_filter} if query_filter else {"$match": {}},
            {"$limit": limit * 3},
            {
                "$project": {
                    "_id": 1,
                    "score": {"$meta": "searchScore"},
                },
            },
        ]

        vector_results, keyword_results = await asyncio.gather(
            self.context_collection.aggregate(vector_search).to_list(limit * 3),
            self.context_collection.aggregate(keyword_search).to_list(limit * 3),
        )

        rrf_ranking = self._calculate_rrf(vector_results, keyword_results)
        return rrf_ranking[skip: skip + limit]

    async def get_chat_context(self, transaction_id: UUID, request: ChatRequest) -> Optional[Context]:
        """
        Sucht relevante Text-Schnipsel für die Beantwortung von Chat-Fragen.

        Diese Funktion führt eine Vektorsuche in der Chunks-Collection durch,
        verknüpft die Ergebnisse mit den zugehörigen Datei-Metadaten und
        gibt eine Liste flacher Objekte zurück, die direkt als Kontext
        für das LLM dienen können.
        """

        start_time = time.perf_counter()

        self.logger.info(
            f"{transaction_id} - [CHAT] Starte Suche nach Kontext Blöcken."
        )

        search_filter = (
            {"file_id": {"$in": [ObjectId(fid) for fid in request.file_ids]}}
            if request.file_ids
            else {}
        )

        rrf_ranking = await self._perform_hybrid_search(transaction_id, request.query, request.limit, search_filter)

        if not rrf_ranking:
            return Context(items=[], total_files=0, relevant_files=0, relevant_chunks=0)

        rrf_ids = [item[0] for item in rrf_ranking]

        pipeline = [
            {"$match": {"_id": {"$in": rrf_ids}}},
            {
                "$lookup": {
                    "from": "files",
                    "localField": "file_id",
                    "foreignField": "_id",
                    "as": "file_base",
                }
            },
            {"$unwind": "$file_base"},
            {
                "$group": {
                    "_id": None,
                    "chunks": {
                        "$push": {
                            "_id": "$_id",
                            "content": "$text_content",
                            "image_id": "$image_id",
                            "file": "$file_base",
                        }
                    },
                    "unique_files": {"$addToSet": "$file_base._id"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "chunks": 1,
                    "relevant_files_count": {"$size": "$unique_files"},
                }
            },
        ]

        try:
            MIN_SCORE = 0.001

            total_files, results = await asyncio.gather(
                self.context_collection.count_documents(search_filter),
                self.context_collection.aggregate(pipeline).to_list(request.limit),
            )

            if not results:
                return Context(
                    items=[], total_files=0, relevant_files=0, relevant_chunks=0
                )

            chunks = results[0]["chunks"]
            relevant_chunks = len(chunks)
            relevant_files = results[0]["relevant_files_count"]
            rank_map = dict(rrf_ranking)

            items = [
                ContextBase(score=score, **result)
                for result in chunks
                if (score := rank_map.get(result["_id"], 0.0)) > MIN_SCORE
            ]
            items.sort(key=lambda x: x.score, reverse=True)

            duration = time.perf_counter() - start_time
            self.logger.info(
                f"{transaction_id} - [CHAT] Suche Nach Kontext Blöcken abgeschlossen. "
                f"duration={duration:.2f}s found_count={relevant_files}"
            )

            return Context(
                items=items,
                total_files=total_files,
                relevant_files=relevant_files,
                relevant_chunks=relevant_chunks,
            )

        except Exception:
            self.logger.error(
                "  [CHAT] [FAILED] Fehler bei der Suche nach Kontext Blöcken: ",
                exc_info=True,
            )
            return None

    async def _find_relevant_files(
            self,
            transaction_id: Any,
            query: str,
            query_filter: Dict[str, Any],
            limit: int,
            skip: int,
    ) -> List[Any]:
        """
        Sucht Dateien, die inhaltlich am besten zur Anfrage passen.

        Im Gegensatz zum Chat-Kontext gruppiert diese Funktion die Treffer
        pro Datei. So erhält der Nutzer eine Übersicht der am besten
        passenden Dokumente, statt eine rein chunk-basierte Liste.
        """

        rrf_ranking = await self._perform_hybrid_search(transaction_id, query, limit, query_filter, skip)

        final_pipeline = [
            {"$match": {"file_id": {"$in": rrf_ranking}}},
            {
                "$group": {
                    "_id": "$file_id",
                    "content": {"$first": "$text_content"},
                    "context_index": {"$first": "$context_index"},
                }
            },
            {
                "$lookup": {
                    "from": "files",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "file_base",
                }
            },
            {"$unwind": "$file_base"},
            {"$replaceRoot": {"newRoot": {"$mergeObjects": ["$$ROOT", "$file_base"]}}},
            {"$project": {"file_base": 0}},
        ]

        return await self.context_collection.aggregate(final_pipeline).to_list(
            len(rrf_ranking)
        )

    async def filter(self, transaction_id: UUID, request: FileListRequest) -> FileListResponse:
        """
        Verarbeitet komplexe Suchanfragen für die Dateiverwaltung.

        Diese Funktion entscheidet basierend auf den Suchparametern, ob eine
        einfache Datenbankabfrage oder eine semantische Vektorsuche ausgeführt
        werden muss, und bereitet die Ergebnisse für das Frontend auf.
        """

        query_filter = {}

        if request.content_type:
            query_filter["content_type"] = {"$eq": request.content_type}

        if request.tags:
            tags_list = [t.strip() for t in request.tags.split(",")]
            query_filter["metadata.tags"] = {"$in": tags_list}

        if request.created_after:
            created_after = datetime.fromisoformat(
                request.created_after.replace("Z", "+00:00")
            )
            query_filter["upload_time"] = {"$gte": created_after}

        if request.file_id:
            obj_id = validate_id(request.file_id)
            if request.query:
                query_filter["file_id"] = obj_id
            else:
                query_filter["_id"] = obj_id

        skip = (request.page - 1) * request.per_page

        # Bestimme die Suchstrategie basierend auf der Eingabe:
        # 1. Mit Query → Vektorsuche (sortiert nach Relevanz/Score)
        # 2. Ohne Query → Standard DB-Abfrage (sortiert nach Upload-Datum etc)

        if request.query:
            files = await self._find_relevant_files(
                transaction_id,
                request.query,
                query_filter,
                request.per_page,
                skip,
            )
            total = len(files)
        else:
            files = await (
                self.file_collection.find(query_filter)
                .sort("upload_time", -1)
                .skip(skip)
                .limit(request.per_page)
                .to_list(request.per_page)
            )
            total = await self.file_collection.count_documents(query_filter)

        valid_files = [
            data
            for file in files
            if (data := respond_with_validation(file)) is not None
        ]

        total_pages = math.ceil(total / request.per_page) if total > 0 else 1

        return FileListResponse(
            files=valid_files,
            total=total,
            per_page=request.per_page,
            page=request.page,
            pages=total_pages,
        )

    def _split_chunks(self, splitter, header, text, image_id=None) -> list[Content]:
        if not text:
            return []

        raw_chunks = splitter.split_text(text)

        return [
            Content(image_id=image_id, content=f"{header}{chunk}")
            for chunk in raw_chunks
            if chunk.strip()
        ]

    def _generate_chunks(self, file: DBFile, content: FileContent) -> list[Content]:
        """
        Zerteilt einen Text in LangChain-Chunks und fügt optional einen Metadaten-Header hinzu.
        """

        start_time = time.perf_counter()

        self.logger.info(
            f"{file.file_name} - [CHUNKING] Starte die Vektorisierung von Kontext Blöcken. "
        )

        header = ""
        splitter = self.splitter

        if file.metadata:
            metadata_str = self.llm_service.format_metadata(
                file.content_type, file.metadata
            )

            header = f"Datei:{file.file_name} | {metadata_str} | Inhalt:\n\n"
            header_length = len(self.encoder.encode(header))

            splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
                encoding_name=self.encoder_str,
                separators=self.separators,
                chunk_size=max(100, self.chunk_size - header_length),
                chunk_overlap=self.chunk_overlap,
            )

        chunks = self._split_chunks(splitter, header, content.text)

        header_start, dummy_id, header_end = f"Datei:{file.file_name} | Bild_ID:", str(ObjectId()), " | Inhalt:\n\n"
        header_length = len(self.encoder.encode(f"{header_start}{dummy_id}{header_end}"))

        splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            encoding_name=self.encoder_str,
            separators=self.separators,
            chunk_size=max(100, self.chunk_size - header_length),
            chunk_overlap=self.chunk_overlap,
        )

        for image in content.images:
            image_header = f"{header_start}{str(image.image_id)}{header_end}"
            image_chunks = self._split_chunks(splitter, image_header, image.content, image.image_id)
            chunks.extend(image_chunks)

        if not chunks:
            raise ValueError("Keine Chunks zum Indexieren generiert.")

        duration = time.perf_counter() - start_time

        self.logger.info(
            f"{file.file_name} - [CHUNKING] Text für Vektorisierung unterteilt. "
            f"duration={duration:.2f}s chunks_count={len(chunks)}"
        )

        return chunks

    async def create_search_parameter(self, file: DBFile, file_content: bytes) -> None:
        """
        Initialisiert den Suchindex für eine neue Datei.

        Extrahiert per OCR den Text aus der Datei, zerteilt ihn in logische
        Abschnitte (Chunks) und speichert diese zusammen mit den generierten
        Vektor-Embeddings in der Datenbank ab.
        """

        start_timer = time.perf_counter()
        self.logger.info(f"{file.file_name} - [START] Preprocessing Pipeline gestartet.")

        try:
            content = await self.ocr_service.extract_text(file, file_content)
            file.metadata = await self.llm_service.analyse_document(content.text, file)

            chunks = self._generate_chunks(file, content)
            tasks = [self._create_embeddings(file.file_name, chunk.content) for chunk in chunks]
            vectors = await asyncio.gather(*tasks)

            insert_query = [
                {
                    "file_id": file.file_id,
                    "image_id": chunk.image_id,
                    "context_index": i,
                    "text_content": chunk.content,
                    "embedding": vector,
                }
                for i, (chunk, vector) in enumerate(zip(chunks, vectors))
            ]

            results = await self.context_collection.insert_many(insert_query)

            await self.file_collection.update_one(
                {"_id": file.file_id},
                {
                    "$set": {
                        "metadata": file.metadata.model_dump(
                            exclude_none=True, by_alias=True
                        ),
                        "processing.status": "success",
                        "processing.context_ids": results.inserted_ids,
                    }
                },
            )

            total_duration = time.perf_counter() - start_timer
            self.logger.info(
                f"{file.file_name} - [DB] Vektoren und Metadaten in DB gesichert."
            )
            self.logger.info(
                f"{file.file_name} - [SUCCESS] Preprocessing vollständig abgeschlossen. total_duration={total_duration:.2f}s"
            )

        except asyncio.CancelledError:
            total_duration = time.perf_counter() - start_timer
            self.logger.warning(
                f"{file.file_name} - [CANCELLED] Preprocessing wurde durch das System abgebrochen. total_duration={total_duration:.2f}s"
            )
            await self.file_collection.update_one(
                {"_id": file.file_id},
                {"$set": {"processing.status": "failed"}},
            )
            raise

        except Exception as e:
            total_duration = time.perf_counter() - start_timer
            self.logger.error(
                f"{file.file_name} - [FAILED] Preprocessing fehlgeschlagen. "
                f"error={str(e)} total_duration={total_duration:.2f}s",
                exc_info=True,
            )
            await self.file_collection.update_one(
                {"_id": file.file_id},
                {"$set": {"processing.status": "failed"}},
            )


def get_search_service(request: Request) -> SearchService:
    return request.app.state.search_service
