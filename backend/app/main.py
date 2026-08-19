import os
from contextlib import asynccontextmanager

from aiolimiter import AsyncLimiter
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import Database
from app.logger import setup_logger
from app.routes.delete.delete import router as delete_router
from app.routes.get.download import router as download_router
from app.routes.get.file import router as file_router
from app.routes.get.image import router as image_router
from app.routes.get.list import router as list_router
from app.routes.get.stats import router as stats_router
from app.routes.patch.update import router as patch_router
from app.routes.post.chat import router as chat_router
from app.routes.post.statistic_widgets import router as post_statistic_widgets_router
from app.routes.post.upload import router as upload_router
from app.services.statistic_widget_service import StatisticWidgetService
from app.services.file_service import FileService
from app.services.llm_service import LLMService
from app.services.metadata_service import MetadataService
from app.services.ocr_service import OcrService
from app.services.search_service import SearchService
from app.services.stats_service import StatsService
from app.services.tag_service import TagService


class DMSApplication:
    def __init__(self):
        """
        Erstellt und konfiguriert die FastAPI-Anwendung.

        Returns:
            FastAPI: Die initialisierte App-Instanz.
        """

        logger = setup_logger()

        try:
            app = FastAPI(
                title="File Management API",
                description="CRUD-API für Dokumentenmanagement System",
                version="1.0.0",
                docs_url="/api/docs",
                redoc_url="/api/redoc",
                openapi_url="/api/openapi.json",
                lifespan=self.lifespan,
            )

            self.db = Database(logger)
            self.logger = logger
            self.fastapi = app

            self.setup_middleware(app)
            self.setup_routers(app)

        except Exception as e:
            self.logger.error(
                "Kritischer Fehler bei der App-Initialisierung!", exc_info=True
            )
            raise e

    @asynccontextmanager
    async def lifespan(self, app: FastAPI):
        """
        Managt den asynchronen Lebenszyklus der App (Serverstart und -stopp).
        Verbindet die Datenbank und räumt beim Herunterfahren die Verbindungen wieder auf.
        """

        try:
            await self.db.connect()
            self.setup_services(app)
            await app.state.tag_service.setup_system_tags()

            yield

        except Exception:
            self.logger.critical("Anwendung konnte nicht starten.")
            raise

        finally:
            await self.db.close()

    def setup_middleware(self, app: FastAPI):
        """
        Konfiguriert die Sicherheits- und Kommunikationsschichten (CORS).
        Erlaubt dem Frontend, direkt mit dieser API zu kommunizieren.
        """

        host = os.getenv("HOST", "localhost")
        port = os.getenv("FRONTEND_PORT", "3000")

        origins = [
            f"http://{host}:{port}",
            f"http://localhost:{port}",
            f"http://127.0.0.1:{port}",
            f"http://host.docker.internal:{port}",
        ]

        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=[
                "GET",
                "POST",
                "PUT",
                "DELETE",
            ],
            allow_headers=[
                "Content-Type",
                "Authorization",
                "X-Requested-With",
            ],
        )

    def setup_routers(self, app: FastAPI):
        """
        Registriert alle API-Routen (Endpoints) an der FastAPI-Instanz
        und gruppiert sie logisch in Swagger/Redoc.
        """

        prefix = "/api"

        app.include_router(delete_router, prefix=prefix, tags=["files"])
        app.include_router(patch_router, prefix=prefix, tags=["files"])
        app.include_router(upload_router, prefix=prefix, tags=["files"])
        app.include_router(chat_router, prefix=prefix, tags=["files"])
        app.include_router(post_statistic_widgets_router, prefix=prefix, tags=["statistic"])

        app.include_router(file_router, prefix=prefix, tags=["files"])
        app.include_router(list_router, prefix=prefix, tags=["files"])
        app.include_router(stats_router, prefix=prefix, tags=["files"])
        app.include_router(download_router, prefix=prefix, tags=["files"])
        app.include_router(image_router, prefix=prefix, tags=["images"])

    def check_env(self, name: str, expected_type: type = str):
        value = os.getenv(name)

        if not value:
            print(f"DEBUG: Umgebungsvariablen gefunden: {os.environ.get('LLM_EMBEDDING_MAX_TOKENS')}")
            self.logger.critical(f"{name} Umgebungsvariable wurde nicht gesetzt.")
            raise EnvironmentError

        return expected_type(value)

    def setup_services(self, app: FastAPI):

        if self.db.file_collection is None:
            self.logger.critical("Failed to initiate File Collection.")
            raise EnvironmentError

        if self.db.context_collection is None:
            self.logger.critical("Failed to initiate Context Collection.")
            raise EnvironmentError

        if self.db.tag_collection is None:
            self.logger.critical("Failed to initiate Tag Collection.")
            raise EnvironmentError

        if self.db.gridfs is None:
            self.logger.critical("Failed to initiate GridFS.")
            raise EnvironmentError

        # Umgebungsvariablen prüfen

        api_key = self.check_env("LLM_API_KEY")
        base_url = self.check_env("LLM_BASE_URL")
        embedding_model = self.check_env("LLM_EMBEDDING_MODEL")
        embedding_model_limit = self.check_env("LLM_EMBEDDING_MAX_TOKENS", int)
        llm_model = self.check_env("LLM_CHAT_MODEL")
        llm_model_limit = self.check_env("LLM_CHAT_MAX_TOKENS", int)

        # Service Initialisieren

        api_limiter = AsyncLimiter(10, 60)

        app.state.ocr_service = OcrService(
            self.logger,
            self.db.gridfs
        )

        app.state.metadata_service = MetadataService(
            self.logger,
        )

        app.state.tag_service = TagService(
            self.logger,
            self.db.tag_collection,
            self.db.file_collection,
        )

        app.state.llm_service = LLMService(
            self.logger,
            app.state.tag_service,
            api_limiter,
            api_key,
            base_url,
            llm_model,
            llm_model_limit,
        )

        app.state.search_service = SearchService(
            self.logger,
            self.db.file_collection,
            self.db.context_collection,
            app.state.ocr_service,
            app.state.llm_service,
            app.state.tag_service,
            api_limiter,
            api_key,
            base_url,
            embedding_model,
            embedding_model_limit,
        )

        app.state.file_service = FileService(
            self.logger,
            self.db.gridfs,
            self.db.file_collection,
            self.db.context_collection,
            app.state.metadata_service,
            app.state.search_service,
            app.state.ocr_service,
            app.state.tag_service,
        )

        app.state.stats_service = StatsService(
            self.db.file_collection,
            app.state.tag_service,
        )

        app.state.statistic_widget_service = StatisticWidgetService(
            self.logger,
            self.db.file_collection,
            app.state.llm_service,
        )

        app.state.logger = self.logger


app = DMSApplication().fastapi
