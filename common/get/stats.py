from pydantic import BaseModel, Field, ConfigDict, computed_field
from typing import Optional, List


class FileTypeStat(BaseModel):
    """Statistik pro Dateityp"""
    content_type: str = Field(
        ...,
        description="MIME-Type der Datei (z.B. application/pdf)"
    )
    count: int = Field(
        ...,
        description="Anzahl der Dateien dieses Typs"
    )
    total_size_bytes: int = Field(
        ...,
        description="Gesamtgröße aller Dateien dieses Typs in Bytes"
    )


    @computed_field
    @property
    def total_size_mb(self) -> float:
        return round(self.total_size_bytes / (1024 * 1024), 2)

    model_config = ConfigDict(
        extra="ignore",
        validate_assignment=True,
    )

class DateStat(BaseModel):
    """Statistik pro Zeitraum (Tag/Monat)"""
    period: str = Field(
        ...,
        description="Zeitraum (z.B. '2023-10-25' oder '2023-10')"
    )
    count: int = Field(
        ...,
        description="Anzahl der hochgeladenen Dateien in diesem Zeitraum"
    )

    model_config = ConfigDict(
        extra="ignore",
        validate_assignment=True,
    )

class TagStat(BaseModel):
    """Statistik pro Tag"""
    tag: str = Field(
        ...,
        description="Der Name des Tags"
    )
    count: int = Field(
        ...,
        description="Wie oft dieses Tag verwendet wurde"
    )

    model_config = ConfigDict(
        extra="ignore",
        validate_assignment=True,
    )

class StatsResponse(BaseModel):

    total: Optional[int] = Field(
        default=None,
        description="Gesamtanzahl der Dokumente.",
    )

    size_mb: Optional[float] = Field(
        default=None,
        description="Gesamtspeicher aller Dokumente in MB.",
    )

    tagged: Optional[int] = Field(
        default=None,
        description="Anzahl der Dokumente mit mindestens einem Tag.",
    )

    inbox: Optional[int] = Field(
        default=None,
        description="Anzahl der Dokumente ohne Tags (ungekategorisiert).",
    )

    file_types: List[FileTypeStat] = Field(
        default_factory=list,
        description="Liste der Statistiken pro Dateityp, sortiert nach Häufigkeit."
    )
    upload_history: List[DateStat] = Field(
        default_factory=list,
        description="Upload-Historie pro Tag (Letzte 30 Tage)."
    )
    top_tags: List[TagStat] = Field(
        default_factory=list,
        description="Die am häufigsten verwendeten Tags."
    )
    # Konfiguration für Pydantic Model

    model_config = ConfigDict(
        extra="ignore",
        validate_assignment=True,
    )
