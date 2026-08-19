from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from common.base.file import FileBase


class ChatMessage(BaseModel):
    role: str = ""
    content: str = ""


class ChatRequest(BaseModel):
    """
    Hält alle Informationen für eine Chat-Anfrage zusammen.

    Dieses Modell bündelt die Frage des Nutzers und optionalen Kontext,
    wie z.B. eine Auswahl an Dateien oder die bisherige Unterhaltung,
    damit das Modell die Antwort passend einordnen kann.
    """

    query: str = Field(
        ...,
        description="Die Benutzerfrage",
    )

    file_ids: Optional[List[str]] = Field(
        default=None,
        description="Optional: Auf bestimmte Dateien einschränken",
        examples=[[]],
    )

    chat_history: Optional[List[ChatMessage]] = Field(
        default=None,
        description="Für Kontext bei Follow-up Fragen",
    )

    limit: int = Field(
        default=5,
        description="Anzahl der Chunks, die als Kontext abgerufen werden",
    )

    @property
    def body(self) -> dict:
        """
        Gibt das Modell als Dictionary für Request-Parameter zurück.
        """
        return self.model_dump(exclude_none=True)

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
        populate_by_name=True,
    )


class ChatResponse(BaseModel):
    """
    Bereitet die Antwort des Chats für die Anzeige im Frontend vor.

    Das Modell enthält sowohl den eigentlichen Text als auch die verwendeten
    Quellen, damit der Nutzer jederzeit nachvollziehen kann, woher die
    Informationen stammen.
    """

    answer: str = Field(
        ...,
        description="Die Antwort der LLM",
    )

    sources: List[FileBase] = Field(
        ...,
        description="Liste der Chunks/Quellen, die für die Antwort genutzt wurden",
    )

    confidence_score: Optional[float] = Field(
        default=None,
        description="Ähnlichkeits-Score der Quellen",
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        from_attributes=True,
        populate_by_name=True,
    )
