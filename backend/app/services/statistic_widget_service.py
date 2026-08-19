import asyncio
import json
import os
import re
import uuid
from logging import Logger
from typing import Any, cast

import httpx
from fastapi import Request

from app.services.llm_service import LLMService
from common.statistic import (
    StatisticWidget,
    StatisticWidgetDataPoint,
    StatisticWidgetDefinition,
    StatisticWidgetSuggestion,
    StatisticWidgetType,
)


BLOCKED_AGGREGATION_KEYS = {
    "$accumulator",
    "$function",
    "$merge",
    "$out",
    "$where",
}

METADATA_GROUPS = {
    "authors": ("metadata.author", "Häufigste Autoren"),
    "categories": ("metadata.category", "Dokumente nach Kategorie"),
    "languages": ("metadata.language", "Dokumente nach Sprache"),
    "pdf_versions": ("metadata.pdf_version", "Dokumente nach PDF-Version"),
    "producers": ("metadata.producer", "Dokumente nach Produzent"),
    "image_formats": ("metadata.format", "Bilder nach Format"),
}

SUPPORTED_KINDS = {
    "type",
    "uploads",
    "tags",
    "storage",
    "untagged",
    "largest",
    "count",
    "image_size",
    *METADATA_GROUPS.keys(),
}

KIND_ALIASES = {
    "author": "authors",
    "autor": "authors",
    "autoren": "authors",
    "category": "categories",
    "kategorie": "categories",
    "kategorien": "categories",
    "language": "languages",
    "sprache": "languages",
    "sprachen": "languages",
    "pdf_version": "pdf_versions",
    "pdf-version": "pdf_versions",
    "pdf version": "pdf_versions",
    "producer": "producers",
    "produzent": "producers",
    "produzenten": "producers",
    "creator": "authors",
    "ersteller": "authors",
    "image_format": "image_formats",
    "bildformat": "image_formats",
    "bildformate": "image_formats",
    "image_size": "image_size",
    "bildgröße": "image_size",
    "bildgroesse": "image_size",
}


