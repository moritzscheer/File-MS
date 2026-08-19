import asyncio
from datetime import datetime, timezone, timedelta
from typing import List

from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorCollection

from app.services.tag_service import TagService
from common.get.stats import StatsResponse, FileTypeStat, DateStat, TagStat


class StatsService:
    def __init__(
        self, file_collection: AsyncIOMotorCollection, tag_service: TagService
    ):
        self.file_collection = file_collection
        self.tag_service = tag_service

    async def get_stats(self) -> StatsResponse:
        total_q = self.file_collection.count_documents({})
        tagged_q = self.file_collection.count_documents(
            {"metadata.tags.0": {"$exists": True}}
        )
        size_q = self.file_collection.aggregate(
            [{"$group": {"_id": None, "total": {"$sum": "$file_size"}}}]
        ).to_list(1)

        file_types_q = self.get_file_type_stats_raw()
        upload_history_q = self.get_upload_history_raw(days_back=30)
        top_tags_q = self.get_top_tags_raw(limit=10)

        total, tagged, size_result, file_types_raw, history_raw, tags_raw = (
            await asyncio.gather(
                total_q, tagged_q, size_q, file_types_q, upload_history_q, top_tags_q
            )
        )

        total_bytes = size_result[0]["total"] if size_result else 0
        inbox = total - tagged

        file_types_list = self._process_file_types_raw(file_types_raw)
        history_list = self._process_history_raw(history_raw)
        tags_list = self._process_tags_raw(tags_raw)

        return StatsResponse(
            total=total,
            size_mb=round(total_bytes / (1024 * 1024), 2),
            tagged=tagged,
            inbox=inbox,
            file_types=file_types_list,
            upload_history=history_list,
            top_tags=tags_list,
        )

    async def get_file_type_stats_raw(self) -> list:
        """Gibt rohe Aggregationsdaten für Dateitypen zurück."""
        pipeline = [
            {
                "$group": {
                    "_id": "$content_type",
                    "count": {"$sum": 1},
                    "total_size_bytes": {"$sum": {"$ifNull": ["$file_size", 0]}},
                }
            },
            {"$sort": {"count": -1}},
        ]
        return await self.file_collection.aggregate(pipeline).to_list(None)

    async def get_upload_history_raw(self, days_back: int = 30) -> list:
        """Gibt rohe Aggregationsdaten für Upload-Historie zurück."""
        now = datetime.now(timezone.utc)
        start_date = now - timedelta(days=days_back)

        pipeline = [
            {"$match": {"upload_time": {"$gte": start_date}}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {
                            "format": "%Y-%m-%d",
                            "date": "$upload_time",
                            "timezone": "UTC",
                        }
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        return await self.file_collection.aggregate(pipeline).to_list(None)

    async def get_top_tags_raw(self, limit: int = 10) -> list:
        """Gibt rohe Aggregationsdaten für Top-Tags zurück."""
        pipeline = [
            {"$match": {"metadata.tags.0": {"$exists": True}}},
            {"$unwind": "$metadata.tags"},
            {"$group": {"_id": "$metadata.tags", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": limit},
        ]
        return await self.file_collection.aggregate(pipeline).to_list(None)

    # --- Mapping Funktionen (Raw Data -> Pydantic Models) ---

    def _process_file_types_raw(self, raw_data: list) -> List[FileTypeStat]:
        result = []
        for item in raw_data:
            # _id kann None sein, wenn content_type fehlt
            content_type = item["_id"] if item["_id"] else "Unknown"
            result.append(
                FileTypeStat(
                    content_type=content_type,
                    count=item["count"],
                    total_size_bytes=item["total_size_bytes"],
                )
            )
        return result

    def _process_history_raw(self, raw_data: list) -> List[DateStat]:
        result = []
        for item in raw_data:
            result.append(DateStat(period=item["_id"], count=item["count"]))
        return result

    def _process_tags_raw(self, raw_data: list) -> List[TagStat]:
        result = []
        for item in raw_data:
            result.append(TagStat(tag=item["_id"], count=item["count"]))
        return result


def get_stats_service(request: Request) -> StatsService:
    return request.app.state.stats_service
