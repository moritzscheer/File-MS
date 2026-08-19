import os
from logging import Logger
from typing import Optional

import motor.motor_asyncio
from motor.motor_asyncio import (
    AsyncIOMotorCollection,
    AsyncIOMotorDatabase,
    AsyncIOMotorGridFSBucket,
)


class Database:
    def __init__(self, logger: Logger):
        """
        Initialisiert die Datenbank-Klasse mit leeren Platzhaltern.
        Die tatsächliche Verbindung und Instanziierung der Objekte erfolgt
        erst durch den Aufruf von connect().
        """

        self.logger = logger

        self.client: Optional[motor.motor_asyncio.AsyncIOMotorClient] = None
        self.db_client: Optional[AsyncIOMotorDatabase] = None
        self.gridfs: Optional[AsyncIOMotorGridFSBucket] = None

        self.tag_collection: Optional[AsyncIOMotorCollection] = None
        self.file_collection: Optional[AsyncIOMotorCollection] = None
        self.context_collection: Optional[AsyncIOMotorCollection] = None

        self.search_index: str = "vector_index"

    async def connect(self):
        """
        Stellt die asynchrone Verbindung zur MongoDB her, prüft die Erreichbarkeit
        (Ping) und initialisiert alle benötigten Datenbank- und Collection-Objekte.
        Liest die URI aus der Umgebungsvariable 'MONGODB_URI'.
        """

        mongodb_name = "DMS"
        mongodb_uri = os.getenv("MONGODB_URI")

        if not mongodb_uri:
            self.logger.critical("MONGODB_URI Umgebungsvariable wurde nicht gesetzt.")
            raise EnvironmentError

        try:
            self.client = motor.motor_asyncio.AsyncIOMotorClient(mongodb_uri)

            # Wirf eine Exception, falls keine Verbindung hergestellt werden konnte.
            await self.client.admin.command("ping")

            self.db_client = self.client[mongodb_name]
            self.gridfs = AsyncIOMotorGridFSBucket(self.db_client)
            self.file_collection = self.db_client["files"]
            self.context_collection = self.db_client["context"]
            self.tag_collection = self.db_client["tags"]

            await self.create_indexes()

        except Exception as e:
            self.logger.error(
                "Datenbank-Initialisierung fehlgeschlagen.", exc_info=True
            )
            raise ConnectionError(f"DB-Fehler: {e}")

    async def create_indexes(self):
        """
        Erstellt alle benötigten Standard-Indizes (skalar) für die Collections.
        Dies stellt sicher, dass Abfragen nach IDs, Daten oder spezifischen
        Metadaten-Feldern performant ausgeführt werden.
        """

        if self.file_collection is None or self.context_collection is None:
            return

        await self.file_collection.create_index("upload_time")
        await self.file_collection.create_index("content_type")
        await self.file_collection.create_index("tags")

        await self.context_collection.create_index("file_id")
        await self.context_collection.create_index(
            [("file_id", 1), ("context_index", 1)]
        )

        await self.create_text_search_index()
        await self.create_vector_search_index()

    async def create_vector_search_index(self):
        """
        Erstellt den Atlas Vector Search Index in der context_collection.
        """

        if self.context_collection is None:
            self.logger.critical("Failed to initiate Context Collection.")
            raise EnvironmentError

        existing_indices = await self.context_collection.list_search_indexes().to_list(
            None
        )

        if any(index.get("name") == self.search_index for index in existing_indices):
            return

        index_definition = {
            "name": self.search_index,
            "type": "vectorSearch",
            "definition": {
                "fields": [
                    {
                        "type": "vector",
                        "path": "embedding",
                        "numDimensions": 4096,
                        "similarity": "cosine",
                    },
                    {
                        "type": "filter",
                        "path": "file_id",
                    },
                ]
            },
        }

        await self.context_collection.create_search_index(model=index_definition)

    async def create_text_search_index(self):
        """
        Erstellt den Atlas Search Index (BM25) für die exakte Volltextsuche.
        """

        if self.context_collection is None:
            self.logger.critical("Failed to initiate Context Collection.")
            raise EnvironmentError

        existing_indices = await self.context_collection.list_search_indexes().to_list(
            None
        )

        index_name = "default_text_index"

        if any(index.get("name") == index_name for index in existing_indices):
            return

        index_definition = {
            "name": index_name,
            "type": "search",
            "definition": {
                "mappings": {
                    "dynamic": False,
                    "fields": {
                        "text_content": {
                            "type": "string",
                            "analyzer": "lucene.german",
                        },
                        "file_id": {"type": "objectId"},
                    },
                }
            },
        }

        await self.context_collection.create_search_index(model=index_definition)

    async def close(self):
        """
        Schließt die aktive Verbindung zum MongoDB-Cluster sauber ab.
        Sollte beim Herunterfahren der Anwendung (Lifespan-Shutdown) aufgerufen werden,
        um Memory-Leaks zu vermeiden.
        """

        if self.client:
            self.client.close()