class StatisticWidgetService:
    def __init__(
        self,
        logger: Logger,
        file_collection: Any,
        llm_service: LLMService,
    ):
        self.logger = logger
        self.file_collection = file_collection
        self.llm_service = llm_service

    async def suggest_widget(
        self,
        prompt: str,
        widget_type: StatisticWidgetType | None = None,
    ) -> StatisticWidgetSuggestion:
        used_ai = False
        message = None

        try:
            if self._should_skip_llm():
                definition = self._fallback_definition(prompt, widget_type)
                message = "Fallback genutzt, weil kein gültiger KI-Schlüssel konfiguriert ist."
            else:
                definition = await self._suggest_with_llm(prompt, widget_type)
                used_ai = True
        except Exception as error:
            self.logger.warning(
                f"KI-Statistik konnte nicht erzeugt werden: {error}",
                exc_info=True,
            )
            definition = self._fallback_definition(prompt, widget_type)
            message = "Fallback genutzt, weil die KI-Antwort nicht verfügbar war."

        widget = await self.render_widget(definition)
        widget.id = str(uuid.uuid4())
        return StatisticWidgetSuggestion(
            widget=widget,
            used_ai=used_ai,
            message=message,
        )

    async def render_widget(self, definition: StatisticWidgetDefinition) -> StatisticWidget:
        definition_data = definition.model_dump()
        source_prompt = str(definition_data.get("source_prompt") or "").strip()
        if source_prompt:
            definition_data = self._definition_from_ai_intent(
                {
                    "kind": self._kind_from_prompt(source_prompt),
                    "title": definition_data.get("title"),
                },
                source_prompt,
                definition.widget_type,
            ).model_dump()

        normalized = self._normalize_definition(definition_data)
        rows = await self._run_pipeline(normalized.pipeline, normalized.limit)
        data, value, note = self._rows_to_widget_data(normalized, rows)
        return StatisticWidget(
            **normalized.model_dump(),
            value=value,
            data=data,
            note=note,
        )

    def _should_skip_llm(self) -> bool:
        api_key = os.getenv("LLM_API_KEY", "")
        return not api_key or "dummy" in api_key.lower()

    async def _suggest_with_llm(
        self,
        prompt: str,
        widget_type: StatisticWidgetType | None = None,
    ) -> StatisticWidgetDefinition:
        messages = [
            (
                "system",
                "Antworte nur als JSON mit den Feldern kind und title. "
                "kind ist einer von: type, uploads, tags, storage, untagged, largest, "
                "count, authors, categories, languages, pdf_versions, producers, "
                "image_formats, image_size.",
            ),
            ("user", prompt),
        ]
        content = await asyncio.wait_for(
            self._request_chat_completion(
                messages,
                max_tokens=50,
            ),
            timeout=35,
        )
        return self._definition_from_ai_intent(
            self._extract_json(str(content)),
            prompt,
            widget_type,
        )

    async def _request_chat_completion(
        self,
        messages: list[tuple[str, str]],
        max_tokens: int | None = None,
    ) -> str:
        api_key = os.getenv("LLM_API_KEY", "")
        base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        if not api_key or not base_url:
            raise ValueError("LLM-Konfiguration ist unvollständig.")

        payload = {
            "model": self._statistic_model_name(),
            "messages": [
                {"role": role, "content": content.strip()}
                for role, content in messages
            ],
            "temperature": 0.0,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise ValueError("KI-Antwort enthielt keinen Text.")
        return content

    def _statistic_model_name(self) -> str:
        return os.getenv("LLM_STATISTIC_MODEL", "").strip() or self.llm_service.model_name

    def _extract_json(self, value: str) -> dict[str, Any]:
        text = value.strip()
        text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"```$", "", text).strip()

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, flags=re.DOTALL)
            if not match:
                raise
            parsed = json.loads(match.group(0))

        if not isinstance(parsed, dict):
            raise ValueError("KI-Antwort war kein JSON-Objekt.")
        return parsed

    def _definition_from_ai_intent(
        self,
        data: dict[str, Any],
        prompt: str,
        widget_type: StatisticWidgetType | None = None,
    ) -> StatisticWidgetDefinition:
        prompt_kind = self._kind_from_prompt(prompt)
        kind = self._normalize_kind(data.get("kind"))
        if prompt_kind != "type" or kind not in SUPPORTED_KINDS:
            kind = prompt_kind

        title = str(data.get("title") or "").strip()[:80]

        if kind == "authors":
            definition_data = self._authors_definition(title or "Häufigste Autoren")
        elif kind in METADATA_GROUPS:
            field, fallback_title = METADATA_GROUPS[kind]
            definition_data = self._metadata_group_definition(
                field,
                title or fallback_title,
            )
        elif kind == "image_size":
            definition_data = {
                "title": title or "Bilder nach Größe",
                "widget_type": "bar",
                "pipeline": [
                    {
                        "$match": {
                            "metadata.width": {"$exists": True, "$nin": [None, ""]},
                            "metadata.height": {"$exists": True, "$nin": [None, ""]},
                        }
                    },
                    {
                        "$project": {
                            "_id": {
                                "$concat": [
                                    {"$toString": "$metadata.width"},
                                    "×",
                                    {"$toString": "$metadata.height"},
                                ]
                            }
                        }
                    },
                    {"$group": {"_id": "$_id", "value": {"$sum": 1}}},
                    {"$sort": {"value": -1}},
                    {"$limit": 10},
                ],
                "unit": "Bilder",
                "limit": 10,
            }
        elif kind == "storage":
            definition_data: dict[str, Any] = {
                "title": title or "Speicher nach Dateityp",
                "widget_type": "bar",
                "pipeline": [
                    {
                        "$group": {
                            "_id": "$content_type",
                            "value": {"$sum": {"$ifNull": ["$file_size", 0]}},
                        }
                    },
                    {"$project": {"_id": 1, "value": {"$round": [{"$divide": ["$value", 1048576]}, 2]}}},
                    {"$sort": {"value": -1}},
                    {"$limit": 6},
                ],
                "unit": "MB",
            }
        elif kind == "uploads":
            definition_data = {
                "title": title or "Uploads pro Tag",
                "widget_type": "bar",
                "pipeline": [
                    {
                        "$group": {
                            "_id": {
                                "$dateToString": {
                                    "format": "%Y-%m-%d",
                                    "date": "$upload_time",
                                    "timezone": "UTC",
                                }
                            },
                            "value": {"$sum": 1},
                        }
                    },
                    {"$sort": {"_id": 1}},
                    {"$limit": 10},
                ],
                "unit": "Uploads",
                "limit": 10,
            }
        elif kind == "tags":
            definition_data = {
                "title": title or "Häufigste Tags",
                "widget_type": "bar",
                "pipeline": [
                    {"$unwind": "$metadata.tags"},
                    {"$group": {"_id": "$metadata.tags", "value": {"$sum": 1}}},
                    {"$sort": {"value": -1}},
                    {"$limit": 10},
                ],
                "unit": "Dokumente",
                "limit": 10,
            }
        elif kind == "untagged":
            definition_data = {
                "title": title or "Nicht getaggt nach Dateityp",
                "widget_type": "bar",
                "pipeline": [
                    {"$match": {"$or": [{"metadata.tags.0": {"$exists": False}}, {"metadata.tags": []}]}},
                    {"$group": {"_id": "$content_type", "value": {"$sum": 1}}},
                    {"$sort": {"value": -1}},
                    {"$limit": 6},
                ],
                "unit": "Dokumente",
            }
        elif kind == "largest":
            definition_data = {
                "title": title or "Größte Dateien",
                "widget_type": "list",
                "pipeline": [
                    {
                        "$project": {
                            "_id": "$file_name",
                            "label": {"$ifNull": ["$metadata.title", "$file_name"]},
                            "value": {"$round": [{"$divide": ["$file_size", 1048576]}, 2]},
                        }
                    },
                    {"$sort": {"value": -1}},
                    {"$limit": 6},
                ],
                "label_field": "label",
                "unit": "MB",
            }
        elif kind == "count":
            definition_data = {
                "title": title or "Anzahl Dokumente",
                "widget_type": "metric",
                "pipeline": [{"$count": "value"}],
                "unit": "Dokumente",
                "limit": 1,
            }
        else:
            definition_data = {
                "title": title or "Dokumente nach Dateityp",
                "widget_type": "bar",
                "pipeline": [
                    {"$group": {"_id": "$content_type", "value": {"$sum": 1}}},
                    {"$sort": {"value": -1}},
                    {"$limit": 6},
                ],
                "unit": "Dokumente",
            }

        definition_data["metric"] = "custom_aggregation"
        definition_data["source_prompt"] = prompt
        if widget_type:
            definition_data["widget_type"] = widget_type
        return self._normalize_definition(definition_data)

    def _metadata_group_definition(
        self,
        field: str,
        title: str,
    ) -> dict[str, Any]:
        return {
            "title": title,
            "widget_type": "bar",
            "pipeline": [
                {"$match": {field: {"$exists": True, "$nin": [None, ""]}}},
                {"$group": {"_id": f"${field}", "value": {"$sum": 1}}},
                {"$sort": {"value": -1}},
                {"$limit": 10},
            ],
            "unit": "Dokumente",
            "limit": 10,
        }

    def _authors_definition(self, title: str) -> dict[str, Any]:
        return {
            "title": title,
            "widget_type": "bar",
            "pipeline": [
                {
                    "$project": {
                        "_id": {
                            "$cond": [
                                {
                                    "$or": [
                                        {"$eq": ["$metadata.metadata_type", "image"]},
                                        {"$eq": ["$metadata.content_type", "image"]},
                                    ]
                                },
                                {"$ifNull": ["$metadata.author", "$metadata.creator"]},
                                "$metadata.author",
                            ]
                        }
                    }
                },
                {"$match": {"_id": {"$exists": True, "$nin": [None, ""]}}},
                {"$group": {"_id": "$_id", "value": {"$sum": 1}}},
                {"$sort": {"value": -1}},
                {"$limit": 10},
            ],
            "unit": "Dokumente",
            "limit": 10,
        }

    def _normalize_kind(self, value: Any) -> str:
        kind = str(value or "").strip().lower()
        return KIND_ALIASES.get(kind, kind)

    def _kind_from_prompt(self, prompt: str) -> str:
        normalized_prompt = prompt.lower()
        if any(word in normalized_prompt for word in ("autor", "autoren", "author", "authors")):
            return "authors"
        if any(word in normalized_prompt for word in ("pdf-version", "pdf version", "pdf_version")):
            return "pdf_versions"
        if any(word in normalized_prompt for word in ("produzent", "produzenten", "producer")):
            return "producers"
        if any(word in normalized_prompt for word in ("creator", "ersteller")):
            return "authors"
        if any(word in normalized_prompt for word in ("kategorie", "kategorien", "category")):
            return "categories"
        if any(word in normalized_prompt for word in ("sprache", "sprachen", "language")):
            return "languages"
        if (
            any(word in normalized_prompt for word in ("bild", "bilder", "image"))
            and any(word in normalized_prompt for word in ("format", "formate"))
        ):
            return "image_formats"
        if (
            any(word in normalized_prompt for word in ("bild", "bilder", "image"))
            and any(word in normalized_prompt for word in ("größe", "groesse", "auflösung", "aufloesung", "abmessung"))
        ):
            return "image_size"
        if any(word in normalized_prompt for word in ("speicher", "größe", "groesse", "mb")):
            return "storage"
        if any(word in normalized_prompt for word in ("hochgeladen", "upload", "datum")):
            return "uploads"
        if any(word in normalized_prompt for word in ("nicht getaggt", "ohne tag", "inbox")):
            return "untagged"
        if any(word in normalized_prompt for word in ("tag", "tags", "schlagwort")):
            return "tags"
        if any(word in normalized_prompt for word in ("größte", "groesste", "gross", "dateigröße")):
            return "largest"
        if any(word in normalized_prompt for word in ("anzahl", "gesamt", "wie viele")):
            return "count"
        return "type"

    def _fallback_definition(
        self,
        prompt: str,
        widget_type: StatisticWidgetType | None = None,
    ) -> StatisticWidgetDefinition:
        return self._definition_from_ai_intent(
            {"kind": self._kind_from_prompt(prompt)},
            prompt,
            widget_type,
        )

    def _normalize_definition(self, data: dict[str, Any]) -> StatisticWidgetDefinition:
        pipeline = data.get("pipeline")
        if not isinstance(pipeline, list) or not pipeline:
            pipeline = self._fallback_definition(
                str(data.get("source_prompt") or data.get("title") or "Dateitypen")
            ).pipeline

        limit = self._normalize_limit(data.get("limit"))
        pipeline = self._sanitize_pipeline(pipeline, limit)

        return StatisticWidgetDefinition(
            title=str(data.get("title") or "KI-Statistik").strip()[:80],
            description=(
                str(data.get("description")).strip()[:240]
                if data.get("description")
                else None
            ),
            widget_type=self._normalize_widget_type(data.get("widget_type")),
            metric=str(data.get("metric") or "custom_aggregation").strip()[:80],
            limit=limit,
            source_prompt=(
                str(data.get("source_prompt")).strip()[:500]
                if data.get("source_prompt")
                else None
            ),
            pipeline=pipeline,
            label_field=str(data.get("label_field") or "_id").strip()[:80],
            value_field=str(data.get("value_field") or "value").strip()[:80],
            unit=str(data.get("unit")).strip()[:24] if data.get("unit") else None,
        )

    def _normalize_widget_type(self, value: Any) -> StatisticWidgetType:
        widget_type = str(value or "bar")
        if widget_type in {"metric", "bar", "pie", "list"}:
            return cast(StatisticWidgetType, widget_type)
        return "bar"

    def _normalize_limit(self, value: Any) -> int:
        try:
            limit = int(value or 6)
        except (TypeError, ValueError):
            limit = 6
        return max(1, min(limit, 20))

    def _sanitize_pipeline(
        self,
        pipeline: list[Any],
        limit: int,
    ) -> list[dict[str, Any]]:
        sanitized = []
        for stage in pipeline[:12]:
            if not isinstance(stage, dict) or len(stage) != 1:
                continue
            self._assert_read_only(stage)
            sanitized.append(stage)

        if not sanitized:
            raise ValueError("Die Aggregation enthält keine gültigen Stufen.")

        if not any("$limit" in stage for stage in sanitized):
            sanitized.append({"$limit": limit})

        return sanitized

    def _assert_read_only(self, value: Any):
        if isinstance(value, dict):
            for key, item in value.items():
                if key in BLOCKED_AGGREGATION_KEYS:
                    raise ValueError(f"Nicht erlaubte Aggregation: {key}")
                self._assert_read_only(item)
        elif isinstance(value, list):
            for item in value:
                self._assert_read_only(item)

    async def _run_pipeline(
        self,
        pipeline: list[dict[str, Any]],
        limit: int,
    ) -> list[dict[str, Any]]:
        cursor = self.file_collection.aggregate(pipeline, maxTimeMS=10000)
        rows = await cursor.to_list(length=max(limit, 20))
        return [row for row in rows if isinstance(row, dict)]

    def _rows_to_widget_data(
        self,
        definition: StatisticWidgetDefinition,
        rows: list[dict[str, Any]],
    ) -> tuple[list[StatisticWidgetDataPoint], float | None, str | None]:
        if definition.widget_type == "metric":
            value = self._number(self._pick(rows[0], definition.value_field)) if rows else 0
            return [], value, None

        data = []
        for row in rows[: definition.limit]:
            label = self._label(
                self._pick(row, definition.label_field, "_id", "label", "title", "file_name")
            )
            value = self._number(self._pick(row, definition.value_field, "value", "count", "total"))
            data.append(
                StatisticWidgetDataPoint(
                    label=label,
                    value=value,
                    unit=definition.unit,
                )
            )

        note = None if data else "Die Abfrage hat keine Daten geliefert."
        return data, None, note

    def _pick(self, row: dict[str, Any], *keys: str):
        for key in keys:
            if key in row:
                return row[key]
            if "." in key:
                value: Any = row
                for part in key.split("."):
                    if not isinstance(value, dict) or part not in value:
                        value = None
                        break
                    value = value[part]
                if value is not None:
                    return value
        return None

    def _number(self, value: Any) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    def _label(self, value: Any) -> str:
        text = str(value or "Unbekannt")
        labels = {
            "application/pdf": "PDF",
            "application/msword": "DOC",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
            "image/png": "PNG",
            "image/jpeg": "JPEG",
            "image/bmp": "BMP",
            "image/tiff": "TIFF",
        }
        return labels.get(text, text)


def get_statistic_widget_service(request: Request) -> StatisticWidgetService:
    return request.app.state.statistic_widget_service
